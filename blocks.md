# Piezas de reportify

Ficha de consulta: qué pieza usar y cómo se escribe. Cada ejemplo es JSON válido tal cual.
Un informe completo de modelo: `examples/eval-herramientas.json` (en inglés, `examples/tool-evaluation.json`).

## Qué pieza usar

| Quiero mostrar… | Pieza |
|---|---|
| La conclusión, en una frase | `tldr` |
| 3 o 4 cifras clave, con su antes, su meta o su margen | `kpi-delta` |
| Qué se hizo, en orden, y cómo acabó cada paso | `steps` |
| Varias opciones medidas contra una meta, con margen de error | `chart` `dots` |
| Una cantidad por opción (tiempo, coste, tamaño) | `chart` `hbar` |
| Antes y después de un cambio, por grupo | `chart` `before-after` |
| Una cifra por cada cruce de fila y columna | `chart` `heatmap` |
| Cómo cambia algo a lo largo de una serie ordenada | `chart` `line` |
| Pocas categorías comparadas, con una o varias series | `chart` `bar` |
| La relación entre dos medidas | `chart` `scatter` |
| Qué opción sirve en cada caso (sí, dudoso, no) | `matrix` |
| El detalle fila a fila, para buscar u ordenar | `table` |
| El mismo cuadro para varios grupos o medidas | `views` |
| Qué se comprobó y cómo salió | `checks` |
| Un cambio de código, un fragmento o una salida de consola | `code` |
| El contexto: datos, método, entorno | `cards` |
| Una aclaración suelta | `note` |
| Qué se eligió, qué se descartó y por qué | `decisions` |
| Lo que puede estar mal o falta por medir | `caveats` |
| Qué viene después | `next` |
| Agrupar varias piezas bajo un mismo titular | `section` |
| Algo que ninguna de las anteriores muestra bien | `custom`, y se apunta en `gaps` |

## El informe

```json
{
  "project": "lectura-de-facturas",
  "lang": "es",
  "blocks": [
    {"type": "tldr", "headline": "Trazo lee bien el 99,2 % de las facturas"},
    {"type": "next", "items": ["Repetir la prueba con 200 facturas nuevas."]}
  ]
}
```

- `blocks` es lo único obligatorio y lleva un `tldr`, solo uno.
- `lang`: `es` o `en`. Cambia los rótulos y el formato de los números (99,2 % o 99.2%).
- `project`: nombre corto del proyecto. `slug`: nombre corto para la carpeta de la versión; si falta, sale del titular.
- `date`: no la pongas; se rellena con la fecha de hoy.
- `gaps`: ver el final de esta ficha.
- El `tldr` y el primer `kpi-delta` de la raíz forman la cabecera. Cada uno de los demás bloques de la raíz es un apartado numerado; con 4 o más aparece un índice arriba.
- Los textos son texto plano: no se interpreta markdown ni HTML.
- Los números van como números (`99.2`, no `"99,2 %"`): la unidad va en `unit` y el formato lo pone el informe.
- Los números escritos dentro de un texto (`evidence`, `why`, `note`, `caption`, las advertencias) no se formatean: escríbelos a mano como se escriben en el idioma del informe («0,86» en español, «0.86» en inglés).

## Campos que se repiten

| Campo | Qué hace | Dónde |
|---|---|---|
| `label` | Rótulo corto del apartado; es lo que sale en el índice | todos menos `tldr` |
| `title` | Titular: di el resultado, no el tema | todos menos `tldr` |
| `lead` | Una línea bajo el titular: cómo leer lo que sigue | todos menos `tldr` |
| `detail` | `true` lo deja plegado tras «Ver el detalle» | todos menos `tldr` |
| `tags` | Etiquetas cortas bajo el titular: «412 facturas», «una máquina» | `chart`, `table`, `custom` |
| `caption` | Nota al pie | `chart`, `table`, `matrix`, `custom` |
| `source` | De dónde sale el dato: un archivo o un comando | `chart`, `table`, `matrix`, `custom` |
| `sample` | Tamaño de la muestra del bloque; ver abajo | `kpi-delta`, `chart`, `table`, `matrix`, `cards` |

Los estados son siempre los mismos cuatro: `pass` (✓), `doubt` (≈), `fail` (✕) y `na` (no aplica o aún no se hizo).

### sample

