# arena-lab

Banco de práctica competitiva **fuera** del corpus (`platino-labs`). No es un séptimo
universo: entra por su propio namespace (`~/arena-lab`) y no exporta actas, huellas ni tuplas.

## Piezas

| pieza | qué mide | por qué |
|---|---|---|
| `atcoder.py listar` | dificultad publicada por problema (kenkoooo · `problem-models`) | terreno **declarado antes** de la corrida |
| `atcoder.py predecir` | predicción de tiempo con `cota`, anclada al blob del terreno | una predicción sin terreno no tiene `cota_error` |
| `atcoder.py veredicto` | veredicto tipado (`AC`/`WA`/`TLE`/`MLE`/`RE`/`CE`) | el juez re-verifica; el ranking no |
| `atcoder.py testigo` | integridad del caché: `slope<0` (4724 · ausente 515 · `>=0` **0**), `discrimination>0` 4953/4953, `difficulty` ausente ⟺ sin ajuste IRT (286/286) | un testigo construido con fórmulas inventadas marcaría el 100 % como corrupto |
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

## Testigo descartado (medido 28-nov-2026, `problem-models@79b46e74ae8c`)

Relacionar `intercept` con `difficulty` **no** es un testigo válido en este archivo:
`intercept` vive en [5.137, 15.766] (cero casos ≥ 400) y `difficulty` no es monótona en él
(2275 de 4541 pares adyacentes violan el orden; r = 0.83 global, ruido local). La fórmula
`d = 400·(1 − ln(400/intercept))` da error absoluto mediano de **2317** puntos (p90 3854).
