---
name: reportify
description: Convierte un trabajo terminado en un informe HTML corto y visual (REPORT.html) con la conclusión, las cifras, los gráficos, lo que se comprobó y lo que falló, en lugar de un resumen largo en markdown. Úsala cuando el usuario pida un informe, un reporte o un resumen visual del trabajo hecho ("hazme el informe", "genera el reporte", "reportify"). Turns finished work into a short, visual HTML report; use it when the user asks for a report or a visual summary of the work done.
when_to_use: Si nadie lo pidió y acaba un trabajo largo (muchas iteraciones, muchos archivos cambiados, experimentos con métricas, una evaluación o una investigación larga), ofrécela en una línea y espera la respuesta. After long work nobody asked to summarize (experiments, evaluations, large changes, long research), offer it in one line and wait for the answer.
argument-hint: "[en qué centrar el informe]"
license: Apache-2.0
allowed-tools: Bash(python3 "${CLAUDE_SKILL_DIR}/scripts/reportify.py" *)
---

# reportify

Entregas el resultado de un trabajo como un informe HTML corto: la conclusión arriba, la evidencia a la vista y el detalle a un clic. Tú escribes los datos en un JSON; un script lo valida y arma la página, así todos los informes se ven igual.

Indicaciones del usuario para este informe (puede venir vacío): $ARGUMENTS

## Cuándo

- Si el usuario escribió `/reportify` o pidió un informe o un resumen del trabajo, hazlo sin preguntar. Lo que venga detrás de `/reportify` es en qué centrarlo.
- Si nadie lo pidió y acabas un trabajo largo, ofrécelo en una línea («¿Te lo dejo en un informe con reportify?») y espera. No lo generes sin que te lo pidan.
- Todavía no existen `start`, `log`, `history`, `theme` ni `config`. Si el usuario escribe uno, dile que aún no está y ofrécele el informe normal.

## 1. Reúne la evidencia

Antes de escribir, junta lo que va a sostener el informe:

- Cada cifra sale de un archivo o de un comando de esta sesión. Si no la tienes delante, vuelve a leer el archivo o a correr el comando; no la escribas de memoria. Apunta de dónde sale: va en `source` o en `evidence`.
- Lo que no se pudo medir se dice como tal. No se rellena con una estimación.
- Busca también lo incómodo: qué falló, qué se probó y se descartó, y qué hace dudar del resultado (muestra pequeña, una sola semilla, una sola máquina, pruebas que no se corrieron). Eso va siempre en el informe; sin ello no es de fiar.
- Deja fuera secretos y datos personales: el informe se comparte.

## 2. Decide el tamaño

El informe crece con el trabajo hecho, no con lo que se puede contar.

| Trabajo | Tamaño |
|---|---|
| Un cambio pequeño, una sola medida | S: unos 3 bloques (la evidencia, `caveats` y `next`) |
| Lo normal: varias pruebas, una comparación | M: de 5 a 7 bloques (el orden por defecto, con una o dos secciones de evidencia) |
| Largo: muchas rondas, muchas opciones | L: de 8 a 10 bloques, con más secciones de evidencia y el detalle plegado |

Un bloque es un apartado de la raíz del informe. La cabecera (`tldr` y el primer `kpi-delta`) no cuenta, y una `section` cuenta como uno, lleve lo que lleve dentro.

La cabecera no crece nunca: una frase de conclusión y 3 o 4 cifras. Lo que crece es el detalle, y va plegado con `detail: true`.

## 3. Elige las piezas

Lee `${CLAUDE_SKILL_DIR}/blocks.md` antes de escribir el JSON: tiene la tabla para elegir pieza y el JSON de cada una. Si quieres ver un informe entero, el modelo es `${CLAUDE_SKILL_DIR}/examples/eval-herramientas.json` (en inglés, `tool-evaluation.json`).

Orden por defecto. Quita lo que no aplique; no añadas piezas para llenar.

1. `tldr`: la conclusión, con su cifra.
2. `kpi-delta`: las 3 o 4 cifras clave, con su antes, su meta o su margen.
3. `steps`: cómo fue el trabajo, en orden, con lo que dejó cada paso.
4. La evidencia, en una o varias `section`: gráficos, `matrix`, `table`, `code`. Cada una con un titular que dice lo que se ve.
5. `checks`: qué se comprobó y cómo salió.
6. `decisions`: qué se eligió y qué se descartó, con su porqué.
7. `caveats`: lo que puede estar mal o falta por medir.
8. `next`: qué viene después.