Dice de cuántos casos salen las cifras de un bloque. Va en el bloque, junto a `type`; no va dentro de una cifra ni de una fila (el margen de una cifra suelta es `range`).

```json
{
  "type": "chart",
  "chart": "hbar",
  "title": "Las escaneadas tardan el triple",
  "unit": "s",
  "sample": {"n": 23, "what": "facturas escaneadas"},
  "rows": [{"label": "PDF digital", "value": 0.3}, {"label": "Escaneada", "value": 0.9}]
}
```

- Con `n` menor que 30 sale sobre el bloque el aviso «Solo 23 facturas escaneadas: orientativo.».
- `what` se mete tal cual en esa frase: va en minúscula, sin punto y concordando con `n`.
- El mismo aviso se añade por sí mismo a las advertencias del informe. No lo repitas en `caveats`.

## tldr

La conclusión del trabajo. Va siempre, una sola vez.

```json
{
  "type": "tldr",
  "headline": "Trazo con respaldo de Lumen lee bien el 99,2 % de las facturas; las escaneadas siguen sin asegurar",
  "lines": [
    "Se probaron 12 herramientas con 719 facturas de cuatro tipos.",
    "De las escaneadas solo hay 23: su resultado es orientativo."
  ]
}
```

- `headline`: una frase con el resultado y su cifra. Si hay un «pero» importante, va aquí.
- `lines`: hasta 3 frases cortas: qué se hizo, qué se encontró, qué queda en duda.

## kpi-delta

Las cifras que resumen el trabajo. El primero de la raíz va en la cabecera y ahí no lleva `label`, `title`, `lead` ni `detail`.

```json
{
  "type": "kpi-delta",
  "items": [
    {"label": "Facturas leídas bien", "value": 99.2, "unit": "%", "target": 95, "range": [98.2, 99.6], "note": "713 de 719"},
    {"label": "Escaneadas leídas bien", "before": 91.3, "after": 95.7, "unit": "%", "better": "higher", "target": 95, "range": [79.0, 99.2], "note": "22 de 23"},
    {"label": "Tiempo por factura", "before": 2.4, "after": 0.5, "unit": "s", "better": "lower"},
    {"label": "Herramientas probadas", "value": 12}
  ]
}
```

- Cada cifra lleva `value`, o bien `before` y `after` juntos.
- `before` y `after` se combinan con `target` y `range`: los dos se aplican al `after`.
- `better`: `higher` o `lower`. Con `before` y `after` decide si el cambio sale como mejora o como empeora; sin `better` solo sale la flecha.
- `target`: la meta. Añade el veredicto (cumple o no cumple). Si lo bueno es quedar por debajo, pon `better: "lower"`.
- `range`: el margen de error `[mínimo, máximo]`. Si la cifra pasa la meta pero el margen no, el veredicto sale dudoso. Ponlo siempre que la muestra sea pequeña.
- `note`: una línea corta bajo la cifra: «22 de 23», «media de 5 semillas».
- `decimals`: cuántos decimales se muestran; si falta, salen de los datos. Si lo pones, la meta se escribe con los mismos.
- `sample` va en el bloque, junto a `items`, y vale para todas sus cifras.
- Entre 3 y 4 cifras. La diferencia entre dos porcentajes se escribe en puntos sin que hagas nada.
- No lo uses para listar muchas métricas: eso es una `table`.

## steps

Cómo fue el trabajo: una tarjeta por paso, en orden.

```json
{
  "type": "steps",
  "label": "Proceso",
  "title": "De 12 herramientas a una selección, en cuatro rondas",
  "items": [
    {"kicker": "Ronda 1", "title": "Cribar", "fact": "60 facturas · 12 herramientas", "result": "8 leen los cuatro tipos sin caerse.", "status": "pass"},
    {"kicker": "Ronda 2", "title": "Entrenar un lector propio", "fact": "3 días · 400 facturas", "result": "Leía bien, pero tardaba 9 s por factura.", "status": {"status": "fail", "text": "descartado"}},
    {"kicker": "Ronda 3", "title": "Medir con margen", "fact": "719 facturas · 8 herramientas", "result": "Las escaneadas quedan en duda.", "status": "doubt", "current": true},
    {"kicker": "Ronda 4", "title": "Examen final", "fact": "200 facturas que nadie ha visto", "status": "na"}
  ]
}
```

