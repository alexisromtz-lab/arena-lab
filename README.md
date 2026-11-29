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
| `marco.py auditar` | si el `oid` de cada fila de un censo lo alcanza quien clona: `todas` ⊋ `publicadas` ⊋ `servidor` | `git cat-file -e` dice que el objeto existe aquí, no que viaje en un clon |
| `marco.py instrumento` | si el blob que produjo un censo o una regresión está en algún commit | un archivo sucio produce un número que nadie más puede reproducir |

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
./marco.py --self-test
./marco.py auditar --censo <censo.json> --repo <repo> --ls-remote auto    # --estricto: RC 8 si el instrumento no está en un commit
```

Instalado sin clonar, un comando (requiere `uv`):

```sh
uvx --from git+https://github.com/alexisromtz-lab/arena-lab marco-audit auditar \
    --censo <censo.json> --repo <repo> --ls-remote auto
```

Caché en `~/.cache/arena-lab` (TTL 6 h), bitácora en `predicciones.jsonl`, sólo stdlib.

## Registro sellado: la observación #1

El 28-nov-2026 a las 22:02 -0600 se abrió el primer pre-registro real. Es el único paso de esta cadena
cuyos números no los pone el instrumento: los pone el sujeto.

    abc486_d · dif 676 · 25 ± 10,0 min · O(N log N) · escalera 0/6 · cota95 39,3 % · NO certifica

`predicciones.jsonl` —1 fila, 321 B, sha256 `b56808bed9b6…`— está fuera de git **a propósito**
(`.gitignore:1`), así que el bundle protege el arma y no los tiros. Y la fila, escrita por `atcoder.py`
`1515b453387b`, **no declara el blob que la escribió**: publica `fuente_terreno` y omite el instrumento.
Un registro que no puede fechar su propio marco no se puede unir a un corte posterior — la misma falta
que el `base` por nombre en `censo()`, en otra capa.

Se sella **con sobre, no retro-editando la fila**. `~/.platino/custodia/predicciones-manifiesto.json`
declara blob del instrumento, digest del registro y terreno, y
`~/.platino/custodia/predicciones-20261128-b56808be.jsonl` es la copia con digest idéntico al original.
Es el **segundo** uso del patrón —el primero fue el sidecar de los cuatro censos, que cubría la
herramienta de otro—, así que se enuncia como convención: **cuando un registro append-only lo escribe
una herramienta que no estampa su blob, el sobre va al lado, y la fila sellada no se reescribe jamás.**
El esquema v2 (con `instrumento`) aplica desde la fila 2; la fila 1 no se toca.

### El sello va contra la línea, no contra el archivo

`_apuntar()` (`atcoder.py:161`) abre el log en modo `a`, y `cmd_veredicto` (`:256`) no reescribe la
predicción: **anexa** una fila `tipo: "veredicto"`. La línea 1 es inmutable por construcción, así que
`sha256(archivo)` caduca en el primer cierre y `sha256(línea 1)` no caduca nunca:

    head -1 predicciones.jsonl | shasum -a 256   # b56808bed9b6… y sigue igual tras N cierres

Hoy las dos digests coinciden sólo porque hay una fila. El sobre sellaba la que caduca; el manifiesto
declara ahora las dos, y la que vale es la de la línea. Al cerrar, la copia nueva lleva la digest del
**archivo** y la de pre-registro conserva la de la **línea**: las dos coexisten porque difieren.

### El sello tiene lector, y el escritor declara su marco

Una convención que depende de que un humano recuerde `head -1 | shasum` no es un sello: es una
costumbre. `atcoder.py` `2c0d1d1fa77a` (517 l.) cierra los dos huecos en el único sitio donde no se
puede olvidar — **el que escribe**:

- `_apuntar()` estampa `instrumento: {ruta, blob, lineas}` en **toda** fila nueva, con el blob del
  árbol de trabajo (`git hash-object`), no el de `HEAD`: si el binario corre sin commitear, lo medido
  es lo que de verdad se ejecutó. Sin `git` el campo vale `NO_MEDIDO`, y el lector lo rechaza.
- `atcoder.py sello` contrasta el sobre contra el log **en uso**: `sha256(línea 1)` igual a
  `registro.sha256_linea_1`, y cada fila posterior a `lineas_al_sellar` declarando su instrumento.
  Las anteriores quedan cubiertas por la digest —no pueden declarar nada sin romperla—, así que el
  prefijo sellado se hereda del manifiesto y no de una fecha escrita a mano.
- `cmd_veredicto` corre `_sello()` **antes** de anexar: sello roto ⇒ **RC 7 y cero bytes escritos**.

Códigos: `0` íntegro · `3` `NO_MEDIDO` (sin manifiesto, o el manifiesto sella otro archivo: nunca se
degrada a 0) · `7` sello roto. Falsificado 28-nov-2026 sobre copias desechables en `/tmp/sello/`:
fila sin `instrumento` → `7`; línea 1 retro-editada (`b56808be`→`d991f8a5`) → `7`; manifiesto de otro
log → `3`; `veredicto` sobre sello roto → `7` con 1 fila antes y 1 después.

Y la regresión canónica sigue en `2 0 3 0 4 5 0 6 2 0` (10/10) **con las dos escrituras marcadas**,
porque `ARENA_LOG` apunta a un desechable que el manifiesto no sella: `NO_MEDIDO`, se anexa, y el
`predicciones.jsonl` vivo no se toca. Desde el 28-nov-2026 esa lista es `regresion.sh`, no prosa (§
*La regresión canónica deja de ser prosa*).

### El marco tiene que estar en un commit, o no sobrevive al clon

`sello` prueba que la fila **declara** su marco. No probaba que el blob declarado exista para otro:
`git hash-object` mide el árbol de trabajo, así que un cierre hecho con `atcoder.py` sucio produce una
fila honesta e **irreproducible**, y `git cat-file -e` no lo detecta —un blob suelto vive en el ODB
hasta el `gc`—. `sello --estricto` exige que **algún commit** tenga ese blob en la ruta del
instrumento, y devuelve cuatro estados, no dos:

| estado | significado | `--estricto` |
|---|---|---|
| `EN_HEAD` | `HEAD:atcoder.py` = el blob de la fila | 0 |
| `EN_HISTORIA` | lo tiene un commit anterior, `HEAD` ya no | 0, y dice cuál (`14eee890:… = 1515b453`) |
| `NO_REPRODUCIBLE` | sólo está en el árbol de trabajo | **8**, cero escrituras |
| `NO_MEDIDO` | sin árbol git, o el archivo vive fuera | **3**, nunca 0 |

Precedencia declarada: `7` (registro no cuadra) > `8` (marco no reproducible) > `3` (no medible) > `0`.
Y `cmd_veredicto` avisa **antes** de anexar cuando el blob no está en `HEAD` —«comitea atcoder.py si el
recibo tiene que sobrevivirte»— porque la fila no se puede deshacer. Falsificado 28-nov-2026 sobre
`/tmp/estricto/`: instrumento sin comitear → `8` con 2 filas; el mismo log apuntando a `2c0d1d1fa77a`
→ `0 · marco reproducible`; a `1515b453387b` → `0` con la línea que nombra el commit; copia del script
en `/tmp` → `3`. El log vivo terminó en 1 fila / `b56808be`, como empezó.

### La regresión canónica deja de ser prosa

La secuencia `2 0 3 0 4 5 0 6 2 0` estaba publicada y **no tenía archivo**: diez rutas que sólo podía
reproducir quien las recordara. Es el mismo defecto del sello sin lector, en su tercera instancia —
convención sin lector—, así que se codificó en `regresion.sh`, hermética: copia la caché a un
desechable y le refresca el mtime (sin red, sin TTL), y apunta `ARENA_LOG` ahí. Compara la secuencia
contra la publicada, e imprime la salida de la ruta que no cuadra. Cierra comprobando lo único que de
verdad importa: que la línea 1 del registro **vivo** sea la misma antes y después.

Medido 28-nov-2026: `VERDE · 10/10 · registro vivo intacto` (RC 0), desechable con 2 filas. Falsificado
sobre una copia del repo con un código esperado cambiado: `DIFERENCIA` en la ruta 10, RC **1**, y ni
una línea `VERDE` — un comparador que siempre acierta no es lector.

### La regresión canónica falsifica la observación #1

Las 10 rutas de regresión usan `abc486_d` como terreno, y la séptima es
`veredicto abc486_d --resultado AC --minutos 38` → **RC 0 con escritura**. Corrida sobre el registro
vivo, cierra la observación #1 con un tiempo que nadie midió. Mientras exista una predicción abierta,
la regresión se corre **con el log desviado**; `ARENA_LOG` (`:30`) ya lo permite, así que no hay que
tocar el instrumento:

    ARENA_LOG=/tmp/arena-reg.jsonl python3 atcoder.py ...

Medido 28-nov-2026 @ `09f274c`: `2 0 3 0 4 5 0 6 2 0` (10/10) con las dos escrituras en el archivo
desechable, y `predicciones.jsonl` de vuelta en 1 fila / 321 B / `b56808be`.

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
- **La única serie propia** es `platino-engine/evidence/` (HEAD `c769b70`, sucio): **15 archivos
  `.jsonl` versionados**, **3 085 líneas**, **1 106 `id` únicos**. No es un roster re-medido: son
  **2 anclas** (`ancla_p8_pre` 994 unidades · `ancla_p8_post` 1 106), **10** archivos de una roster
  de 100 unidades (`punta_estrat100*`, `recorte_seed*`: 426 únicas, 940 líneas) y **3** fragmentos
  (43 líneas). El cociente agrupado líneas/unidad es **2,79**, pero sus partes dan **1,90** (anclas)
  y **2,21** (roster de 100): 2,79 **no describe a ninguna**, mismo defecto que sumar etapas de
  embudo. Los **3** archivos no versionados repiten ese roster.
- **¿Es régimen de evento raro?** `rc != 0` en **969/1106 = 87,613 %** sobre unidades
  (`969/1107 = 87,534 %` si se cuentan líneas: `p` difiere en la línea sin `id`). Tres órdenes fuera
  de lo que `cota` certifica.

Las tres lecturas literales del operador sobre ese objeto: `censo` → `87.35 % exacto · sin cota`;
`muestra` → `cota95 88.97 % · no certifica el 5 %`; `dependencia` → `no hay p intercambiable`. Las
tres dicen «no», y **ninguna por falta de datos**: por exceso de tasa.

**El álgebra que sí se transfiere: roster móvil, y lo que sólo el `join` ve.** Entre las anclas el
roster pasó de **994 a 1 106** `id` únicos con **0 desapariciones**, y los fallos de **870 a 969**.
La identidad `Δk = r₁·Δp + p₂·Δr` es **exacta siempre**: los cuatro agregados la determinan, así que
no separa dos causas — da `98,03` de crecimiento y `0,97` de deriva *por construcción*. Una
descomposición cuyos términos se calculan de los mismos dos agregados **no es un hallazgo**. Lo que sí
distingue es el `join` por `id`: sobre las **994 unidades comunes, 0 cambiaron `rc`** (ni roturas ni
reparaciones), y los **+99 fallos vienen íntegros de las 112 unidades nuevas** (`99/112 = 88,39 %`).
La `Δr = +0,088 pp` es **composición al 100 %**. Sin `join`, `k` no es estadístico; con `join` no hay
deriva que medir.

Conclusión: `cota` **no tiene segundo hogar en esta máquina hoy**. No se construye nada. Su límite de
alcance: `cota` es **sin estado**, ve un solo par `(k, p)` y **no puede** detectar un roster móvil;
y aun con dos anclas, comparar exige `join` por clave. Esa regla es del lector, no del instrumento.

**Corrección de esta misma sección (re-medido 28-nov-2026 sobre `c769b70`).** La versión anterior
publicaba **14** archivos (son **15**), unión de `id` **1 107** (son **1 106**), `967/1107 = 87,35 %`
(en disco: **969/1106 = 87,613 %**), `87,44 % → 87,53 %` (sobre unidades: **87,525 % → 87,613 %**), y
presentaba **×2,79** como inflación de un roster. `967` no lo produce este objeto en ninguna
convención de `p`, y el 2,79 agrupado no describe a sus partes (**1,90** · **2,21**). El defecto
común: **una `p` cuya unidad no se declara** —líneas o unidades— y un cociente que mezcla dos
poblaciones.

### El `join` es un operador con cuatro condiciones de admisión (medido 28-nov-2026)

El `join` por `id` es lo único que separó composición de deriva en `platino-engine`, pero «comparar
con `join`» no es todavía un criterio: se puede correr un `join` sobre dos objetos que **no son el
mismo roster**, y entonces la partición es aritméticamente correcta y la conclusión falsa. Tres
condiciones sobre el **objeto** — las tres fallaron en las dos aplicaciones que se propusieron — más
una cuarta sobre el **marco**, medida ejecutando el operador por primera vez sobre dos cortes propios:

| condición sobre el objeto | qué la rompe | caso medido |
|---|---|---|
| clave estable **en la fila** de los dos cortes | la clave vive en el nombre del archivo o en el sobre del informe, no en la unidad | `censo_refs.py`: la fila publicada es `rama · oid · edad_dias · worktree · pr · commits_propios · parches_propios · contenida_en · clase · accion · protegida`. **No hay `ruta` ni `base_oid`**: el `join` disponible es por **`rama`** —única, 170/170— y su variable de estado es `clase` |
| los dos cortes **persisten** | el corte vive en `/tmp` | `/tmp/censo_top50_v0.10.4.json` **no existe**. En `platino-engine` el `join` fue posible porque `ancla_p8_pre` y `ancla_p8_post` están **versionadas** |
| el roster **no es de plaza fija** | un Top-N, un leaderboard, un ranking | en un Top-50 re-rankeado, `A₂ \ A₁` es **rotación de ranking**, no baja del objeto: es roster móvil con el signo invertido |

**Consecuencia para `censo_refs.py`.** El `join` entre dos censos es admisible y su clave es `rama`,
pero el desenlace sano **destruye la fila**: `ACCION[FUSIONADA] = "podar"`, así que una rama fusionada
se borra y el segundo censo ya no la ve — `bajas` no distingue «fusionada y borrada» de «borrada sin
fusionar». El primer censo se persiste **antes** de podar. Es la misma condición que el `/tmp` por la
misma razón: un corte que se destruye no es un corte.

**Consecuencia para una población de plaza fija.** No se re-rankea el segundo corte: se **congelan
las plazas del primero** y se re-mide a esos mismos miembros. Re-rankear mide la regla de ranking, no
el objeto.

#### La cuarta: el marco se congela y se declara (medido sobre 170 ramas de `platino-labs`)

`clase` no es estado de la rama: es una **sentencia**, `clase = J(estado, marco)` con
`marco = (base, plazo, eje_pr, reloj)`. De los cuatro insumos, **tres son parámetros del instrumento**
y el cuarto es el reloj; sólo las refs de git son el objeto. Los tres primeros se mueven en la tabla que
sigue; el cuarto se mide aparte, sobre la foto congelada, al final de la subsección. Cuatro censos del mismo repositorio en una
ventana de cuatro minutos (`platino-labs`, base `origin/main` = `8e0a702a`, **170 ramas locales**,
`plazo` 3,0 d), moviendo **un solo** insumo cada vez:

| acto | insumo movido | transiciones de `clase` | otros campos con deriva |
|---|---|---|---|
| control nulo | ninguno | **0/170** | `edad_dias` 4/170 (reloj) · `oid` 1/170 (otra pestaña) |
| `--sin-prs` | eje PR | **10/170**, las diez `CON_PR → …` | `pr` 10 · `accion` 10 |
| `--base <HEAD>` | base | **14/170**, no monótonas (`FUSIONADA → EN_VUELO` **y** la vuelta) | `commits_propios` 43/170 · `parches_propios` 44/170 · `contenida_en` 1/170 |

El control nulo es lo que convierte la tabla en medición: con marco idéntico, `clase`, `accion`,
`commits_propios` y `contenida_en` cambian **0/170**, así que las 10 y las 14 son **100 % marco**, no
ruido. Y el control ocupa **exactamente 64 231 B**, el mismo tamaño que el censo #1 con otro sha256:
*mismo tamaño no es mismo censo*.

Dos corolarios, ambos con lector en el propio instrumento:

1. **La base se fija por OID, no por nombre de ref.** `origin/main` es un puntero móvil; `--base`
   acepta un OID (probado con `b8c71ef76f57`), y es la única forma de que el segundo corte tenga el
   marco del primero.
2. **La clave es `rama`; `oid` es puntero móvil.** Otra pestaña hizo `commit` + `amend` + `rebase`
   sobre una rama en 120 s (`20:58:27` → `21:00:23`) y el censo lo vio como `oid` nuevo. Un `join` con
   clave `oid` leería ese `rebase` como **una baja más un alta**: dos eventos fantasma por un `amend`.
   `marcar_redundantes` sí clasifica por `frozenset[oid]`, así que un linaje rebaseado queda como
   deuda real y no como alias — coherente con la clave `rama`, no con la clave `oid`.

`edad_dias` deriva sola 4/170 en 40 s: un `join` que compare esa columna mide el **reloj**. Es la
misma regla que ya está en el corpus, un reloj de pared no es un reloj de duración.

**Procedencia de los cuatro cortes.** Persistidos fuera del árbol en `~/.platino/custodia/`, con
`censo_refs.py self-test` RC 0 y `censo` sin escrituras: `…-conprs.json` 64 231 B `21ab4e808b0a8729`
· `…-sinprs.json` 64 357 B `672eb0c2be147710` · `…-baseHEAD.json` 64 299 B `bbc750b62d5b3288` ·
`…-control.json` 64 231 B `d82be7d73b60c1bf`. El censo #1 existe: la condición 2 deja de ser una
recomendación y pasa a tener **operando izquierdo**.

**El marco lo declara un sidecar, no el instrumento.** `censo()` publica `"base": "origin/main"` —un
**nombre**, que mañana designa otro objeto— así que un corte persistido no prueba su propio marco.
`censo_refs-platino-labs-20261128.manifest.json` (3 277 B) lo declara a mano: `base_oid` completo por
corte, `eje_pr`, `plazo`, `sha256` del corte y el blob del instrumento que lo produjo. Ese blob es
`ab76edf62bba`, **no** el de `origin/main` (`3839db37f94e`): la ventana es el árbol en `b8c71ef7`, dos
commits sobre `origin/main` y 86 por detrás — **el árbol abierto no es el sujeto**. `origin/main` valía
`8e0a702a` al empezar y al terminar los cuatro censos, así que el marco de los tres primeros es
idéntico **de hecho**, no por convención. El sidecar se re-deriva de los cuatro JSON más
`git rev-parse`: no hay estado oculto.

**Locus abierto, con dueño.** La rama `p10-recibo-reproducible` ya añade `base_oid` al **plan de
cosecha** (R26, «la base es un blob y no un nombre»), pero su `censo()` sigue devolviendo
`"base": base` sin `base_oid`. Es el mismo invariante alcanzado por dos caminos independientes: el
recibo reproducible lo exige **hacia dentro**, la admisión del `join` lo exige **hacia fuera**. En
tanto el lector no exista dentro de `censo()`, el sidecar es el único lector — y por eso vive fuera del
árbol, donde ningún `podar` lo alcanza.

#### La cuarta coordenada, medida: el reloj tiene meseta, y su parámetro propaga a `podables`

La tabla de arriba mueve tres insumos. El cuarto —el reloj, y su parámetro `plazo`— quedaba sólo
*observado*: `edad_dias` derivó 4/170 en el control nulo y **ninguna** clase cambió, pero eso era
compatible a la vez con «el reloj no importa» y con «no llegó a cruzar». Se cierra **sin censo nuevo**,
replicando el clasificador sobre la foto congelada del censo #1.

`plazo` entra en **un solo punto** de `censo()` (`elif edad < plazo`), y `_representante.clave` no lee
`clase` —verificado por lectura sobre `censo_refs.py` `ab76edf62bba`, l.213–227—, así que la mutación en
el sitio de `marcar_redundantes` no contamina el canónico y el replay es **función pura**. `contenida_en`
aísla las 7 `REDUNDANTE` (7/7 lo llevan, 0/140 no), así que su clase previa a la redundancia se recupera
exacta. **Testigo: `plazo` = 3,0 devuelve 170/170 clases idénticas** a las persistidas, y `podables` = 8
reproducido contra los 8 del sobre.

| `plazo` (d) | 0,0 | 1,0 | 2,0 | **3,0** | 3,5 | 5,0 | 7,0 | 14,0 | 30,0 |
|---|---|---|---|---|---|---|---|---|---|
| `EN_VUELO` | 0 | 25 | 30 | **30** | 32 | 38 | 43 | 49 | 118 |
| `ENTERRADA` | 140 | 115 | 110 | **110** | 108 | 102 | 99 | 93 | 29 |
| `REDUNDANTE` | 7 | 7 | 7 | **7** | 7 | 7 | 5 | 5 | 0 |
| `podables` | 8 | 8 | 8 | **8** | 8 | 8 | 7 | 7 | 2 |
| transiciones vs 3,0 | 30 | 5 | 0 | — | 2 | 8 | 13 | 19 | 88 |

#### El agregado tiene dos sumandos, y la partición la dicta el propio clasificador

`podables` no es un número del repo: es `A + #{r : edad(r) ≥ plazo}`, y la frontera entre los dos sumandos
la pone `censo()` en su única bifurcación temporal. Leído sobre `censo_refs.py` `ab76edf62bba`:

