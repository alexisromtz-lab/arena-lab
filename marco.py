#!/usr/bin/env python3
"""marco.py — ¿las coordenadas que publica un censo siguen siendo alcanzables?

Un censo publica, por fila, la punta de una rama (`rama`, `oid`). Ese `oid` es una
coordenada móvil: si la rama se mueve o se borra, la fila queda apuntando a un commit
que ningún clon obtiene. Nadie lo notó porque nadie lo leía: medirlo exige un lector.

`--alcance` elige contra qué se mide, y los tres alcances se publican siempre:
  todas       lo que hay en este clon (refs/heads, refs/remotes, refs/pr, tags)
  publicadas  refs/remotes + refs/tags del clon: sobrestima, porque conserva el seguimiento
              de PR y las ramas borradas en el servidor que aún no se han podado
  servidor    las puntas de `git ls-remote` (`--ls-remote F`): lo que un clon normal recibe

Estados por fila:
  EN_REF        el oid es alcanzable desde una ref del alcance pedido
  SOLO_EN_ODB   el objeto existe aquí pero ninguna ref lo alcanza: no viaja en un clon
  AUSENTE       el objeto no existe en el ODB
  NO_MEDIDO     la fila no publica `oid`: no hay nada que medir

Estados del instrumento (el que produjo el censo), mismo vocabulario que atcoder.py:
  EN_HEAD / EN_HISTORIA / NO_REPRODUCIBLE / NO_MEDIDO

Todo resultado emite su propio sobre (`emitir_sobre`): el censo declara sus entradas, y
sin el sobre no declara quién lo midió. Un resultado cuyo instrumento no está en ningún
commit lo puede leer cualquiera y reproducirlo nadie.

RC de `auditar`: 1 si hay SOLO_EN_ODB o AUSENTE · 2 si hay NO_MEDIDO · 0 si todo EN_REF.
Precedencia 1 > 2 > 0: un defecto duro vence a una ignorancia, y NO_MEDIDO nunca
degrada a 0. `--estricto` añade 8 si el instrumento da NO_REPRODUCIBLE (precedencia
1 > 8 > 2 > 0). RC de `instrumento`: 1 NO_REPRODUCIBLE · 2 NO_MEDIDO · 0 los otros dos.
RC 3 argumentos · RC 4 `--self-test` falla.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

RC_OK, RC_DEFECTO, RC_NO_MEDIDO, RC_ARGUMENTOS, RC_AUTOTEST = 0, 1, 2, 3, 4
RC_NO_REPRODUCIBLE = 8  # mismo código que atcoder.py: el instrumento no lo tiene ningún commit
HEX = re.compile(r"^[0-9a-f]{40}([0-9a-f]{24})?$")


def _git(repo: Path, *args: str) -> Tuple[int, str]:
    try:
        p = subprocess.run(["git", "-C", str(repo)] + list(args),
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, str(exc)
    return p.returncode, p.stdout


def _es_repo(repo: Path) -> bool:
    return _git(repo, "rev-parse", "--git-dir")[0] == 0


def _commits(repo: Path, alcance: str, punteros: Optional[Path] = None) -> Tuple[Optional[Set[str]], str]:
    """Commits alcanzables por el alcance pedido, o None si no se pudo medir.

    todas       lo que hay en este clon: refs/heads, refs/remotes, refs/pr, tags
    publicadas  refs/remotes + refs/tags del clon: incluye el seguimiento de PR y las ramas
                borradas en el servidor que aún no se han podado, así que sobrestima
    servidor    las puntas que devuelve `git ls-remote` (fichero `punteros`): lo que un clon
                normal recibe. Si el clon no tiene alguno de esos objetos, no se mide.
    """
    if alcance == "servidor":
        if punteros is None:
            return None, "falta el fichero de punteros: git ls-remote origin > punteros.txt"
        oids = sorted({p[0] for p in (l.split() for l in Path(punteros).read_text().splitlines())
                       if len(p) == 2 and HEX.match(p[0])})
        if not oids:
            return None, "el fichero de punteros no trae oids"
        rc, salida = _git(repo, "rev-list", *oids)
        if rc == 0:
            return set(salida.split()), "%d commits" % len(salida.split())
        faltan = sum(1 for o in oids if _git(repo, "cat-file", "-e", o)[0] != 0)
        return None, "%d de %d punteros del servidor no están en este clon" % (faltan, len(oids))
    if alcance == "publicadas":
        rc, salida = _git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes", "refs/tags")
        if rc != 0:
            return None, "no se pudo listar refs publicadas"
        refs = [r for r in salida.split() if r]
        if not refs:
            return set(), "sin refs publicadas en este clon"
        rc, salida = _git(repo, "rev-list", *refs)
        if rc != 0:
            return None, "no se pudo recorrer las refs publicadas"
        return set(salida.split()), "%d commits" % len(salida.split())
    rc, salida = _git(repo, "rev-list", "--all")
    if rc != 0:
        return None, "no se pudo recorrer --all"
    return set(salida.split()), "%d commits" % len(salida.split())


def _filas(censo: dict) -> List[dict]:
    if isinstance(censo, list):
        return censo
    for clave in ("ramas", "filas", "rows"):
        if isinstance(censo.get(clave), list):
            return censo[clave]
    for valor in censo.values():
        if isinstance(valor, list) and valor and isinstance(valor[0], dict):
            return valor
    return []


def _frescura(repo: Path) -> str:
    """Fecha del commit más reciente entre las refs publicadas: el alcance no es más fresco que esto."""
    rc, salida = _git(repo, "for-each-ref", "--sort=-committerdate", "--count=1",
                      "--format=%(committerdate:iso8601)", "refs/remotes", "refs/tags")
    return salida.strip() if rc == 0 and salida.strip() else "NO_MEDIDO"


def emitir_sobre(ruta: Optional[Path] = None) -> Dict[str, Any]:
    """El sobre de quien midió: `{ruta, blob, lineas, medido_en, estado, detalle}`.

    El censo declara sus entradas; sin este sobre no declara su instrumento, y nadie
    puede comprobar que el número lo produjo el código que se cita. Mismo vocabulario
    que `atcoder.py`. Instalado con `uvx` vive en un venv sin árbol git: ahí el estado
    honesto es NO_MEDIDO, nunca un 0.
    """
    archivo = Path(ruta or __file__).resolve()
    sobre: Dict[str, Any] = {
        "ruta": archivo.name,
        "medido_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    try:
        sobre["lineas"] = len(archivo.read_text(encoding="utf-8").splitlines())
    except OSError:
        sobre["lineas"] = 0

    rc, tope = _git(archivo.parent, "rev-parse", "--show-toplevel")
    if rc != 0:
        sobre.update(blob="NO_MEDIDO", estado="NO_MEDIDO",
                     detalle="sin árbol git: no hay blob que citar, sólo bytes en disco")
        return sobre
    tope = tope.strip()
    rc, blob = _git(archivo.parent, "hash-object", str(archivo))
    if rc != 0:
        sobre.update(blob="NO_MEDIDO", estado="NO_MEDIDO", detalle="git hash-object falló")
        return sobre
    blob = blob.strip()
    sobre["blob"] = blob
    try:
        rel = archivo.relative_to(Path(tope)).as_posix()
    except ValueError:
        sobre.update(estado="NO_MEDIDO", detalle="%s vive fuera de %s" % (archivo.name, tope))
        return sobre
    sobre["ruta_relativa"] = rel

    rc, head = _git(archivo.parent, "rev-parse", "HEAD:%s" % rel)
    if rc == 0 and head.strip() == blob:
        sobre.update(estado="EN_HEAD", detalle="HEAD:%s = %s" % (rel, blob[:12]))
        return sobre
    rc, historia = _git(archivo.parent, "rev-list", "--all", "--", rel)
    for rev in (historia.split() if rc == 0 else []):
        rc_rev, en_rev = _git(archivo.parent, "rev-parse", "%s:%s" % (rev, rel))
        if rc_rev == 0 and en_rev.strip() == blob:
            sobre.update(estado="EN_HISTORIA", detalle="%s:%s = %s" % (rev[:8], rel, blob[:12]))
            return sobre
    sobre.update(estado="NO_REPRODUCIBLE",
                 detalle="blob %s no está en ningún commit de %s" % (blob[:12], rel))
    return sobre


def _rc_estricto(rc: int, estado: str) -> int:
    """Con `--estricto`, un resultado cuyo instrumento no sobrevive no es reproducible."""
    if rc == RC_DEFECTO:
        return rc
    if estado == "NO_REPRODUCIBLE":
        return RC_NO_REPRODUCIBLE
    if estado == "NO_MEDIDO":
        return RC_NO_MEDIDO
    return rc


def auditar(censo_ruta: Path, repo: Path, alcance: str,
            punteros: Optional[Path] = None, auto: bool = False,
            estricto: bool = False) -> Tuple[int, dict]:
    censo = json.loads(censo_ruta.read_text())
    alcances = ["todas", "publicadas"] + (["servidor"] if punteros else [])
    conj: Dict[str, Optional[Set[str]]] = {}
    notas: Dict[str, str] = {}
    for a in alcances:
        conj[a], notas[a] = _commits(repo, a, punteros)
    if alcance not in conj or conj[alcance] is None:
        return RC_NO_MEDIDO, {"censo": str(censo_ruta), "repo": str(repo), "alcance": alcance,
                              "estado": "NO_MEDIDO", "causa": notas.get(alcance, "alcance no medido"),
                              "filas": 0, "instrumento": emitir_sobre()}

    filas = _filas(censo)
    cuenta = {a: {"EN_REF": 0, "SOLO_EN_ODB": 0, "AUSENTE": 0, "NO_MEDIDO": 0} for a in alcances}
    detalle: List[dict] = []
    for fila in filas:
        oid = fila.get("oid")
        if not isinstance(oid, str) or not HEX.match(oid):
            for a in alcances:
                cuenta[a]["NO_MEDIDO"] += 1
            if alcance == "todas":
                detalle.append({"rama": fila.get("rama"), "oid": None, "clase": fila.get("clase"),
                                "estado": "NO_MEDIDO", "alcanzable_en": [],
                                "causa": "la fila no publica `oid`"})
            continue

        alcanzable_en = [a for a in alcances if conj[a] is not None and oid in conj[a]]
        if conj["todas"] is not None and oid in conj["todas"]:
            existe, tipo = True, "commit"
        else:
            rc_tipo, t = _git(repo, "cat-file", "-t", oid)
            existe, tipo = rc_tipo == 0, t.strip()
        for a in alcances:
            if conj[a] is None:
                cuenta[a]["NO_MEDIDO"] += 1
            elif oid in conj[a]:
                cuenta[a]["EN_REF"] += 1
            else:
                cuenta[a]["SOLO_EN_ODB" if existe else "AUSENTE"] += 1

        estado = ("EN_REF" if oid in conj[alcance] else "SOLO_EN_ODB" if existe else "AUSENTE")
        if estado != "EN_REF":
            if not existe:
                causa = "el objeto no existe en el ODB"
            elif not alcanzable_en:
                causa = "%s sin ref que lo alcance: muere en el próximo gc" % tipo
            else:
                causa = "no alcanzable en este alcance; sí en %s" % "+".join(alcanzable_en)
            detalle.append({"rama": fila.get("rama"), "oid": oid, "clase": fila.get("clase"),
                            "estado": estado, "alcanzable_en": alcanzable_en, "causa": causa})

    c = cuenta[alcance]
    if c["SOLO_EN_ODB"] or c["AUSENTE"]:
        rc = RC_DEFECTO
    elif c["NO_MEDIDO"]:
        rc = RC_NO_MEDIDO
    else:
        rc = RC_OK
    instrumento_decl = emitir_sobre()
    # Dos preguntas, dos RC: el agregado puede venir de las filas (1) o del instrumento (8),
    # y un 1 sobre las filas no debe ocultar que nadie más puede reproducir la medición.
    instrumento_decl["rc"] = _rc_estricto(RC_OK, instrumento_decl["estado"])
    if estricto:
        rc = _rc_estricto(rc, instrumento_decl["estado"])
    punteros_decl = None
    if punteros is not None:
        datos = Path(punteros).read_bytes()
        punteros_decl = {"origen": "auto: git ls-remote --heads --tags origin" if auto
                         else "fichero: %s" % punteros,
                         "punteros": len([l for l in datos.splitlines() if l.strip()]),
                         "sha256": hashlib.sha256(datos).hexdigest()[:16]}
    return rc, {"censo": str(censo_ruta), "repo": str(repo), "alcance": alcance,
                "medido_en": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "punteros": punteros_decl, "instrumento": instrumento_decl,
                "alcances": alcances, "commits_alcanzables": notas,
                "frescura_refs_publicadas": _frescura(repo),
                "filas": len(filas), "cuenta": c, "cuenta_por_alcance": cuenta,
                "no_verificables": detalle, "rc": rc,
                "base_publicada_por_el_censo": censo.get("base")}


def instrumento(repo: Path, rel: str, blob: str) -> Tuple[int, str]:
    """¿Un tercero que clona obtiene este blob en esta ruta?"""
    if not _es_repo(repo):
        return RC_NO_MEDIDO, "NO_MEDIDO: %s no es un árbol git" % repo
    rc, head = _git(repo, "rev-parse", "HEAD:%s" % rel)
    if rc == 0 and head.strip() == blob:
        return RC_OK, "EN_HEAD: HEAD:%s = %s" % (rel, blob[:12])
    rc, historia = _git(repo, "rev-list", "--all", "--", rel)
    if rc != 0:
        return RC_NO_MEDIDO, "NO_MEDIDO: sin historia para %s" % rel
    for rev in historia.split():
        rc, en_rev = _git(repo, "rev-parse", "%s:%s" % (rev, rel))
        if rc == 0 and en_rev.strip() == blob:
            return RC_OK, "EN_HISTORIA: %s:%s = %s (HEAD ya no lo tiene)" % (rev[:8], rel, blob[:12])
    return RC_DEFECTO, "NO_REPRODUCIBLE: %s no está en ningún commit de %s" % (blob[:12], rel)


def uno(*args: str, cwd: Path, env: dict) -> str:
    p = subprocess.run(["git"] + list(args), cwd=str(cwd), env=env,
                       capture_output=True, text=True, check=True)
    return p.stdout.strip()


def self_test() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="marco-"))
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(tmp),
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
           "GIT_AUTHOR_NAME": "marco", "GIT_AUTHOR_EMAIL": "marco@test",
           "GIT_COMMITTER_NAME": "marco", "GIT_COMMITTER_EMAIL": "marco@test"}
    fallos: List[str] = []
    try:
        repo = tmp / "repo"
        repo.mkdir()
        uno("init", "-q", "-b", "main", cwd=repo, env=env)
        (repo / "x.txt").write_text("1\n")
        uno("add", "x.txt", cwd=repo, env=env)
        uno("commit", "-qm", "uno", cwd=repo, env=env)
        viejo = uno("rev-parse", "HEAD", cwd=repo, env=env)
        # la punta de main cambia, para que el blob del primer commit sea historia y no HEAD
        (repo / "x.txt").write_text("fin\n")
        uno("commit", "-qam", "dos", cwd=repo, env=env)
        base = uno("rev-parse", "HEAD", cwd=repo, env=env)
        # rama con ref viva
        uno("checkout", "-q", "-b", "viva", cwd=repo, env=env)
        (repo / "x.txt").write_text("2\n")
        uno("commit", "-qam", "tres", cwd=repo, env=env)
        oid_viva = uno("rev-parse", "HEAD", cwd=repo, env=env)
        # commit huérfano: se commitea en detached y se abandona
        uno("checkout", "-q", "--detach", viejo, cwd=repo, env=env)
        (repo / "x.txt").write_text("3\n")
        uno("commit", "-qam", "tres", cwd=repo, env=env)
        oid_huerfano = uno("rev-parse", "HEAD", cwd=repo, env=env)
        uno("checkout", "-q", "main", cwd=repo, env=env)

        censo = {"base": "main", "ramas": [
            {"rama": "viva", "oid": oid_viva, "clase": "EN_VUELO"},
            {"rama": "huerfana", "oid": oid_huerfano, "clase": "EN_VUELO"},
            {"rama": "fantasma", "oid": "0" * 40, "clase": "ENTERRADA"},
            {"rama": "sin-oid", "clase": "ENTERRADA"},
            {"rama": "main", "oid": base, "clase": "FUSIONADA"},
        ]}
        ruta_censo = tmp / "censo.json"
        ruta_censo.write_text(json.dumps(censo))

        rc, res = auditar(ruta_censo, repo, "todas")
        esperado = {"EN_REF": 2, "SOLO_EN_ODB": 1, "AUSENTE": 1, "NO_MEDIDO": 1}
        if res["cuenta"] != esperado:
            fallos.append("todas: cuenta %s != %s" % (res["cuenta"], esperado))
        if rc != RC_DEFECTO:
            fallos.append("todas: RC %d != %d" % (rc, RC_DEFECTO))

        # sin refs publicadas, lo que hoy resuelve deja de resolver para un tercero
        rc2, res2 = auditar(ruta_censo, repo, "publicadas")
        if res2["cuenta"]["EN_REF"] != 0 or res2["cuenta"]["SOLO_EN_ODB"] != 3:
            fallos.append("publicadas: %s" % res2["cuenta"])
        if rc2 != RC_DEFECTO:
            fallos.append("publicadas: RC %d != %d" % (rc2, RC_DEFECTO))

        # tercer alcance: lo que anuncia el servidor no es lo que el clon tiene
        punteros = tmp / "ls-remote.txt"
        punteros.write_text("%s\trefs/heads/main\n" % base)
        rc7, res7 = auditar(ruta_censo, repo, "servidor", punteros)
        esperado7 = {"EN_REF": 1, "SOLO_EN_ODB": 2, "AUSENTE": 1, "NO_MEDIDO": 1}
        if res7["cuenta"] != esperado7:
            fallos.append("servidor: cuenta %s != %s" % (res7["cuenta"], esperado7))
        # una punta del servidor que el clon no tiene no se degrada a 0
        punteros_falso = tmp / "ls-remote-falso.txt"
        punteros_falso.write_text("%s\trefs/heads/otra\n" % ("0" * 40))
        rc8, res8 = auditar(ruta_censo, repo, "servidor", punteros_falso)
        if rc8 != RC_NO_MEDIDO or res8.get("estado") != "NO_MEDIDO":
            fallos.append("servidor inmedible: RC %d" % rc8)

        # una fila que sólo falla por ignorancia da RC 2, nunca 0
        solo_ignorancia = tmp / "censo2.json"
        solo_ignorancia.write_text(json.dumps({"ramas": [{"rama": "sin-oid"}]}))
        rc3, res3 = auditar(solo_ignorancia, repo, "todas")
        if rc3 != RC_NO_MEDIDO or res3["cuenta"]["NO_MEDIDO"] != 1:
            fallos.append("NO_MEDIDO aislado: RC %d" % rc3)

        # --estricto de punta a punta: con las filas limpias, el RC lo decide el instrumento
        limpio = tmp / "limpio.json"
        limpio.write_text(json.dumps({"ramas": [{"rama": "viva", "oid": oid_viva},
                                                {"rama": "main", "oid": base}]}))
        rc_limpio, _ = auditar(limpio, repo, "todas")
        estado_inst = emitir_sobre()["estado"]
        esperado_estricto = {"EN_HEAD": RC_OK, "EN_HISTORIA": RC_OK,
                             "NO_REPRODUCIBLE": RC_NO_REPRODUCIBLE,
                             "NO_MEDIDO": RC_NO_MEDIDO}[estado_inst]
        rce, rese = auditar(limpio, repo, "todas", estricto=True)
        if rc_limpio != RC_OK:
            fallos.append("censo limpio: RC %d != 0" % rc_limpio)
        if rce != esperado_estricto:
            fallos.append("estricto: RC %d != %d con instrumento %s" % (rce, esperado_estricto, estado_inst))
        if rese["instrumento"].get("rc") != esperado_estricto:
            fallos.append("rc del instrumento: %s != %d" % (rese["instrumento"].get("rc"), esperado_estricto))

        # instrumento: en HEAD, en historia, y sucio (no reproducible)
        blob_head = uno("rev-parse", "HEAD:x.txt", cwd=repo, env=env)
        rc4, msg = instrumento(repo, "x.txt", blob_head)
        if rc4 != RC_OK or not msg.startswith("EN_HEAD"):
            fallos.append("instrumento EN_HEAD: %d %s" % (rc4, msg))
        blob_viejo = uno("rev-parse", "%s:x.txt" % viejo, cwd=repo, env=env)
        rc5, msg = instrumento(repo, "x.txt", blob_viejo)
        if rc5 != RC_OK or not msg.startswith("EN_HISTORIA"):
            fallos.append("instrumento EN_HISTORIA: %d %s" % (rc5, msg))

        # el sobre automático: seis campos, y el estado sale de medir, no de declarar
        sobre = emitir_sobre(repo / "x.txt")
        for campo in ("ruta", "blob", "lineas", "medido_en", "estado", "detalle"):
            if campo not in sobre:
                fallos.append("sobre sin campo %s: %s" % (campo, sobre))
        if sobre.get("estado") != "EN_HEAD" or sobre.get("blob") != blob_head:
            fallos.append("sobre EN_HEAD: %s" % sobre)

        (repo / "x.txt").write_text("sucio\n")
        uno("add", "x.txt", cwd=repo, env=env)
        # `rev-parse x.txt` devuelve la cadena "x.txt", no un oid: la sonda anterior pasaba
        # por la razón equivocada. El blob sucio se pide con hash-object, como lo pide atcoder.py.
        blob_sucio = uno("hash-object", "x.txt", cwd=repo, env=env)
        uno("reset", "-q", "HEAD", "x.txt", cwd=repo, env=env)
        if not HEX.match(blob_sucio):
            fallos.append("fixture: el blob sucio no es un oid (%r)" % blob_sucio)
        rc6, msg = instrumento(repo, "x.txt", blob_sucio)
        if rc6 != RC_DEFECTO or not msg.startswith("NO_REPRODUCIBLE"):
            fallos.append("instrumento sucio: %d %s" % (rc6, msg))
        sobre_sucio = emitir_sobre(repo / "x.txt")
        if sobre_sucio.get("estado") != "NO_REPRODUCIBLE" or sobre_sucio.get("blob") != blob_sucio:
            fallos.append("sobre sucio: %s" % sobre_sucio)
        if emitir_sobre(tmp / "fuera-de-git.py").get("estado") != "NO_MEDIDO":
            fallos.append("sobre fuera de git debe ser NO_MEDIDO")
        for rc_in, estado, rc_out in ((RC_OK, "NO_REPRODUCIBLE", RC_NO_REPRODUCIBLE),
                                      (RC_OK, "NO_MEDIDO", RC_NO_MEDIDO),
                                      (RC_OK, "EN_HEAD", RC_OK),
                                      (RC_DEFECTO, "NO_REPRODUCIBLE", RC_DEFECTO)):
            if _rc_estricto(rc_in, estado) != rc_out:
                fallos.append("_rc_estricto(%d,%s) != %d" % (rc_in, estado, rc_out))
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError) as exc:
        fallos.append("excepción: %s" % exc)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if fallos:
        for f in fallos:
            print("FALLO · %s" % f)
        return RC_AUTOTEST
    print("VERDE · 11 sondas: 4 estados de fila · publicadas y servidor ≠ todas · puntero ausente no degrada "
          "· 3 estados de instrumento · sobre automático de 6 campos · precedencia 1 > 8 > 2 > 0 "
          "· --estricto de punta a punta")
    return RC_OK


def main(argv: Optional[List[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    p = argparse.ArgumentParser(prog="marco.py", description="audita la alcanzabilidad del marco de un censo")
    p.add_argument("--self-test", action="store_true")
    sub = p.add_subparsers(dest="cmd")

    a = sub.add_parser("auditar", help="clasifica cada fila del censo por alcanzabilidad de su oid")
    a.add_argument("--censo", required=True)
    a.add_argument("--repo", required=True)
    a.add_argument("--alcance", choices=["todas", "publicadas", "servidor"],
                   help="por defecto servidor si se pasa --ls-remote; si no, todas")
    a.add_argument("--ls-remote", metavar="auto|F",
                   help="`auto` mide los punteros del servidor con git ls-remote; F lee un fichero ya volcado")
    a.add_argument("--salida", help="escribe el resultado en JSON (p. ej. en custodia)")
    a.add_argument("--estricto", action="store_true",
                   help="RC 8 si el instrumento que mide no está en ningún commit")

    i = sub.add_parser("instrumento", help="¿el blob que produjo el censo está en un commit?")
    i.add_argument("--repo", required=True)
    i.add_argument("--ruta", required=True)
    i.add_argument("--blob", required=True)

    ns = p.parse_args(argv)
    if ns.self_test:
        return self_test()
    if ns.cmd == "auditar":
        censo, repo = Path(ns.censo), Path(ns.repo)
        if not censo.is_file():
            print("sin censo: %s" % censo, file=sys.stderr)
            return RC_ARGUMENTOS
        if not _es_repo(repo):
            print("sin árbol git: %s" % repo, file=sys.stderr)
            return RC_ARGUMENTOS
        alcance = ns.alcance or ("servidor" if ns.ls_remote else "todas")
        tmpdir = None
        punteros = None
        if ns.ls_remote == "auto":
            rc_ls, salida_ls = _git(repo, "ls-remote", "--heads", "--tags", "origin")
            if rc_ls != 0 or not salida_ls.strip():
                print("NO_MEDIDO · git ls-remote origin no devolvió punteros", file=sys.stderr)
                return RC_NO_MEDIDO
            tmpdir = tempfile.mkdtemp(prefix="marco-punteros-")
            punteros = Path(tmpdir) / "ls-remote.txt"
            punteros.write_text(salida_ls + "\n")
        elif ns.ls_remote:
            punteros = Path(ns.ls_remote)
        elif alcance == "servidor":
            print("el alcance servidor exige --ls-remote auto|F", file=sys.stderr)
            return RC_ARGUMENTOS
        try:
            rc, res = auditar(censo, repo, alcance, punteros,
                              auto=(ns.ls_remote == "auto"), estricto=ns.estricto)
        finally:
            if tmpdir:
                shutil.rmtree(tmpdir, ignore_errors=True)
        if ns.salida:
            Path(ns.salida).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n")
        print("marco · %s" % censo.name)
        inst = res.get("instrumento") or {}
        print("instrumento · %s %s · %s" % (inst.get("ruta", "?"),
                                            (inst.get("blob") or "—")[:8],
                                            inst.get("estado", "NO_MEDIDO")))
        if ns.estricto and inst.get("rc"):
            print("! instrumento no reproducible desde un clon: %s" % inst.get("detalle", ""),
                  file=sys.stderr)
        if "cuenta" not in res:
            print("NO_MEDIDO · %s" % res.get("causa"))
            print("RC %d" % rc)
            return rc
        print("filas %d · frescura de refs publicadas: %s" % (res["filas"], res["frescura_refs_publicadas"]))
        for alc, cc in res["cuenta_por_alcance"].items():
            marca = "←" if alc == alcance else " "
            print("  %s %-10s %s · EN_REF %d · SOLO_EN_ODB %d · AUSENTE %d · NO_MEDIDO %d" % (
                marca, alc, res["commits_alcanzables"][alc],
                cc["EN_REF"], cc["SOLO_EN_ODB"], cc["AUSENTE"], cc["NO_MEDIDO"]))
        tope = 20
        for d in res["no_verificables"][:tope]:
            print("  %-11s %-44s oid %s · %s" % (
                d["estado"], (d["rama"] or "")[:44], (d["oid"] or "—")[:8], d["causa"]))
        resto = len(res["no_verificables"]) - tope
        if resto > 0:
            print("  … y %d filas más (detalle completo con --salida)" % resto)
        print("RC %d" % rc)
        return rc
    if ns.cmd == "instrumento":
        rc, msg = instrumento(Path(ns.repo), ns.ruta, ns.blob)
        print(msg)
        print("RC %d" % rc)
        return rc
    p.print_help()
    return RC_ARGUMENTOS


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