- Solo `title` es obligatorio. `fact` es el dato del paso; `result`, lo que dejó.
- `status`: `pass` hecho, `doubt` en parte, `fail` falló, `na` pendiente. `current: true` marca el paso en el que está el trabajo.
- Si la palabra no cuenta lo que pasó, pon la tuya: `{"status": "fail", "text": "descartado"}`. El símbolo y el color siguen al estado.
- Incluye los pasos que fallaron o se abandonaron: son parte de lo que pasó.
- Un paso pendiente (`na`) vale si es parte del mismo plan, como el examen final del ejemplo. Lo que viene después del trabajo va en `next`.
- Con más de 6 pasos, agrupa.

## chart

Siete tipos. `line`, `bar` y `scatter` usan `x`, `y` y `series`. `dots`, `hbar`, `before-after` y `heatmap` usan `rows`. Todos llevan debajo «Ver los datos» con la tabla de sus cifras. Un campo de otro tipo de gráfico da error.

| Tipo | Obligatorio | Opcional |
|---|---|---|
| `dots` | `rows` con `label` y `value` | `unit`, `target`, `better`; en cada fila `range`, `role`, `note` |
| `hbar` | `rows` con `label` y `value` | `unit`, `ref`, `max`; en cada fila `role`, `note` |
| `before-after` | `rows` con `label`, `before` y `after` | `unit`, `target`, `better`; en cada fila `group` |
| `heatmap` | `columns` y `rows` con `label` y `values` | `unit`, `better`, `bins`; en cada fila `n` |
| `line`, `bar` | `x.values` y `series` | `x.label`, `y.label` |
| `scatter` | `series` con puntos `[x, y]` | `x.label`, `y.label` |

Todos admiten `decimals` (de 0 a 6) y los campos que se repiten: `title`, `lead`, `tags`, `caption`, `source`, `sample`, `detail`. Sin `decimals`, los decimales salen de los datos.

### dots

Varias opciones contra una meta, cada una con su margen de error. Es el gráfico para comparar candidatos.

```json
{
  "type": "chart",
  "chart": "dots",
  "title": "PDF digital: 2 de 4 herramientas aseguran la meta",
  "unit": "%",
  "target": 95,
  "rows": [
    {"label": "Trazo", "value": 99.3, "range": [98.0, 99.8], "role": "main", "note": "0,3 s"},
    {"label": "Lumen", "value": 98.8, "range": [97.2, 99.5], "role": "backup", "note": "1,4 s"},
    {"label": "Cálamo", "value": 96.4, "range": [94.1, 97.8], "note": "0,5 s"},
    {"label": "Folio", "value": 88.6, "range": [85.2, 91.3], "note": "0,9 s"}
  ],
  "source": "resultados/f1.csv"
}
```

- Las filas salen en el orden en que las escribes: ordénalas de mejor a peor.
- `target` dibuja la línea de meta y da un veredicto a cada fila (✓, ≈ si el margen cruza la meta, ✕). `better: "lower"` si lo bueno es quedar por debajo.
- `role`: `main` para la opción elegida y `backup` para su respaldo; el resto sale en gris.
- `note`: un dato corto a la derecha: «n = 251», «0,3 s». Solo cabe uno por fila.

### hbar

Una cantidad por opción, en barras desde 0.

```json
{
  "type": "chart",
  "chart": "hbar",
  "title": "Segundos por factura",
  "unit": "s",
  "ref": {"value": 2, "label": "límite 2 s"},
  "rows": [
    {"label": "Trazo", "value": 0.3, "role": "main"},
    {"label": "Lumen", "value": 1.4, "role": "backup"},
    {"label": "Vitela", "value": 2.6}
  ]
}
```

- `ref`: una línea de referencia con su rótulo. `max`: tope del eje, para comparar dos gráficos con la misma escala.
- `role` y `note`, como en `dots`. No admite valores negativos.

### before-after

El antes y el después de un mismo cambio en varios grupos.

```json
{
  "type": "chart",
  "chart": "before-after",
  "title": "Sin respaldo → con respaldo",
  "unit": "%",
  "target": 95,
  "better": "higher",
  "rows": [
    {"group": "PDF digital", "label": "todas (412)", "before": 99.3, "after": 99.5},
    {"group": "PDF digital", "label": "comprobación (206)", "before": 99.0, "after": 99.5},
    {"group": "Escaneada", "label": "todas (23)", "before": 91.3, "after": 95.7}
  ]
}
```