- `FUSIONADA` (`if nombre in fus`) y `SUPERADA` (`if not propios` / `parches == 0`) se deciden **antes** de
  `elif edad < plazo`: no ven el reloj. Contraejemplo vivo, del corte `baseHEAD`:
  `respaldo/voz-sincronizada-20261128` es `FUSIONADA` con `edad_dias` = 1,2 < `plazo` = 3,0 y **no** es
  `EN_VUELO`.
- `REDUNDANTE` **sí** depende: `marcar_redundantes` sólo convierte `ENTERADA`, y `ENTERADA` exige
  `edad ≥ plazo`. Su estructura —qué rama contiene a cuál— no depende del reloj; sólo su admisión.

Con `A` = `FUSIONADA ∪ SUPERADA` no protegidas y `R` = las `REDUNDANTE` no protegidas:

    podables(τ) = A + #{ r ∈ R : edad(r) ≥ τ }

**Se probó fuera de muestra, no se ajustó.** `A` y las seis edades de `R` —`5,5 · 17,0 · 21,4 · 22,9 ·
23,1 · 23,1`— salen del corte a `plazo` = 3,0 y no se volvieron a tocar. La fórmula acertó **20 de 20**
valores de `τ` que la tabla no había usado —entre ellos **los dos lados de los cinco umbrales de cruce**
(`5,4/5,5/5,6` · `16,9/17,0/17,1` · `21,3/21,4/21,5` · `22,8/22,9/23,0` · `23,0/23,1/23,2`)— más los 3
que sí estaban (`3,0` · `7,0` · `30,0`): **23 de 23**. Y cuadra en los **cuatro** cortes persistidos, que
son **dos marcos**: `conprs`/`sinprs`/`control` con `A` = 2, `baseHEAD` con `A` = 1. `R` es idéntica en
los cuatro: **el término constante es del `base`, no del repo** — cambiar de base no toca el término de
reloj, y `8 − 1 = 7` es exactamente la bajada de `podables` de `conprs` a `baseHEAD`.

