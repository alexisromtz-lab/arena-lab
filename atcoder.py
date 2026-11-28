#!/usr/bin/env python3
"""arena-lab · terreno medido + pre-registro de predicción (AtCoder).

Un veredicto sin predicción previa no es evidencia, es anécdota: este CLI
impone el orden en el disco y se niega a cerrar lo que no se abrió.

  atcoder.py listar   [--n 3]                       terreno medido de los últimos ABC
  atcoder.py predecir  <problema> --minutos N ...   predicción ANTES de abrir el problema
  atcoder.py veredicto <problema> --resultado AC    cierre de una predicción abierta
  atcoder.py estado                                 abiertas y parejas cerradas
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE = "https://kenkoooo.com/atcoder/resources"
CACHE = Path(os.environ.get("ARENA_CACHE", str(Path.home() / ".cache" / "arena-lab")))
LOG = Path(os.environ.get("ARENA_LOG", str(Path(__file__).resolve().parent / "predicciones.jsonl")))
TTL = 6 * 3600
UA = {"User-Agent": "arena-lab/0.1 (medicion local, un solo cliente)"}
VEREDICTOS = ("AC", "WA", "TLE", "MLE", "RE", "CE")

RC_OK, RC_USO, RC_NO_MEDIDO, RC_YA_ABIERTA, RC_SIN_PREDICCION, RC_YA_CERRADA = 0, 2, 3, 4, 5, 6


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


def _escalera(modelos: Dict[str, Any], problems: List[Dict[str, Any]], contest_id: str) -> Tuple[int, int]:
    """Pares adyacentes de la escalera del concurso y cuantos invierten el orden.

    Medido 28-nov-2026: dentro de una escalera disenada la dificultad es monotona
    al 96.5 % (abc: 35/1010). Los `adt_*` son conjuntos curados, no escaleras
    (adt_easy: 92/383), asi que la cifra viaja con cada prediccion en vez de
    quedarse como advertencia en la cabeza de quien la midio.
    """
    filas = [(p["problem_index"], p["id"]) for p in problems if p["contest_id"] == contest_id and _dif(modelos, p["id"]) is not None]
    filas.sort(key=lambda x: (len(x[0]), x[0]))
    pares = invs = 0
    for (_, a), (_, b) in zip(filas, filas[1:]):
        pares += 1
        if _dif(modelos, a) > _dif(modelos, b):
            invs += 1
    return pares, invs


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


def _apuntar(registro: Dict[str, Any]) -> None:
    with LOG.open("a", encoding="utf-8") as salida:
        salida.write(json.dumps(registro, ensure_ascii=False, sort_keys=True) + "\n")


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
    pares, invs = _escalera(modelos, problems, sujeto["contest_id"])
    registro = {
        "tipo": "prediccion",
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "problema": pid,
        "concurso": sujeto["contest_id"],
        "dificultad": _dif(modelos, pid),
        "fuente_terreno": "kenkoooo/problem-models@%s" % blob_m,
        "escalera": {"pares": pares, "inversiones": invs},
        "minutos": args.minutos,
        "cota": args.cota,
        "complejidad": args.complejidad,
    }
    if args.dry_run:
        print(json.dumps(registro, ensure_ascii=False, sort_keys=True))
        return RC_OK
    _apuntar(registro)
    print("abierta · %s · dif=%s · %.0f±%s min · %s · escalera %d/%d pares invertidos"
          % (pid, _fmt(registro["dificultad"]), args.minutos, args.cota,
             args.complejidad, invs, pares))
    return RC_OK


def cmd_veredicto(args: argparse.Namespace) -> int:
    filas = _leer_log()
    pid = args.problema
    prediccion = _abierta(filas, pid)
    if prediccion is None:
        print("RC %d · no hay predicción previa para %s: el veredicto no se registra" % (RC_SIN_PREDICCION, pid), file=sys.stderr)
        return RC_SIN_PREDICCION
    if _cerrada(filas, pid):
        print("RC %d · %s ya fue cerrado" % (RC_YA_CERRADA, pid), file=sys.stderr)
        return RC_YA_CERRADA
    esperado = prediccion["minutos"]
    registro = {
        "tipo": "veredicto",
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "problema": pid,
        "resultado": args.resultado,
        "minutos_reales": args.minutos,
        "minutos_predichos": esperado,
        "dentro_de_cota": abs(args.minutos - esperado) <= prediccion["cota"],
    }
    _apuntar(registro)
    marca = "DENTRO" if registro["dentro_de_cota"] else "FUERA"
    print("cerrada · %s · %s · %.0f min reales vs %.0f±%s predichos · %s" % (pid, args.resultado, args.minutos, esperado, prediccion["cota"], marca))
    return RC_OK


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
    sub.add_parser("testigo", help="integridad del terreno cacheado").set_defaults(func=cmd_testigo)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return RC_USO
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