- `group` pone un subtítulo sobre las filas seguidas que lo comparten.
- `better` hace que cada cambio salga como mejora o como empeora.
- `target` dibuja una sola línea de meta para todas las filas y no da veredicto por fila.
- Todas las filas comparten eje: no mezcles escalas distintas (porcentajes con segundos). Para eso, dos gráficos.
- Para un solo par de cifras basta un `kpi-delta`.

### heatmap

Una cifra por cada cruce de fila y columna; el color dice dónde está el problema.

```json
{
  "type": "chart",
  "chart": "heatmap",
  "title": "El campo que más se pierde son las líneas de detalle",
  "unit": "%",
  "better": "higher",
  "bins": [80, 90, 95, 98],
  "columns": ["Trazo", "Lumen", "Pliego"],
  "rows": [
    {"label": "Fecha", "values": [99.4, 99.2, 97.9], "n": 719},
    {"label": "Líneas de detalle", "values": [88.5, 91.2, 79.4], "n": 604},
    {"label": "IBAN", "values": [100, 94.4, null], "n": 18}
  ]
}
```

- `values` lleva un valor por columna; `null` si no hay dato.
- `better`: con `higher`, lo bajo sale más oscuro (lo oscuro es siempre lo peor).
- `bins`: los cortes de color, de menor a mayor; si faltan, se calculan.
- `n`: la muestra de la fila; con menos de 30 la fila se atenúa.
- Si las celdas son sí o no, usa `matrix`.

### line

Cómo cambia una medida a lo largo de una serie ordenada: épocas, fechas, valores de un parámetro.

```json
{
  "type": "chart",
  "chart": "line",
  "title": "Desde 0,1 el modelo se sobreajusta",
  "x": {"label": "learning rate", "values": ["0,01", "0,05", "0,1", "0,3"]},
  "y": {"label": "F1 macro"},
  "series": [
    {"name": "validación", "values": [0.8, 0.86, 0.85, 0.81]},
    {"name": "entrenamiento", "values": [0.82, 0.9, 0.93, 0.98]}
  ],
  "source": "runs/sweep_lr.csv"
}
```

- Cada serie lleva un valor por cada `x.values`; `null` si falta.

### bar

Pocas categorías comparadas, con una o varias series. Mismos campos que `line`.

```json
{
  "type": "chart",
  "chart": "bar",
  "title": "Con 0,05 el entrenamiento tarda 58 s",
  "x": {"label": "learning rate", "values": ["0,01", "0,05", "0,3"]},
  "y": {"label": "segundos"},
  "series": [{"name": "tiempo", "values": [190, 58, 41]}]
}
```

- Si es una sola cifra por opción y hay una elegida o un límite, queda mejor `hbar`.

### scatter

La relación entre dos medidas. Cada punto es `[x, y]`.

```json
{
  "type": "chart",
  "chart": "scatter",
  "title": "La latencia ya no crece con el tamaño del pedido",
  "x": {"label": "líneas del pedido"},
  "y": {"label": "latencia (ms)"},
  "series": [
    {"name": "con caché", "values": [[1, 48], [8, 84], [30, 131]]},
    {"name": "antes", "values": [[1, 52], [8, 198], [30, 455]]}
  ]
}
```

- No lleva `x.values`. No escribe el nombre de cada punto ni dibuja líneas de meta.

## matrix

Qué opción sirve en cada caso, con ✓, ≈ y ✕.

```json
{
  "type": "matrix",
  "title": "Solo Lumen sirve para más de un tipo",
  "columns": [
    {"label": "F1", "note": "PDF digital"},
    {"label": "F2", "note": "Foto de móvil"}
  ],
  "rows": [
    {"label": "Trazo", "group": "Lector de PDF", "cells": ["pass", "na"], "highlight": true},
    {"label": "Pliego", "group": "Lector de PDF", "cells": ["pass", "na"], "tags": ["licencia"]},
    {"label": "Lumen", "group": "Lector con OCR", "cells": ["pass", "doubt"], "highlight": true}
  ]
}
```

- `cells` lleva un estado por columna.
- En cada columna, `label` es muy corto (va sobre una celda estrecha) y `note` lo explica en la leyenda.
- `group` agrupa filas seguidas; `tags` pone etiquetas junto al nombre; `highlight` resalta la fila elegida.
- No lleva cifras: si importa el número, usa `heatmap` o `table`.