Tres precisiones sin las que la fórmula miente:

1. **Es exacta para `τ ≥ 3,0`** por construcción: al subir `plazo` el conjunto `ENTERADA` sólo encoge. Por
   debajo del marco de referencia puede fallar, porque una rama `EN_VUELO` estructuralmente redundante
   nunca recibió `contenida_en` y el replay no la vería. Aquí no falló —`8 · 8 · 8` en `0,0 · 1,0 · 2,0`—,
   pero eso es un hecho de este corte, no un teorema.
2. **Los cruces caen exactamente sobre las seis edades**, así que por la cuantización ya declarada
   (`round` a ±0,05 d sobre una comparación sin redondear) un `τ` que coincida con una de ellas es
   indeterminado en ±1 rama. Se probaron **a propósito**: el acuerdo se sostiene a ambos lados del cruce
   (5,5 → 8 / 5,6 → 7).
3. **Lo que P10 debe publicar no es `podables@plazo`** —que suena a un número por cada `plazo`— sino `A`,
   las edades de `R` y el `plazo` con que midió. Esto **refina** lo que esta misma sección pedía antes:
   un escalar etiquetado sigue mezclando dos sumandos con leyes distintas, y el join no puede separarlos
   después. Con `A` y las seis edades, una poda ensayada a un `plazo` hipotético se responde en O(1), sin
   censo nuevo: el ensayo deja de costar 46 s.

