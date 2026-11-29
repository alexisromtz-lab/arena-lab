#!/usr/bin/env python3
"""arena-lab · terreno medido + pre-registro de predicción (AtCoder).

Un veredicto sin predicción previa no es evidencia, es anécdota: este CLI
impone el orden en el disco y se niega a cerrar lo que no se abrió.

  atcoder.py listar   [--n 3]                       terreno medido de los últimos ABC
  atcoder.py predecir  <problema> --minutos N ...   predicción ANTES de abrir el problema
  atcoder.py veredicto <problema> --resultado AC    cierre de una predicción abierta
  atcoder.py estado                                 abiertas y parejas cerradas
  atcoder.py sello [--estricto]                     el sobre contra la línea 1; --estricto exige marco en un commit
  atcoder.py escalera [prefijo]                     monotonia de dificultad por concurso, con su cota
  atcoder.py cota <k> <p> --universo censo|muestra|dependencia   si una cifra k/p se puede citar, y con que tenor
  atcoder.py testigo                                integridad del terreno cacheado
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE = "https://kenkoooo.com/atcoder/resources"
CACHE = Path(os.environ.get("ARENA_CACHE", str(Path.home() / ".cache" / "arena-lab")))
LOG = Path(os.environ.get("ARENA_LOG", str(Path(__file__).resolve().parent / "predicciones.jsonl")))
MANIFIESTO = Path(os.environ.get(
    "ARENA_MANIFIESTO", str(Path.home() / ".platino" / "custodia" / "predicciones-manifiesto.json")))
TTL = 6 * 3600
UA = {"User-Agent": "arena-lab/0.1 (medicion local, un solo cliente)"}
VEREDICTOS = ("AC", "WA", "TLE", "MLE", "RE", "CE")
# Pares adyacentes minimos para que "0 inversiones" certifique una tasa <= 5 %.
# Clopper-Pearson con 0 exitos: la cota es 1 - 0.05**(1/p), y baja del 5 % en p = 59.
# Derivado, no copiado: si la regla del 5 % cambia, el umbral cambia solo.
ALFA_INVERSION = 0.05
PARES_MIN = next(p for p in range(1, 5000) if 1 - ALFA_INVERSION ** (1.0 / p) <= ALFA_INVERSION)

RC_OK, RC_USO, RC_NO_MEDIDO, RC_YA_ABIERTA, RC_SIN_PREDICCION, RC_YA_CERRADA = 0, 2, 3, 4, 5, 6
# El registro no puede fechar su propio marco si la fila no declara qué binario la escribió.
RC_SELLO_ROTO = 7
# El sello prueba que la fila declara su marco; no que ese marco sea alcanzable desde un
# commit. Un blob suelto vive en el ODB hasta el gc: un tercero que clona no lo recibe.
RC_NO_REPRODUCIBLE = 8


def _bajar(nombre: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    destino = CACHE / (nombre + ".json")
    if destino.exists() and time.time() - destino.stat().st_mtime < TTL:
        return destino
    peticion = urllib.request.Request(BASE + "/" + nombre + ".json", headers=UA)
    with urllib.request.urlopen(peticion, timeout=30) as respuesta:
        datos = respuesta.read()
    destino.write_bytes(datos)
    return destino


def _cargar(nombre: str) -> Tuple[Any, str]:
    ruta = _bajar(nombre)
    return json.loads(ruta.read_text(encoding="utf-8")), hashlib.sha256(ruta.read_bytes()).hexdigest()[:12]


def _abcs(contests: List[Dict[str, Any]], ahora: int) -> List[Dict[str, Any]]:
    filas = [
        c
        for c in contests
        if c["id"].startswith("abc")
        and c["id"][3:].isdigit()
        and c["start_epoch_second"] + c["duration_second"] < ahora
    ]
    filas.sort(key=lambda c: c["start_epoch_second"], reverse=True)
    return filas


def _problemas(contest_id: str, problems: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    filas = [p for p in problems if p["contest_id"] == contest_id]
    filas.sort(key=lambda p: (len(p["problem_index"]), p["problem_index"]))
    return filas


def _cota95(invs: int, pares: int) -> float:
    """Cota superior 95 % (Clopper-Pearson) de la tasa de inversion.

    Resuelve P(X <= invs | pares, t) = 0.05. Con invs = 0 colapsa a
    1 - 0.05**(1/pares): hace falta pasar de PARES_MIN (59) para que la cota
    baje del 5 %. Por debajo, "0 inversiones" no dice "escalera perfecta": con
    6 pares deja la cota en 39 % y con 3 en 63 %, que es no decir nada.
    """
    if pares <= 0:
        return 1.0
    if invs >= pares:
        return 1.0
    log_alfa = math.log(ALFA_INVERSION)

    def logcdf(t: float) -> float:
        lt, l1t = math.log(t), math.log1p(-t)
        terminos = [math.lgamma(pares + 1) - math.lgamma(i + 1) - math.lgamma(pares - i + 1)
                    + i * lt + (pares - i) * l1t for i in range(invs + 1)]
        tope = max(terminos)
        return tope + math.log(sum(math.exp(x - tope) for x in terminos))

    lo, hi = invs / pares, 1.0 - 1e-12
    for _ in range(60):
        medio = (lo + hi) / 2
        if logcdf(medio) > log_alfa:
            lo = medio
        else:
            hi = medio
    return hi


def _juicio(pares: int, invs: int) -> str:
    """La escalera se publica con su cota: sin ella, 0/6 se lee como virtud."""
    cota = 100 * _cota95(invs, pares)
    objetivo = 100 * ALFA_INVERSION
    if cota <= objetivo:
        return "cota95 %.1f %% · certifica inversion <= %g %%" % (cota, objetivo)
    falta = " (faltan %d pares)" % (PARES_MIN - pares) if invs == 0 and pares < PARES_MIN else ""
    return "cota95 %.1f %% · NO certifica el %g %% de inversion%s" % (cota, objetivo, falta)


def _escalera(modelos: Dict[str, Any], problems: List[Dict[str, Any]], prefijo: str) -> Tuple[int, int, int]:
    """Pares adyacentes y cuantos invierten el orden, sumados por concurso.

    `prefijo` acota la poblacion: "" (todo), "abc", "adt_easy". Medido
    28-nov-2026: dentro de una escalera disenada la dificultad es monotona
    (abc 35/1010) y los `adt_*` son conjuntos curados, no escaleras (92/383).
    Un concurso suelto no sostiene la misma frase: abc486 da 0/6 y su cota95 es
    39 %, asi que la salvedad viaja con la cota en vez de en la cabeza.
    """
    por_concurso: Dict[str, List[Tuple[str, str]]] = {}
    for p in problems:
        if p["contest_id"].startswith(prefijo) and _dif(modelos, p["id"]) is not None:
            por_concurso.setdefault(p["contest_id"], []).append((p["problem_index"], p["id"]))
    pares = invs = 0
    for filas in por_concurso.values():
        filas.sort(key=lambda x: (len(x[0]), x[0]))
        for (_, a), (_, b) in zip(filas, filas[1:]):
            pares += 1
            invs += _dif(modelos, a) > _dif(modelos, b)
    return pares, invs, len(por_concurso)


def _dif(modelos: Dict[str, Any], pid: str) -> Optional[float]:
    return (modelos.get(pid) or {}).get("difficulty")


def _fmt(dif: Optional[float]) -> str:
    return "NO_MEDIDO" if dif is None else ("%.0f" % dif)


def _leer_log() -> List[Dict[str, Any]]:
    if not LOG.exists():
        return []
    filas = []
    for linea in LOG.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea:
            try:
                filas.append(json.loads(linea))
            except ValueError:
                continue
    return filas


def _instrumento() -> Dict[str, Any]:
    """El binario que escribe la fila, medido en el momento de escribirla.

    `git hash-object` sobre el árbol de trabajo: si el archivo corre sin commitear, el
    blob medido es el del contenido que de verdad se ejecutó, no el de HEAD.
    """
    ruta = Path(__file__).resolve()
    try:
        blob = subprocess.run(["git", "-C", str(ruta.parent), "hash-object", ruta.name],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        blob = "NO_MEDIDO"
    return {"ruta": ruta.name, "blob": blob,
            "lineas": len(ruta.read_text(encoding="utf-8").splitlines())}


def _reproducible(blob: str) -> Tuple[str, str]:
    """¿Un tercero que clona el repo obtiene este blob en esta ruta?

    `_apuntar` mide el blob del árbol de trabajo: honesto, pero si el archivo corría
    sucio ese blob no está en ningún commit y la fila no la puede reproducir nadie más.
    `git cat-file -e` no sirve de prueba —un blob suelto sobrevive hasta el gc—: se exige
    que algún commit lo tenga en `rel`. Cuatro estados, y sólo uno es "no sobrevive".

    Límite declarado: mide la ruta actual del archivo; un renombrado anterior a la fila
    devuelve EN_HISTORIA o NO_REPRODUCIBLE, nunca un 0 falso.
    """
    ruta = Path(__file__).resolve()
    try:
        tope = subprocess.run(["git", "-C", str(ruta.parent), "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "NO_MEDIDO", "sin árbol git: no hay contra qué medir alcanzabilidad"
    try:
        rel = ruta.relative_to(Path(tope)).as_posix()
    except ValueError:
        return "NO_MEDIDO", "%s vive fuera de %s" % (ruta.name, tope)

    def en(rev: str) -> Optional[str]:
        try:
            salida = subprocess.run(["git", "-C", tope, "rev-parse", "%s:%s" % (rev, rel)],
                                    capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None
        return salida or None

    if en("HEAD") == blob:
        return "EN_HEAD", "HEAD:%s = %s" % (rel, blob[:8])
    try:
        historia = subprocess.run(["git", "-C", tope, "rev-list", "--all", "--", rel],
                                  capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return "NO_MEDIDO", "sin historia para %s" % rel
    for rev in historia:
        if en(rev) == blob:
            return "EN_HISTORIA", "%s:%s = %s (HEAD ya no lo tiene)" % (rev[:8], rel, blob[:8])
    return "NO_REPRODUCIBLE", "blob %s no está en ningún commit de %s (%d commits tocados)" % (
        blob[:8], rel, len(historia))


def _apuntar(registro: Dict[str, Any]) -> None:
    # setdefault, no asignación: ninguna fila sale sin marco, y quien ya lo declaró manda.
    registro.setdefault("instrumento", _instrumento())
    with LOG.open("a", encoding="utf-8") as salida:
        salida.write(json.dumps(registro, ensure_ascii=False, sort_keys=True) + "\n")


def _sello(estricto: bool = False) -> Tuple[int, List[str]]:
    """Contrasta el sobre del manifiesto contra el log EN USO.

    Dos coordenadas, y sólo una caduca: el manifiesto sella `sha256(línea 1)` porque
    `_apuntar` abre en modo 'a' y nunca reescribe; `sha256(archivo)` cambia en el primer
    cierre. Las filas anteriores a `lineas_al_sellar` quedan cubiertas por esa digest (no
    pueden declarar su instrumento sin romperla); las posteriores tienen que declararlo.

    Un manifiesto que sella otro archivo no dice nada de éste: NO_MEDIDO, nunca 0.

    `estricto` añade la segunda pregunta: ¿ese marco lo tiene un commit? Precedencia
    declarada: 7 (registro no cuadra) > 8 (marco no reproducible) > 3 (no medible) > 0.
    """
    if not MANIFIESTO.exists():
        return RC_NO_MEDIDO, ["sin manifiesto en %s" % MANIFIESTO]
    sobre = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    declarado = Path(sobre["registro"]["ruta"]).resolve()
    if declarado != LOG.resolve():
        return RC_NO_MEDIDO, ["el manifiesto sella %s, no %s" % (declarado, LOG.resolve())]
    if not LOG.exists():
        return RC_NO_MEDIDO, ["el log %s no existe" % LOG]

    # `head -1 | shasum -a 256` incluye el salto de línea: la digest se toma igual.
    primera = LOG.read_bytes().split(b"\n")[0] + b"\n"
    digest = hashlib.sha256(primera).hexdigest()
    esperado = sobre["registro"]["sha256_linea_1"]
    defectos: List[str] = []
    if digest != esperado:
        defectos.append("línea 1: sha256 %s ≠ declarado %s" % (digest[:8], esperado[:8]))

    selladas = int(sobre["registro"]["lineas_al_sellar"])
    filas = _leer_log()
    for n, fila in enumerate(filas[selladas:], start=selladas + 1):
        inst = fila.get("instrumento") or {}
        if not inst.get("blob") or inst["blob"] == "NO_MEDIDO":
            defectos.append("línea %d · %s/%s no declara instrumento"
                            % (n, fila.get("tipo"), fila.get("problema")))
    if defectos:
        return RC_SELLO_ROTO, defectos
    if estricto:
        rotos: List[str] = []
        sin_medir: List[str] = []
        en_historia: List[str] = []
        for n, fila in enumerate(filas[selladas:], start=selladas + 1):
            blob = (fila.get("instrumento") or {}).get("blob") or ""
            if not blob or blob == "NO_MEDIDO":
                continue  # ya es defecto del sello, no del estricto
            estado, detalle = _reproducible(blob)
            if estado == "NO_REPRODUCIBLE":
                rotos.append("línea %d · %s" % (n, detalle))
            elif estado == "NO_MEDIDO":
                sin_medir.append("línea %d · %s" % (n, detalle))
            elif estado == "EN_HISTORIA":
                en_historia.append("línea %d · %s" % (n, detalle))
        if rotos:
            return RC_NO_REPRODUCIBLE, rotos
        if sin_medir:
            return RC_NO_MEDIDO, sin_medir
    else:
        en_historia = []
    return RC_OK, ["sello íntegro · línea 1 %s · %d filas · prefijo sellado %d%s"
                   % (digest[:8], len(filas), selladas, " · marco reproducible" if estricto else "")] + en_historia


def _cerrada(filas: List[Dict[str, Any]], pid: str) -> bool:
    return any(f.get("problema") == pid and f.get("tipo") == "veredicto" for f in filas)


def _abierta(filas: List[Dict[str, Any]], pid: str) -> Optional[Dict[str, Any]]:
    """Predicción pendiente: la última del problema sólo si no tiene veredicto."""
    if _cerrada(filas, pid):
        return None
    for fila in reversed(filas):
        if fila.get("problema") == pid and fila.get("tipo") == "prediccion":
            return fila
    return None


def cmd_listar(args: argparse.Namespace) -> int:
    contests, blob_c = _cargar("contests")
    problems, _ = _cargar("problems")
    modelos, blob_m = _cargar("problem-models")
    ahora = int(time.time())
    print("fuente: kenkoooo.com/atcoder/resources · contests@%s · problem-models@%s" % (blob_c, blob_m))
    for c in _abcs(contests, ahora)[: args.n]:
        cuando = time.strftime("%Y-%m-%d %H:%M", time.localtime(c["start_epoch_second"]))
        print("\n%s · %s · %s" % (c["id"], c["title"], cuando))
        for p in _problemas(c["id"], problems):
            print("  %2s  %-14s dif=%-9s %s" % (p["problem_index"], p["id"], _fmt(_dif(modelos, p["id"])), p["title"]))
    print("\nNOTA: dificultad negativa es normal en A/B: la escala es relativa a una población con rating.")
    return RC_OK


def cmd_predecir(args: argparse.Namespace) -> int:
    problems, _ = _cargar("problems")
    modelos, blob_m = _cargar("problem-models")
    pid = args.problema
    sujeto = next((p for p in problems if p["id"] == pid), None)
    if sujeto is None:
        print("RC %d · el problema %s no existe en el índice medido" % (RC_NO_MEDIDO, pid), file=sys.stderr)
        return RC_NO_MEDIDO
    if _dif(modelos, pid) is None and not args.forzar:
        print("RC %d · %s no tiene dificultad medida (nunca entro al ajuste IRT): sin terreno no hay cota. Usa --forzar para registrar NO_MEDIDO"
              % (RC_NO_MEDIDO, pid), file=sys.stderr)
        return RC_NO_MEDIDO
    filas = _leer_log()
    if _cerrada(filas, pid):
        print("RC %d · %s ya tiene veredicto: un pre-registro posterior no mide nada" % (RC_YA_CERRADA, pid), file=sys.stderr)
        return RC_YA_CERRADA
    if _abierta(filas, pid) is not None:
        print("RC %d · ya hay una predicción abierta para %s: se cierra antes de abrir otra" % (RC_YA_ABIERTA, pid), file=sys.stderr)
        return RC_YA_ABIERTA
    pares, invs, _ = _escalera(modelos, problems, sujeto["contest_id"])
    cota95 = _cota95(invs, pares)
    registro = {
        "tipo": "prediccion",
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "problema": pid,
        "concurso": sujeto["contest_id"],
        "dificultad": _dif(modelos, pid),
        "fuente_terreno": "kenkoooo/problem-models@%s" % blob_m,
        "escalera": {"pares": pares, "inversiones": invs,
                     "cota95": round(cota95, 4), "certifica": cota95 <= ALFA_INVERSION},
        "minutos": args.minutos,
        "cota": args.cota,
        "complejidad": args.complejidad,
    }
    if args.dry_run:
        print(json.dumps(dict(registro, instrumento=_instrumento()), ensure_ascii=False, sort_keys=True))
        return RC_OK
    _apuntar(registro)
    print("abierta · %s · dif=%s · %.0f±%s min · %s · escalera %d/%d pares invertidos · %s"
          % (pid, _fmt(registro["dificultad"]), args.minutos, args.cota,
             args.complejidad, invs, pares, _juicio(pares, invs)))
    return RC_OK


def cmd_escalera(args: argparse.Namespace) -> int:
    problems, _ = _cargar("problems")
    modelos, blob_m = _cargar("problem-models")
    pares, invs, concursos = _escalera(modelos, problems, args.prefijo)
    print("fuente: kenkoooo/problem-models@%s · prefijo '%s' · %d concursos" % (blob_m, args.prefijo, concursos))
    if pares == 0:
        print("RC %d · el prefijo no tiene un solo par adyacente con dificultad medida" % RC_NO_MEDIDO, file=sys.stderr)
        return RC_NO_MEDIDO
    print("  pares adyacentes : %d" % pares)
    print("  inversiones      : %d (%.2f %%)" % (invs, 100.0 * invs / pares))
    print("  juicio           : %s" % _juicio(pares, invs))
    print("  pares minimos    : %d (derivado: 1 - %g**(1/p) <= %g)" % (PARES_MIN, ALFA_INVERSION, ALFA_INVERSION))
    return RC_OK


def cmd_veredicto(args: argparse.Namespace) -> int:
    filas = _leer_log()
    pid = args.problema
    prediccion = _abierta(filas, pid)
    if _cerrada(filas, pid):
        print("RC %d · %s ya fue cerrado" % (RC_YA_CERRADA, pid), file=sys.stderr)
        return RC_YA_CERRADA
    if prediccion is None:
        print("RC %d · no hay predicción previa para %s: el veredicto no se registra" % (RC_SIN_PREDICCION, pid), file=sys.stderr)
        return RC_SIN_PREDICCION
    rc_sello, lineas_sello = _sello()
    if rc_sello == RC_SELLO_ROTO:
        for linea in lineas_sello:
            print("! " + linea, file=sys.stderr)
        print("RC %d · sello roto: no se anexa sobre un registro que no cuadra con su sobre" % RC_SELLO_ROTO,
              file=sys.stderr)
        return RC_SELLO_ROTO
    if rc_sello == RC_NO_MEDIDO:
        print("NO_MEDIDO · sello no medible (%s): se anexa sin verificar" % lineas_sello[0], file=sys.stderr)
    esperado = prediccion["minutos"]
    instrumento = _instrumento()
    estado_marco, detalle_marco = _reproducible(instrumento["blob"])
    if estado_marco != "EN_HEAD":
        print("aviso · la fila declara %s, pero %s: comitea atcoder.py si el recibo tiene que sobrevivirte"
              % (instrumento["blob"][:8], detalle_marco), file=sys.stderr)
    registro = {
        "tipo": "veredicto",
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "problema": pid,
        "resultado": args.resultado,
        "minutos_reales": args.minutos,
        "minutos_predichos": esperado,
        "dentro_de_cota": abs(args.minutos - esperado) <= prediccion["cota"],
        "instrumento": instrumento,
    }
    _apuntar(registro)
    marca = "DENTRO" if registro["dentro_de_cota"] else "FUERA"
    print("cerrada · %s · %s · %.0f min reales vs %.0f±%s predichos · %s" % (pid, args.resultado, args.minutos, esperado, prediccion["cota"], marca))
    return RC_OK


def cmd_sello(args: argparse.Namespace) -> int:
    rc, lineas = _sello(estricto=getattr(args, "estricto", False))
    for linea in lineas:
        print(("! " if rc else "  ") + linea, file=sys.stderr if rc else sys.stdout)
    return rc


def cmd_estado(args: argparse.Namespace) -> int:
    filas = _leer_log()
    abiertas, cerradas = [], []
    for fila in filas:
        if fila.get("tipo") != "prediccion":
            continue
        if _cerrada(filas, fila["problema"]):
            veredicto = next(f for f in filas if f.get("tipo") == "veredicto" and f.get("problema") == fila["problema"])
            cerradas.append((fila, veredicto))
        else:
            abiertas.append(fila)
    print("abiertas: %d" % len(abiertas))
    for fila in abiertas:
        print("  %-14s dif=%-9s %.0f±%s min · %s" % (fila["problema"], _fmt(fila["dificultad"]), fila["minutos"], fila["cota"], fila["complejidad"]))
    print("cerradas: %d" % len(cerradas))
    for fila, veredicto in cerradas:
        print("  %-14s dif=%-9s %s · %.0f min · %s" % (
            fila["problema"], _fmt(fila["dificultad"]), veredicto["resultado"],
            veredicto["minutos_reales"], "DENTRO" if veredicto["dentro_de_cota"] else "FUERA"))
    if cerradas:
        dentro = sum(1 for _, v in cerradas if v["dentro_de_cota"])
        ac = sum(1 for _, v in cerradas if v["resultado"] == "AC")
        print("cota cumplida: %d/%d · AC: %d/%d" % (dentro, len(cerradas), ac, len(cerradas)))
    return RC_OK


def cmd_testigo(args: argparse.Namespace) -> int:
    """Integridad del terreno cacheado, con invariantes medidos (no con formulas).

    Descartado: relacionar `intercept` con `difficulty`. Medido 28-nov-2026 sobre
    5239 modelos: `intercept` vive en [5.137, 15.766] (cero casos >= 400), y la
    formula 400*(1-ln(400/intercept)) da error absoluto mediano de 2317 puntos
    (p90 3854). Un testigo construido asi marcaria el 100 % del corpus como
    corrupto. Lo que si se sostiene: signo de slope, signo de discrimination y
    equivalencia exacta entre difficulty ausente e irt_users fuera del modelo
    (286/286, 0 violaciones, medido 28-nov-2026).

    `sin slope` no es `sin terreno`: de los 515 modelos sin slope, 411 traen
    difficulty con otra parametrizacion (discrimination) y 104 solo traen
    is_experimental. Publicar el 515 sin descomponerlo invita a leer un
    NO_MEDIDO donde hay terreno.
    """
    modelos, blob = _cargar("problem-models")
    con = [(k, v) for k, v in modelos.items() if v.get("difficulty") is not None]
    defectos = []

    sin_slope = [k for k, v in modelos.items() if v.get("slope") is None]
    mal_slope = [k for k, v in modelos.items() if v.get("slope") is not None and v["slope"] >= 0]
    mal_disc = [k for k, v in con if (v.get("discrimination") or 0) <= 0]
    sin_fit = {k for k, v in modelos.items() if "irt_users" not in v}
    sin_dif = {k for k, v in modelos.items() if v.get("difficulty") is None}

    if mal_slope:
        defectos.append("slope >= 0 en %d modelos: %s" % (len(mal_slope), mal_slope[:3]))
    if mal_disc:
        defectos.append("discrimination <= 0 en %d modelos: %s" % (len(mal_disc), mal_disc[:3]))
    if sin_fit != sin_dif:
        defectos.append("difficulty ausente y ajuste IRT ausente no coinciden (%d vs %d)" % (len(sin_dif), len(sin_fit)))

    print("fuente: kenkoooo/problem-models@%s · %d modelos" % (blob, len(modelos)))
    sin_slope_dif = sum(1 for k in sin_slope if modelos[k].get("difficulty") is not None)
    print("  slope < 0            : %d · slope >= 0: %d"
          % (len(modelos) - len(mal_slope) - len(sin_slope), len(mal_slope)))
    print("  sin slope            : %d · de ellos con difficulty: %d · sin terreno: %d"
          % (len(sin_slope), sin_slope_dif, len(sin_slope) - sin_slope_dif))
    print("  discrimination > 0   : %d/%d" % (len(con) - len(mal_disc), len(con)))
    print("  NO_MEDIDO con causa  : %d (nunca entraron al ajuste IRT)" % len(sin_dif))
    print("  experimental         : %d (marcados, no bloquean)" % sum(1 for v in modelos.values() if v.get("is_experimental")))
    for defecto in defectos:
        print("DEFECTO: " + defecto, file=sys.stderr)
    return RC_OK if not defectos else 1


def cmd_cota(args: argparse.Namespace) -> int:
    """La cota de `_cota95`, fuera de AtCoder: decide si una cifra se puede citar.

    Un universo enumerado no admite cota. `0/338` es **cero**, no "0,88 %": la
    cota de Clopper-Pearson supone extracciones intercambiables de un universo
    mayor, y sobre un censo completo sustituye una certeza por una probabilidad
    que nadie sorteo. Sobre una serie que sigue generandose (los ABC de manana)
    la cota si vale, pero acota una tasa **prospectiva**: en pasado manda el
    cociente exacto y la cota solo describe observaciones futuras.
    """
    k, p = args.invs, args.pares
    if p <= 0 or k < 0 or k > p:
        print("RC %d · hacen falta 0 <= casos <= pares y pares > 0" % RC_USO, file=sys.stderr)
        return RC_USO
    exacto = 100.0 * k / p
    if args.universo == "censo":
        print("censo · %d/%d = %.2f %% exacto · sin cota: el universo esta enumerado" % (k, p, exacto))
        if k == 0:
            print("  %d elementos, 0 excepciones: eso es un cero, no un intervalo" % p)
        return RC_OK
    if args.universo == "dependencia":
        print("dependencia · %d/%d = %.2f %% observado · sin cota: las unidades comparten generador"
              % (k, p, exacto))
        print("  no hay p intercambiable: sumar unidades no compra evidencia sobre una clase"
              " de fallo que nadie enumero")
        return RC_OK
    cota = 100 * _cota95(k, p)
    print("muestra · %d/%d = %.2f %% observado · cota95 prospectiva %.2f %%" % (k, p, exacto, cota))
    if cota <= 100 * ALFA_INVERSION:
        print("  juicio: certifica tasa <= %g %% en observaciones futuras" % (100 * ALFA_INVERSION))
    else:
        print("  juicio: no certifica el %g %% hacia adelante" % (100 * ALFA_INVERSION))
    return RC_OK


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="arena-lab · terreno medido y pre-registro de predicción")
    sub = parser.add_subparsers(dest="orden")

    p_listar = sub.add_parser("listar", help="terreno medido de los últimos ABC")
    p_listar.add_argument("--n", type=int, default=1)
    p_listar.set_defaults(func=cmd_listar)

    p_pre = sub.add_parser("predecir", help="abrir una predicción antes de ver el problema")
    p_pre.add_argument("problema")
    p_pre.add_argument("--minutos", type=float, required=True)
    p_pre.add_argument("--cota", type=float, default=50.0, help="holgura aceptada en minutos")
    p_pre.add_argument("--complejidad", default="NO_DECLARADA")
    p_pre.add_argument("--dry-run", action="store_true")
    p_pre.add_argument("--forzar", action="store_true", help="registra aunque el terreno sea NO_MEDIDO")
    p_pre.set_defaults(func=cmd_predecir)

    p_ver = sub.add_parser("veredicto", help="cerrar una predicción abierta")
    p_ver.add_argument("problema")
    p_ver.add_argument("--resultado", required=True, choices=VEREDICTOS)
    p_ver.add_argument("--minutos", type=float, required=True)
    p_ver.set_defaults(func=cmd_veredicto)

    sub.add_parser("estado", help="predicciones abiertas y parejas cerradas").set_defaults(func=cmd_estado)
    p_sello = sub.add_parser("sello", help="el sobre del manifiesto contra la línea 1 y el marco de cada fila")
    p_sello.add_argument("--estricto", action="store_true",
                         help="además exige que el blob del marco esté en un commit (RC 8 si no)")
    p_sello.set_defaults(func=cmd_sello)
    sub.add_parser("testigo", help="integridad del terreno cacheado").set_defaults(func=cmd_testigo)

    p_esc = sub.add_parser("escalera", help="monotonia de la dificultad dentro de cada concurso")
    p_esc.add_argument("prefijo", nargs="?", default="", help="'abc', 'adt_easy'; vacio = todo")
    p_esc.set_defaults(func=cmd_escalera)

    p_cot = sub.add_parser("cota", help="si una cifra k/p se puede citar, y con que tenor")
    p_cot.add_argument("invs", type=int, help="casos observados (inversiones, derivas, excepciones)")
    p_cot.add_argument("pares", type=int, help="pares o elementos del denominador")
    p_cot.add_argument("--universo", required=True, choices=["censo", "muestra", "dependencia"],
                       help="censo = enumerado y cerrado · muestra = se infiere a un universo mayor"
                            " · dependencia = las unidades comparten generador (un self-test)")
    p_cot.set_defaults(func=cmd_cota)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return RC_USO
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
