# arena-lab

Banco de práctica competitiva **fuera** del corpus (`platino-labs`). No es un séptimo
universo: entra por su propio namespace (`~/arena-lab`) y no exporta actas, huellas ni tuplas.

## Piezas

| pieza | qué mide | por qué |
|---|---|---|
| `atcoder.py listar` | dificultad publicada por problema (kenkoooo · `problem-models`) | terreno **declarado antes** de la corrida |
| `atcoder.py predecir` | predicción de tiempo con `cota`, anclada al blob del terreno y a la escalera de su concurso | una predicción sin terreno no tiene `cota_error`, y una escala que no ordena no es cota |
| `atcoder.py veredicto` | veredicto tipado (`AC`/`WA`/`TLE`/`MLE`/`RE`/`CE`) | el juez re-verifica; el ranking no |
| `atcoder.py testigo` | integridad del caché: `slope<0` (4724 · sin slope 515, de ellos 411 **con** `difficulty` y 104 sin terreno), `discrimination>0` 4953/4953, `difficulty` ausente ⟺ sin ajuste IRT (286/286) | un testigo construido con fórmulas inventadas marcaría el 100 % como corrupto |
| `atcoder.py estado` | cota cumplida y AC sobre predicciones cerradas | el puntaje es del instrumento, no de la plataforma |

El CLI **se niega** a registrar un veredicto sin predicción previa (`RC 5`) y a abrir dos
predicciones sobre el mismo problema (`RC 4`). Ese es el único mecanismo: si el orden no
está en el disco, no ocurrió.

## Uso

```sh
python3 atcoder.py listar --n 1
python3 atcoder.py predecir abc486_d --minutos 25 --cota 8 --complejidad "O(N log N)"
python3 atcoder.py veredicto abc486_d --resultado AC --minutos 31
python3 atcoder.py testigo
python3 atcoder.py estado
```

Caché en `~/.cache/arena-lab` (TTL 6 h), bitácora en `predicciones.jsonl`, sólo stdlib.

## Frontera

AtCoder es **evidencia** porque publica dificultad antes de la corrida. Codeforces y LeetCode
son ejercicio de volumen: su rating mide la población, no la dificultad. AHC, Euler, AoC y
CodinGame no entran todavía — sin terreno declarado no hay cota que declarar.

## Escalera intra-concurso (medido 28-nov-2026)

¿Ordena la dificultad publicada la escalera de su propio concurso? Pares adyacentes por
`problem_index` con `problem-models@79b46e74ae8c` + `problems@633740828d98`:

| población | inversiones / pares | tasa |
|---|---|---|
| global (1622 concursos) | 295 / 3308 | **8,92 %** |
| `abc` | 35 / 1010 | **3,5 %** |
| `arc` | 57 / 805 | 7,1 % |
| `agc` | 41 / 342 | 12,0 % |
| `adt_easy_*` | 92 / 383 | 24,0 % |

El 8,92 % global **no** es un defecto de la escala: los `adt_*` (AtCoder Daily Training) son
conjuntos curados de problemas arbitrarios, no escaleras diseñadas — `adt_all_20261117_1`
tiene escalera `[787, 586, 2096, 2026]`. Dentro de una escalera diseñada la monotonía es del
**96,5 %** (una inversión cada 29 pares). Por eso `predecir` graba `escalera` en cada
predicción: la salvedad viaja con el registro en vez de quedarse en la cabeza de quien la midió.
`abc486` es monótono: `[-786, -425, 149, 676, 1208, 2149, 2573]`, 0/6.

**Test degenerado, documentado para no repetirlo.** Ordenar los 4542 modelos con `intercept` y
`difficulty` por `intercept` y partir los pares en intra/inter-concurso deja **3 pares
intra-concurso de 4541** (0,07 %): compare 3 contra 4538 y no decide nada. Es `ALL NO ES UN
UNIVERSO` aplicado a una estadística.

## Testigo descartado (medido 28-nov-2026, `problem-models@79b46e74ae8c`)

Relacionar `intercept` con `difficulty` **no** es un testigo válido en este archivo:
`intercept` vive en [5.137, 15.766] (cero casos ≥ 400) y `difficulty` no es monótona en él
(2275 de 4541 pares adyacentes violan el orden; r = 0.83 global, ruido local). La fórmula
`d = 400·(1 − ln(400/intercept))` da error absoluto mediano de **2317** puntos (p90 3854).