Tres consecuencias, las tres con lector:

1. **El 0/170 del control nulo queda explicado, no coincide.** No hay ni un cruce vivo en `[2,0 ; 3,0]`
   (0 transiciones entre esos dos `plazo`) y el siguiente hacia arriba está en **3,3 d**: el `plazo`
   declarado cae dentro de una **meseta de indiferencia de 1,3 d**. Hacia arriba el margen es
   **0,3 d = 7,2 h**, y un censo tarda 36,84–46,66 s = 0,000426–0,000540 d, así que el margen es
   **556×–704× la duración del sujeto**. El reloj no puede mover una clase dentro de una corrida, y
   ahora se sabe *por qué*.
2. **Una coordenada que parece local no lo es.** `plazo` entra en una sola rama del clasificador y aun
   así propaga a un agregado derivado: `podables` pasa de **8 → 7 → 2** al subir `plazo` de 3,0 a 7,0 y
   a 30,0 d. Subir `plazo` **saca ramas del conjunto podable**, y no todas a la vez: a 7,0 d sale **una**
   —la `REDUNDANTE` de 5,5 d, `8 → 7`—, y las otras cinco se van escalonadas en 17,0 · 21,4 · 22,9 ·
   23,1 d, así que el **75 %** (6 de 8) sólo está fuera pasado **23,1 d**. El sobre publica `podables`
   junto a `plazo_dias` sin decir que uno es función del otro. La forma exacta de esa dependencia está
   medida en la subsección siguiente, y **sí** es recuperable en O(1) desde el corte.
