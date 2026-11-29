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
| `atcoder.py escalera` | inversiones de dificultad por `problem_index`, con `cota95` y si certifica el 5 % | «0 inversiones» sin `p` es un falso verde: hacen falta 59 pares |
| `atcoder.py cota` | si una cifra `k/p` se puede citar: exacta si es censo, `cota95` **prospectiva** si es muestra | sobre un universo enumerado la cota sustituye una certeza por una probabilidad que nadie sorteó |
| `atcoder.py estado` | cota cumplida y AC sobre predicciones cerradas | el puntaje es del instrumento, no de la plataforma |

El CLI **se niega** a registrar un veredicto sin predicción previa (`RC 5`) y a abrir dos
predicciones sobre el mismo problema (`RC 4`). Ese es el único mecanismo: si el orden no
está en el disco, no ocurrió.

## Uso

```sh
python3 atcoder.py listar --n 1
python3 atcoder.py predecir abc486_d --minutos <T> --cota <C> --complejidad "O(N log N)"   # T y C son del sujeto, no del asesor
python3 atcoder.py veredicto abc486_d --resultado AC --minutos <reales>
python3 atcoder.py testigo
python3 atcoder.py escalera abc
python3 atcoder.py cota 35 1010 --universo muestra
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

| población | inversiones / pares | tasa | cota95 | veredicto |
|---|---|---|---|---|
| global (1622 concursos) | 295 / 3308 | **8,92 %** | 9,8 % | no certifica: ya supera el 5 % |
| `abc` | 35 / 1010 | **3,47 %** | **4,6 %** | certifica ≤ 5 % |
| `arc` | 57 / 805 | 7,08 % | 8,8 % | no |
| `agc` | 41 / 342 | 11,99 % | 15,3 % | no |
| `adt_easy_*` | 92 / 383 | 24,02 % | 27,9 % | no |

El 8,92 % global **no** es un defecto de la escala: los `adt_*` (AtCoder Daily Training) son
conjuntos curados de problemas arbitrarios, no escaleras diseñadas — `adt_all_20261117_1`
tiene escalera `[787, 586, 2096, 2026]`. Dentro de una escalera diseñada la monotonía es del
**96,5 %** (una inversión cada 29 pares), y esa es la única frase de la tabla que sobrevive a
su propia cota. Por eso `predecir` graba `escalera` **con `cota95` y `certifica`** en cada
predicción: la salvedad viaja con el registro en vez de quedarse en la cabeza de quien la midió.

**Retractado el 28-nov-2026:** «`abc486` es monótono, 0/6» se leía como escalera perfecta y no
lo es — es una frase sin cota. Su escalera es `[-786, -425, 149, 676, 1208, 2149, 2573]`, pero
con 6 pares y 0 inversiones la cota95 es **39,3 %**: el dato es compatible con que uno de cada
tres pares invierta. `abc486` sigue siendo **consistente** con monótono; lo que no es, es
**evidencia**.

## La cota de la escalera: 59 pares (derivado, no elegido)

Con `k` inversiones en `p` pares, la cota superior exacta (Clopper-Pearson al 95 %) resuelve
`P(X ≤ k | p, t) = 0,05`. Con `k = 0` colapsa a `1 − 0,05^(1/p)`:

| pares `p` | 2 | 3 | 6 | 19 | 44 | **59** | 1010 |
|---|---|---|---|---|---|---|---|
| cota95 con 0 inversiones | 77,6 % | 63,2 % | 39,3 % | 14,6 % | 6,6 % | **4,95 %** | 0,30 % |

De ahí `PARES_MIN = 59`, calculado en el módulo a partir de `ALFA_INVERSION = 0.05`: si la regla
del 5 % cambia, el umbral cambia solo. **Una escalera de menos de 59 pares no puede certificar
el 5 %**, haga lo que haga; publicar «0 inversiones» sin ese número es un falso verde.

`_cota95` está re-verificada el 28-nov-2026 contra Clopper-Pearson exacto con `Fraction` (sin
flotantes en la cola binomial): desvío máximo **6,1e-16**, cruce en `p=58 → 5,034 %` y
`p=59 → 4,951 %`, monótona en `p` y en `k`. La bisectación con `lgamma` no es una aproximación
de la ley: es la ley.

### Aplicarlo hacia afuera: las tres condiciones

Una serie del corpus admite el detector de inversiones sólo si cumple las tres. La cuarta fila
no es una condición: es la trampa de notación que anula a las tres. Las poblaciones que se
propusieron el 28-nov-2026 fallaron la medición, no el criterio:

| condición | qué la rompe | caso medido |
|---|---|---|
| **`p` ≥ 59 pares adyacentes** | 3 etapas de embudo = 2 pares | dev.to `43→11→2` y outbound `12→5→0`: cota95 **77,6 %**; no deciden nada |
| **`p` cuenta pares, no elementos** | `p = Σ(nᵢ−1)` por cadena: un nodo por cadena da `p = 0` | `ahc`: **66 concursos → 1 par** (cota95 95,0 %); `abc`: 484 concursos → 1010 pares |
| **una sola unidad** | `USD/cuenta-mes` ≠ `USD/job` ≠ `USD/repo` | `OFERTAS.md`: 4 precios numéricos (§2 500 · §4 150/350/600 · §7 400) en **3 unidades**; sólo los 3 tiers de §4 se ordenan entre sí ⇒ **2 pares** |
| **orden declarado por el dueño** | el orden lo inventa el instrumento | los 4 con precio `NO_COTIZADO` no tienen eje: `NO_MEDIDO`, no «0 inversiones» |

Corolario: el corpus no está fallando por falta de voluntad, sino por **forma** — sus series son
cadenas de 3 etapas o conjuntos en unidades distintas, no sucesiones de ≥ 59 pares homogéneos.
La condición no se cumple escribiendo un script: se cumple midiendo una serie que la cumpla.

**El caso que más se parece y tampoco cumple: los `--self-test`.** Medido el 28-nov-2026 sobre los
48 repositorios de la máquina (`.git` como directorio; los 7 worktrees quedan fuera porque son el
mismo sujeto): **14** tienen el flag en **código versionado**, y de esos **uno solo publica un conteo**
—`exact-lattice-quantiles`, **136 checks**—. `platino-labs` lo documenta para un solo script
(`sim/gate_workflows_ci.py`), no para el repo; `la-auditora` publica *qué* comprueba (`3 SCC, 2 cyclic
SCC`), no cuántas.
Ninguno es población: las comprobaciones las **enumera el autor**, no se sortean del espacio de
defectos, así que caen en `dependencia` y no en `muestra`. Un self-test de 136 checks no es 45 veces
más evidencia que uno de 3 sobre los defectos que a nadie se le ocurrieron — los dos observaron **cero**
fallos de esa clase. `p` grande no repara unidades que no son intercambiables, y aquí ni siquiera hay
`p` grande que enseñar.

**Lo que este párrafo corrige de sí mismo.** Su versión anterior decía «8 publican su `n/n`, 4 superan
los 59 (200 · 276 · 480 · 65)». Esos cuatro números **no se reproducen desde ningún README**: eran
salida de corrida registrada como propiedad del objeto, que es `ESTADO TRANSITORIO NO ES ESTADO DEL
OBJETO`. Tres extractores dieron 8 · 12 · 3; un número que depende del extractor no es medición. Se
retiran. Y el censo saltó de 14 a 15 mientras este archivo lo contaba, porque `arena-lab` pasó a
**mencionar** `--self-test` sin tenerlo: el registro se volvió miembro de la población que mide. Lo
que contamina es la palabra, no el número; el criterio que separa es *flag en código versionado*, y
con él `arena-lab` sale `NO` y el censo vuelve a **14**.

**Test degenerado, documentado para no repetirlo.** Ordenar los 4542 modelos con `intercept` y
`difficulty` por `intercept` y partir los pares en intra/inter-concurso deja **3 pares
intra-concurso de 4541** (0,07 %): compare 3 contra 4538 y no decide nada. Es `ALL NO ES UN
UNIVERSO` aplicado a una estadística.

## Censo y muestra: donde la cota no se aplica

`cota95(k, p)` acota un parámetro de **superpoblación** bajo extracciones intercambiables. De ahí
tres situaciones que no se pueden tratar igual, y por eso `atcoder.py cota` **exige** declarar cuál es:

| universo | qué vale | ejemplo |
|---|---|---|
| **censo** (enumerado y cerrado) | el cociente exacto; la cota **no se publica** | `0/338` artefactos con huella idéntica es **cero**, no «0,88 %»; `0/17266` aristas de un mismo AST es un cero de un árbol, no una muestra de árboles |
| **muestra** (se infiere a un universo mayor) | `cota95` prospectiva | `35/1010` pares ABC → **4,57 %** hacia adelante |
| **dependencia** (unidades que comparten generador) | ninguna de las dos: no hay `p` intercambiable | las aristas de un mismo emisor no sortean su propio fallo |

Publicar una cota sobre un censo no es conservador: es **cambiar una certeza por una probabilidad
que nadie sorteó**, y encima con un número mayor que la verdad.

### Barrido de incidencia — 28-nov-2026, `INVESTIGACION/` digesto `973715fc0ab8`

Antes de construir un verificador de tasas hay que medir si el defecto existe. Población:
los 23 archivos de `INVESTIGACION/` (7 133 líneas; SHA-256 `973715fc0ab8` sobre los nombres
concatenados con su contenido). `README.md` queda **fuera** a propósito: este registro contiene sus
propios ejemplos y contaminaría la población que mide. De **132** fracciones `k/p` con `k ≤ p`,
**102 tienen `p < 59`** y **sólo 2 publican un porcentaje derivado** —`6/14 = 42,9 %`
(`HIPOTESIS_CORPUS_EFICIENTE.md:638`) y `1/50 = 2 %` (`_CICLO.md:210`)—, y ambas son **censos** de
conjuntos enumerados. Defectos en régimen de muestra: **0 de 102**. La disciplina que este operador
formaliza ya se practicaba, así que el verificador **no se construye**: una tasa con `p < 59`
publicada como muestra se ve a ojo, y `cota` ya emite el veredicto cuando aparezca.

### Predicción P5 — prospectiva, pre-registrada el 28-nov-2026

La escalera ABC está certificada en pasado (**35/1010 = 3,47 %**). Como serie que sigue generándose,
la cota se puede someter a prueba hacia adelante: con los próximos 59 pares (`p = 1069`), el
certificado del 5 % **sobrevive hasta 6 inversiones nuevas** (`41/1069 → 4,948 %`) y **se revoca con 7**
(`42/1069 → 5,052 %`). Bajo la tasa actual, `P(≥7 en 59) = 0,4 %`: un revocamiento sería noticia, no ruido.

### H-34 — el segundo hogar que no existe (medido 28-nov-2026)

Se propuso buscar, en los repositorios sin `--self-test`, una serie longitudinal que diera a
`cota --universo muestra` su segundo hogar. La sonda se hizo en lectura pura sobre los **48** repos,
y el criterio de tamaño se descartó **antes** de correrla: «≥ 59 filas» es el error `p = elementos`
que ya se falsificó arriba. Se midió topología, no longitud.

- **4 repos** tienen `*.jsonl`/`*.tsv` versionado de ≥ 59 filas, y **3 son `litellm` vendorizado**:
  `litellm-doc` y `litellm-ttl` traen los mismos seis archivos (`texts.jsonl` 4053,
  `block_insults.jsonl` 299, `block_investment.jsonl` 207, `bedrock_batch_completions.jsonl` 128).
  Datos de terceros: no pueden ser sujeto de nada.
- **La única serie propia** es `platino-engine/evidence/`: **14 archivos `.jsonl` versionados**, con
  **3 085 líneas** y la **unión de `id` = 1 107** (intersección = 1). Son re-mediciones de un roster
  fijo. El denominador real es **1 107**, no 3 085: contar líneas lo infla **×2,79**. Los 4 archivos
  no versionados del mismo directorio repiten ese roster y no añaden una sola unidad.
- **¿Es régimen de evento raro?** `rc != 0` en **967/1107 = 87,35 %**. Tres órdenes fuera de lo que
  `cota` certifica.

Las tres lecturas literales del operador sobre ese objeto: `censo` → `87.35 % exacto · sin cota`;
`muestra` → `cota95 88.97 % · no certifica el 5 %`; `dependencia` → `no hay p intercambiable`. Las
tres dicen «no», y **ninguna por falta de datos**: por exceso de tasa.

**El álgebra que sí se transfiere: roster móvil.** Entre las dos anclas el roster pasó de 995 a 1107
unidades con **0 desapariciones** (creció conteniendo al anterior) y los fallos de 870 a 969:
**+99 conteos** para **+0,097 pp** de tasa (87,44 % → 87,53 %). Un censo de roster creciente no se
resta: `k` sube por crecimiento, no por daño, y `k/p` con `p` distinto mide dos objetos distintos. Ahí
`k` no es estadístico; sólo `k/p` sobre roster fijo lo es.

Conclusión: `cota` **no tiene segundo hogar en esta máquina hoy**. No se construye nada. Y conviene
decir su límite de alcance: `cota` es **sin estado** y ve un solo par `(k, p)`, así que **no puede
detectar** un roster móvil. Esa regla es del lector, no del instrumento.

### Conjetura abierta: `muestra` exige generador exógeno (1 caso, todavía no es patrón)

Las series que fallaron comparten forma: las unidades las pongo yo, así que el generador **reacciona**
a lo que mido y no hay extracciones intercambiables — `dependencia`, no `muestra`. La única serie que
certifica en toda la máquina, la escalera ABC (`35/1010 = 3,47 %`), es también la única cuyas unidades
**no escribo yo**: los problemas los pone otro. Condición **necesaria, no suficiente** — `abc486`
también es exógeno y falla por tamaño (`0/6`, cota95 39,3 %). Si la conjetura se sostiene, `muestra`
tiene un solo hogar legítimo en una máquina de un solo autor: **el futuro pre-registrado** y los
generadores de fuera (AtCoder, PyPI, repos de terceros).

No es ley: hay **un** caso a favor y A0.12 exige dos. Falsador: una serie endógena —escrita por mí—
que certifique una cota de `muestra`. Si aparece, la conjetura muere.

## Testigo descartado (medido 28-nov-2026, `problem-models@79b46e74ae8c`)

Relacionar `intercept` con `difficulty` **no** es un testigo válido en este archivo:
`intercept` vive en [5.137, 15.766] (cero casos ≥ 400) y `difficulty` no es monótona en él
(2275 de 4541 pares adyacentes violan el orden; r = 0.83 global, ruido local). La fórmula
`d = 400·(1 − ln(400/intercept))` da error absoluto mediano de **2317** puntos (p90 3854).