## table

El detalle fila a fila.

```json
{
  "type": "table",
  "label": "Las herramientas",
  "title": "Solo Trazo y Lumen aseguran la meta",
  "sortable": true,
  "search": true,
  "columns": [
    {"key": "name", "label": "Herramienta"},
    {"key": "hit", "label": "Acierto", "unit": "%", "decimals": 1},
    {"key": "time", "label": "Tiempo", "unit": "s"},
    {"key": "verdict", "label": "Veredicto"}
  ],
  "rows": [
    {"name": "Trazo", "hit": 99.3, "time": 0.3, "verdict": {"status": "pass"}, "highlight": true},
    {"name": "Lumen", "hit": 98.8, "time": 1.4, "verdict": {"status": "pass"}},
    {"name": "Cálamo", "hit": 96.4, "time": 0.5, "verdict": {"status": "doubt", "text": "margen dudoso"}}
  ],
  "source": "resultados/resumen.csv"
}
```

- Cada fila usa como claves las `key` de las columnas. Una celda es un texto, un número, `null` o un estado: `{"status": "doubt", "text": "margen dudoso"}`.
- `sortable` ordena al pulsar un título; `search` añade un buscador. Úsalos con 8 filas o más.
- `highlight` resalta una fila. `unit` y `decimals` van en la columna.
- Una tabla larga va con `detail: true`. Si lo que importa es comparar las cifras de un vistazo, mejor un gráfico y la tabla plegada debajo.

## views

El mismo cuadro para varios grupos o medidas. Se ve uno a la vez y se cambia con píldoras.

```json
{
  "type": "views",
  "label": "Resultados por tipo",
  "title": "Trazo asegura la meta en PDF; en foto nadie la asegura",
  "by": "Tipo",
  "views": [
    {
      "label": "PDF digital",
      "block": {"type": "chart", "chart": "dots", "unit": "%", "target": 95, "rows": [{"label": "Trazo", "value": 99.3, "range": [98.0, 99.8]}, {"label": "Folio", "value": 88.6, "range": [85.2, 91.3]}]}
    },
    {
      "label": "Foto de móvil",
      "block": {"type": "chart", "chart": "dots", "unit": "%", "target": 95, "rows": [{"label": "Lumen", "value": 96.9, "range": [91.2, 98.9]}, {"label": "Vitela", "value": 90.6, "range": [83.1, 95.0]}]}
    }
  ]
}
```

- Dos vistas o más. Cada `block` es un `chart`, una `table`, una `matrix` o un `custom`.
- `by` es el rótulo de las píldoras. Solo hay un grupo de píldoras por bloque.
- `label`, `title`, `lead` y `detail` van en el bloque `views`; `detail` lo pliega entero. Cada vista puede llevar además su `title` y su `lead`.
- Va en la raíz o dentro de una `section`.
- Úsalo cuando las vistas tienen la misma forma. Si quien lee necesita verlas a la vez, ponlas una bajo otra.

## checks

Qué se comprobó y cómo salió. Arriba sale el recuento por estado.

```json
{
  "type": "checks",
  "title": "2 de 3 comprobaciones en orden; una falla",
  "items": [
    {"check": "Los resultados salen igual al recalcularlos", "evidence": "python3 evaluar.py --todo, dos corridas: las 719 filas coinciden"},
    {"check": "El tiempo se mantiene con la máquina cargada", "status": "doubt", "evidence": "medido una sola vez: 0,7 s"},
    {"check": "Lumen abre todas las fotos", "status": "fail", "evidence": "2 fotos giradas 90° salen vacías"}
  ]
}
```

- `status` es `pass` si falta. `evidence` dice cómo se comprobó: un comando, un archivo, una cifra.
- Pon también lo que falló y lo que no se pudo comprobar (`na`).

## code

Un fragmento de código, un diff o una salida de consola, con botón de copiar.

```json
{
  "type": "code",
  "label": "El cambio",
  "title": "Un lector principal y un respaldo",
  "kind": "diff",
  "file": "config/lectores.toml",
  "text": "--- a/config/lectores.toml\n+++ b/config/lectores.toml\n@@ -1,2 +1,3 @@\n [pdf]\n-lector = \"folio\"\n+lector = \"trazo\"\n+respaldo = \"lumen\""
}
```