3. **Cuantización declarada.** `edad_dias` se publica como `round(edad, 1)` —±0,05 d = ±72 min— mientras
   `censo()` compara `plazo` contra la edad **sin redondear**. En las celdas cuya rejilla coincide
   exactamente con un cruce —`0,0` · `0,5` · `3,5` · `4,0` · `30,0`— el replay es indeterminado en
   **±1 rama**. La fila del testigo (`3,0`) **no** coincide con ningún cruce, y por eso el testigo vale.

La regla transferible, hacia afuera: **un veredicto que es función pura de (fila, marco) se puede
replicar en otro marco si y sólo si el replay testifica en el marco original; y el testigo hay que
pedirlo también sobre los agregados derivados, no sólo sobre la clase.** P10 lo puede usar para ensayar
una poda a un `plazo` hipotético antes de ejecutarla; P1, para replicar el ranking del Top-50 en el
corte siguiente sin volver a barrer PyPI. Una rejilla que cae sobre un dato no mide ese dato.

### Conjetura retirada como ley: `muestra` exige generador exógeno (prueba de régimen, no conteo)

Las series que fallaron comparten forma: las unidades las pongo yo, así que el generador **reacciona**
a lo que mido y no hay extracciones intercambiables — `dependencia`, no `muestra`. La única serie que
certifica en toda la máquina, la escalera ABC (`35/1010 = 3,47 %`), es también la única cuyas unidades
**no escribo yo**: los problemas los pone otro. Condición **necesaria, no suficiente** — `abc486`
también es exógeno y falla por tamaño (`0/6`, cota95 39,3 %). Si la conjetura se sostiene, `muestra`
tiene un solo hogar legítimo en una máquina de un solo autor: **el futuro pre-registrado** y los
generadores de fuera (AtCoder, PyPI, repos de terceros).