Según el trabajo:

- Experimento de datos: cifras con `before` y `after`, un `line` o `dots` con el barrido, la tabla de corridas plegada, y en `caveats` las semillas y la partición.
- Cambio de software: qué cambió en un `code` con el diff esencial, `checks` con los tests y sus comandos, y las cifras medidas antes y después si las hay.
- Evaluación o comparación: una `matrix` con qué opción sirve en cada caso, `dots` contra la meta con su margen, y `decisions` con lo descartado.
- Investigación: los hallazgos como titulares de sección, `table` con las fuentes, y `caveats` con lo que no se pudo confirmar.

## 4. Escribe

- La conclusión va primero y lleva el resultado: «El F1 sube de 0,81 a 0,86», no «Resultados del experimento».
- Cada `title` dice lo que se encontró, no el tema: «3 de 7 herramientas aseguran la meta», no «Comparación de herramientas».
- Frases cortas y palabras simples. Si un término técnico hace falta, explícalo la primera vez.
- Poco texto y mucha evidencia. Si un párrafo cuenta cifras, conviértelo en una pieza. No pegues dentro un `.md` largo.
- Una cifra dudosa se marca: `range` con su margen, en la cifra o en la fila. Si un bloque entero sale de pocos casos, lleva `sample` en el bloque; su aviso se añade por sí mismo a las advertencias, así que no lo repitas en `caveats`.
- Los números que escribas dentro de un texto no se formatean: escríbelos como se escriben en el idioma del informe («0,86» en español, «0.86» en inglés).
- El informe va en el idioma en que te habla el usuario: `"lang": "es"` o `"en"`.

## 5. Genera

Desde la raíz del proyecto (la del repositorio git, si lo hay):

1. Escribe el informe en `.reportify/draft.json`. Si ya hay un borrador de un informe anterior, sobrescríbelo.
2. Genera:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/reportify.py" render .reportify/draft.json
```

3. Si el JSON tiene problemas, no se genera nada y sale una lista: dónde está cada uno (`blocks[1].rows[0]`) y cómo arreglarlo. Aplica el arreglo y vuelve a generar. No quites contenido para que pase: si una pieza no admite lo que querías, usa otra y apúntalo en `gaps`.
4. Antes de avisar, relee el borrador y busca tres cosas: advertencias que repiten el aviso de un `sample`, titulares que nombran el tema en vez del resultado, y números dentro de un texto sin el formato del idioma. Si corriges algo, genera con `--replace`, que reemplaza la última versión en vez de crear otra:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/reportify.py" render .reportify/draft.json --replace
```

El comando deja `REPORT.html` en la raíz y guarda cada versión en `.reportify/reports/`. En un repositorio git, la primera vez añade `/REPORT.html`, `/HISTORY.html` y `/.reportify/` a `.gitignore` y lo dice. `HISTORY.html` es un nombre reservado para más adelante; hoy no se crea. En `.reportify/config.json` quedan el idioma, el tema y `track`; todavía no hay comando para cambiarlos.

- Cada informe que el usuario ve es una versión nueva. Si te pide un cambio después de verlo, edita el borrador y genera sin `--replace`: así queda registrado qué se corrigió.
- `check` en lugar de `render` valida sin publicar.
- Si el proyecto no usa git y no estás en su raíz, añade `--project <raíz>`.

## 6. La pieza libre y lo que faltó

Primero las piezas del catálogo: se ven parejas y traen sus datos. Si de verdad ninguna muestra lo que hace falta, usa `custom` (un gráfico de ECharts o un dibujo en HTML y SVG; está al final de `blocks.md`) y escribe con sinceridad `wanted` y `reason`.

Si usaste una pieza que no encajaba del todo, o dejaste algo sin mostrar, apúntalo en `gaps`. Con esas notas se decide qué piezas se añaden después, así que valen más honestas que bonitas. Si todo encajó, no pongas `gaps`: es lo normal.

## 7. Al terminar

Dile al usuario, en pocas líneas:

- la ruta de `REPORT.html`;
- la conclusión, en dos o tres líneas;
- si usaste `custom` o apuntaste `gaps`, una línea que lo diga;
- si el comando avisó de que tocó `.gitignore`, ese aviso.

No repitas el informe en el chat.