- `kind`: `code` (por defecto), `diff` (colorea las líneas que empiezan por + y −) o `console`.
- `file`: la ruta del archivo o el comando que produjo la salida.
- Solo lo esencial: las líneas que cambian la conclusión. Un fragmento largo va con `detail: true`.

## cards

El contexto en fichas cortas: datos, método, entorno.

```json
{
  "type": "cards",
  "items": [
    {"title": "Datos", "text": "719 facturas reales de cuatro tipos.", "chips": ["sin datos de clientes"]},
    {"title": "Medida", "text": "Una factura cuenta si todos sus campos coinciden."}
  ]
}
```

- Entre 2 y 4 fichas, de una o dos frases. No es sitio para resultados.

## note

Una aclaración suelta.

```json
{"type": "note", "text": "El número de árboles sale del early stopping; no se fijó a mano."}
```

- `tone`: `info` (por defecto) o `good`. Una advertencia va en `caveats`.

## decisions

Qué se eligió, qué se descartó y qué queda pendiente, con su porqué.

```json
{
  "type": "decisions",
  "title": "Trazo para PDF y Lumen para imagen",
  "items": [
    {"decision": "Usar Trazo para PDF", "status": "chosen", "why": "Asegura la meta en los dos tipos de PDF y tarda 0,3 s."},
    {"decision": "Pliego", "status": "discarded", "why": "Falla en PDF con tablas y pide licencia."},
    {"decision": "Qué hacer con las escaneadas", "status": "pending", "why": "Con 23 facturas no se puede decidir."}
  ]
}
```

- `status`: `chosen` (por defecto), `discarded` o `pending`. Lo descartado va siempre, con su motivo.

## caveats

Lo que puede estar mal o falta por medir.

```json
{
  "type": "caveats",
  "title": "Las escaneadas y los tiempos piden más medición",
  "items": [
    "Solo hay 23 facturas escaneadas: su resultado es orientativo.",
    "El tiempo se midió en una sola máquina."
  ]
}
```

- Va en todos los informes. Cada advertencia dice qué es y por qué importa.

## next

Los siguientes pasos, en orden.

```json
{"type": "next", "items": ["Conseguir 100 facturas escaneadas más.", "Medir el tiempo con la máquina cargada."]}
```

## section

Agrupa varias piezas bajo un titular. Dentro, cada pieza con `title` sale como subapartado.

```json
{
  "type": "section",
  "label": "Velocidad",
  "title": "Las dos elegidas leen una factura en menos de 2 s",
  "blocks": [
    {"type": "chart", "chart": "hbar", "title": "Segundos por factura", "unit": "s", "rows": [{"label": "Trazo", "value": 0.3}, {"label": "Lumen", "value": 1.4}]},
    {"type": "note", "text": "Media sobre las 719 facturas, con la máquina libre."}
  ]
}
```

- Admite todas las piezas menos `tldr` y otra `section`.
- Úsala cuando dos o tres piezas responden a la misma pregunta. Una pieza sola no necesita sección.

## custom

La pieza libre, para cuando ninguna de las anteriores sirve. Es el último recurso: se ve menos pareja con el resto y no trae «Ver los datos».

`wanted` y `reason` van siempre, con al menos 4 palabras cada uno. No se muestran en el informe: quedan guardados y con ellos se decide qué piezas nuevas hacen falta. Lleva `option` o `html`, uno de los dos.

Con `option`, un gráfico de ECharts 6 escrito en JSON:

```json
{
  "type": "custom",
  "title": "Trazo lee 562 de las 719 facturas; Lumen, 134",
  "wanted": "Qué lector acaba leyendo cada tipo de factura, con anchos proporcionales",
  "reason": "Ningún bloque dibuja un flujo entre dos grupos con su reparto",
  "height": 260,
  "option": {
    "series": [
      {
        "type": "sankey",
        "data": [
          {"name": "PDF digital", "itemStyle": {"color": "var(--oth)"}},
          {"name": "PDF con tablas", "itemStyle": {"color": "var(--oth)"}},
          {"name": "Imagen", "itemStyle": {"color": "var(--oth)"}},
          {"name": "Trazo", "itemStyle": {"color": "var(--s1)"}},
          {"name": "Lumen", "itemStyle": {"color": "var(--s2)"}},
          {"name": "Sello OCR", "itemStyle": {"color": "var(--oth)"}}
        ],
        "links": [
          {"source": "PDF digital", "target": "Trazo", "value": 412},
          {"source": "PDF con tablas", "target": "Trazo", "value": 150},
          {"source": "PDF con tablas", "target": "Lumen", "value": 38},
          {"source": "Imagen", "target": "Lumen", "value": 96},
          {"source": "Imagen", "target": "Sello OCR", "value": 23}
        ]
      }
    ]
  }
}
```