**La exogeneidad no se puede acumular como evidencia.** Las otras tres familias de la tabla de arriba
(`arc` 8,75 % · `agc` 15,27 % · `adt_easy` 27,89 %) comparten el mismo generador externo y **fallan**.
Lo que hace certificar a `abc` es **tasa baja ∧ p grande**, no que otro escriba las unidades. Así que
`arc`, `agc` y `adt_easy` **no son casos a favor**: son la misma condición necesaria con aritmética
peor. Por eso la conjetura **se retira como ley** y queda como prueba de régimen: `muestra` exige que
el modelo de probabilidad esté fijado **antes** de observar, y eso es un juicio sobre el generador, no
un conteo de casos. Falsador: una serie **endógena** —escrita por mí— que certifique una cota de
`muestra`. Si aparece, la conjetura muere.

## Testigo descartado (medido 28-nov-2026, `problem-models@79b46e74ae8c`)

Relacionar `intercept` con `difficulty` **no** es un testigo válido en este archivo:
`intercept` vive en [5.137, 15.766] (cero casos ≥ 400) y `difficulty` no es monótona en él
(2275 de 4541 pares adyacentes violan el orden; r = 0.83 global, ruido local). La fórmula
`d = 400·(1 − ln(400/intercept))` da error absoluto mediano de **2317** puntos (p90 3854).

## Marco alcanzable: tres predicados, no uno (medido 29-nov-2026)

`censo_refs.py` publica 170 filas con `rama` y `oid`. Que el `oid` exista en **mi** ODB no dice nada
sobre si un tercero puede obtenerlo: un objeto suelto sobrevive hasta el `gc` y nunca llega a un
clon. `marco.py` mide la única pregunta que sí es de terceros —**¿algún commit mapea `ruta → blob`
en un ref publicado?**— y encuentra que la respuesta depende de qué se llame «publicado»:

| corte | `todas` | `publicadas` | `servidor` |
|---|---|---|---|
| baseHEAD | 168 | 99 | **94** |
| control | 168 | 99 | **94** |
| conprs | 167 | 98 | **93** |
| sinprs | 167 | 98 | **93** |

- **`todas`** — refs del clon: `refs/heads`, `refs/remotes`, `refs/pr`, tags. 168 de 170.
- **`publicadas`** — `refs/remotes` + `refs/tags` del clon. **Sobrestima** por 5 filas, y la causa es
  medible: esas 5 no tienen punta en el servidor pero sí un ref de seguimiento de PR
  (`refs/pr/12` + `refs/remotes/pr-triage/12` · `refs/remotes/pr/319` + `refs/remotes/prhead/319` ·
  `refs/remotes/pr/437` · `refs/remotes/pr/448` · `refs/remotes/pr/450`), familia que un `git clone`
  normal no recibe. Además retiene ramas borradas en el servidor y aún no podadas.
- **`servidor`** — punteros de `git ls-remote --heads --tags origin` (461, sha `fdb7fce4f4e34d9e`):
  lo que un `git clone` normal recibe. **Este es el predicado que decide.**

Descomposición exacta de las 76 filas no alcanzables por el servidor (baseHEAD, `69 + 5 + 2 = 76`):
**69** se alcanzan solo por un ref local · **5** solo por un ref de seguimiento de PR · **2** no las
alcanza ningún ref — mueren en el próximo `gc`.
En `conprs`/`sinprs` son 3, y la tercera está identificada: `worker/macbookair/asiento-sin-pieza-20261129`
entra al corte con `pr` y sale sin él — es la misma historia vista desde dos clasificadores, no un
objeto nuevo.

**La igualdad de refs no es alcanzabilidad.** Una versión anterior comparaba `ref == oid` y daba
`rama_local_sin_publicar 93 · ref_remota_distinta 72 · punta_local_movida 4 · rama_muerta 1`: se
descartó porque un `oid` registrado puede ser **ancestro** de la punta remota y seguir siendo
alcanzable. Las causas se derivan por diferencia de conjuntos (`oid ∈ todas \ servidor`), no por
igualdad.

**Falsificado, no supuesto.** `--self-test` corre 7 sondas sobre un repo desechable (`GIT_CONFIG_GLOBAL=/dev/null`,
`HOME` temporal) y pasa a RC 4 si (a) el clasificador se fuerza a `EN_REF`, o (b) `servidor` se
sustituye por `rev-list --all`. Ambas falsificaciones medidas: RC 4 nombrando la sonda.

```sh
./marco.py --self-test                                             # VERDE · 7 sondas
./marco.py auditar --censo <censo.json> --repo <repo> --ls-remote auto \
                    --salida ~/.platino/custodia/marco-censo-<fecha>-<corte>.json
./marco.py instrumento --repo <repo> --ruta tools/censo_refs.py --blob <oid>
```

Estados de fila: `EN_REF` · `SOLO_EN_ODB` · `AUSENTE` · `NO_MEDIDO`. Estados de instrumento (mismo
vocabulario que `atcoder.py`): `EN_HEAD` · `EN_HISTORIA` · `NO_REPRODUCIBLE` · `NO_MEDIDO`.
RC: `0` · `1` defecto · `2` NO_MEDIDO (nunca degrada a 0) · `3` argumentos · `4` self-test.