- El gráfico hereda del tema la paleta, el texto, los ejes y la leyenda. Lo que escribas en `option` manda.
- Los colores van como colores del tema: `"var(--s1)"` a `"var(--s6)"` (series), `"var(--oth)"` (el resto, en gris), `"var(--ink)"`, `"var(--ink2)"`, `"var(--good)"`, `"var(--warn)"`, `"var(--bad)"`. Un color fijo (`#hex`, `rgb()`) da error porque no cambia en modo oscuro.
- JSON puro: sin funciones. En `formatter` usa las plantillas de ECharts (`"{b}: {c}"`).
- Sin direcciones de fuera, sin HTML en los textos (solo `<br>`) y sin `link`, `sublink` ni `extraCssText`.
- `height`: alto en píxeles, de 120 a 900.
- Los números no siguen el idioma del informe: escríbelos ya formateados en los textos o usa ejes de números enteros.

Con `html`, un dibujo o una tabla estáticos:

```json
{
  "type": "custom",
  "title": "Lo que se pierde está en la tabla de líneas",
  "wanted": "Dónde cae cada campo dentro de la factura, con su acierto encima",
  "reason": "Ningún bloque dibuja el esquema de un documento con zonas marcadas",
  "html": "<svg viewBox=\"0 0 300 120\" width=\"300\" height=\"120\" role=\"img\" aria-label=\"Esquema de una factura\" font-size=\"12\"><rect x=\"10\" y=\"10\" width=\"280\" height=\"100\" rx=\"6\" fill=\"var(--surface)\" stroke=\"var(--axis)\"/><rect x=\"24\" y=\"24\" width=\"252\" height=\"30\" rx=\"3\" fill=\"none\" stroke=\"var(--bad)\"/><text x=\"32\" y=\"43\" fill=\"var(--ink2)\">Líneas de detalle</text><text x=\"268\" y=\"43\" text-anchor=\"end\" fill=\"var(--ink)\">88,5 %</text></svg>"
}
```

- Etiquetas de texto y tablas: `div span p strong em b i small sub sup code pre br hr ul ol li table caption thead tbody tfoot tr th td figure figcaption img`.
- Dibujo, solo dentro de `<svg>`: `svg g path rect circle ellipse line polyline polygon text tspan title desc defs linearGradient radialGradient stop clipPath marker pattern`.
- Sin scripts, `<style>`, enlaces ni nada traído de fuera. `<img>` solo con la imagen incrustada (`data:image/png;base64,…`).
- El aspecto va en `style` o en los atributos de dibujo, con los colores del tema: `var(--ink)`, `var(--ink2)`, `var(--surface)`, `var(--axis)`, `var(--grid)`, `var(--good)`, `var(--warn)`, `var(--bad)`, `var(--s1)` a `var(--s6)`.
- Un `id` empieza por `fig-`. Toda etiqueta abierta se cierra.
- El HTML se vuelve a escribir al generar el informe: lo que no está en estas listas da error.

Antes de usar `custom`, mira si una pieza del catálogo cuenta lo mismo aunque sea de otra forma. Si la usas, no hace falta repetirlo en `gaps`.

## gaps

Va en la raíz del informe, junto a `blocks`. Apunta lo que una pieza no dejó mostrar bien. No se dibuja.

```json
{
  "gaps": [
    {
      "wanted": "El tiempo y el coste de cada herramienta junto a su punto de acierto",
      "reason": "El gráfico dots solo admite una nota por fila; el coste se quedó fuera",
      "used": "chart"
    }
  ]
}
```

- `wanted`: qué querías mostrar. `reason`: qué le faltó a la pieza o al catálogo. Al menos 4 palabras cada uno.
- `used`: el tipo de bloque con el que lo resolviste (`chart`, `table`, `views`…). Si lo dejaste sin mostrar, no pongas `used`.
- Si todo encajó, no pongas `gaps`.