**Divergencia declarada, no resuelta.** El censo se produjo con `tools/censo_refs.py` blob
`ab76edf6`; `origin/main:tools/censo_refs.py` es `3839db37`. Ambos son **alcanzables** —`ab76edf6`
aparece en 84 commits, `3839db37` en 3—, así que el defecto no es que el instrumento desaparezca:
es que el censo no lo declara dentro de sus filas y hay **dos instrumentos vivos** con el mismo
nombre de ruta. El `base` tampoco es homogéneo: `conprs`/`sinprs`/`control` declaran
`origin/main 8e0a702a` (ya movido a `bf430165`), mientras `baseHEAD` declara `b8c71ef7`, un commit
publicado bajo `integracion/cosecha-22-20261128` — **no** es `origin/main`. Por eso `baseHEAD` no es
un corte comparable con los otros tres, aunque tenga la misma forma.

**La cifra publicada es estable; la frescura no.** Entre dos corridas separadas por 12 minutos
(2026-11-28 23:23:51 → 23:35:41 -0600), otra pestaña empujó (`publicadas` 6 728 → 6 729 commits,
`servidor` 6 565 → 6 566) y **los tres conteos no se movieron: 168 · 99 · 94**. Esa es la prueba de
que la tabla mide una propiedad del censo y no el reloj: por eso se publica el conteo con su
instante, y no el instante solo.

**Un corte es una foto de un sujeto móvil.** `conprs` registró `worker/macbookair/asiento-sin-pieza-20261129`
en `a7741b331b`; hoy **ningún ref lo alcanza**. `baseHEAD` registró la misma rama en `54bbeb6c9e`, y
hoy está vivo en `refs/heads/…` y en `refs/remotes/origin/…`. La rama se reescribió entre los dos
cortes, y la coordenada que sobrevivió no es la del corte más reciente: es la del corte cuya base
era otra. Ningún corte puede probar su propia vigencia; sólo el lector que corre después.

## El sobre del instrumento, y el servicio en un comando (medido 29-nov-2026)

El sidecar de un censo declaraba sus **entradas** (`punteros` 461 · `fdb7fce4f4e34d9e`, `medido_en`) y
no declaraba **quién** lo midió. Un resultado sin esa coordenada se lee en todas partes y no se
reproduce en ninguna: es el mismo defecto del sello contra el archivo que crece, un grado más arriba.

`emitir_sobre()` emite en cada resultado `{ruta, blob, lineas, medido_en, estado, detalle}`, con el
estado **medido** contra los commits —`EN_HEAD` · `EN_HISTORIA` · `NO_REPRODUCIBLE` · `NO_MEDIDO`—,
nunca declarado. Un estado que se escribe en vez de medirse es una copia.

**Dos preguntas, dos números.** `--estricto` añade `RC 8` (mismo código que `atcoder.py`) con
precedencia `1 > 8 > 2 > 0`. Medido en la primera corrida real: el censo tiene 76 filas no
alcanzables, el agregado sale `RC 1`, y **eso tapaba** que el instrumento venía sucio
(`marco.py 66d4b206 · NO_REPRODUCIBLE`). Un escalar no responde dos preguntas: el resultado publica
`instrumento.rc` por separado y el aviso sale por `stderr` aunque el agregado sea 1.

**Un falso verde que ya estaba, y la sonda que lo deja de permitir.** La sonda 7 del self-test
anterior calculaba el blob sucio con `git rev-parse x.txt`, que devuelve la cadena `"x.txt"` y no un
oid — y la aserción `NO_REPRODUCIBLE` pasaba igual, por la razón equivocada. Ahora el blob se pide
con `git hash-object` y una aserción exige que sea un oid (`HEX`). Es la misma clase que «un número
sin locus»: texto que se lee como medida.

| sonda | qué fija |
|---|---|
| `--self-test` | **11 sondas**: 4 estados de fila · `publicadas`/`servidor` ≠ `todas` · un puntero ausente no degrada a 0 · 3 estados de instrumento · sobre de 6 campos · precedencia `1 > 8 > 2 > 0` · `--estricto` de punta a punta |
| falsificación A | sobre forzado a `EN_HEAD` → **RC 4** nombrando las tres sondas del sobre |
| falsificación B | `_rc_estricto` neutralizado → **RC 4** nombrando la precedencia |

Instalado con `uvx`, `marco.py` vive en un venv sin árbol git: ahí el sobre dice `NO_MEDIDO` y el RC
`2`. Es el estado honesto —un instrumento instalado no tiene blob que citar— y por eso la receta que
un tercero corre audita **su** repo y cita el blob de **su** herramienta, no el mío.

Licencia: sin `LICENSE`, el código queda «todos los derechos reservados»; la decisión es del dueño y
no se toma aquí.
