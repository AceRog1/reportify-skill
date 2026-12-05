# reportify

Skill para Claude Code que, al terminar un trabajo largo, entrega un HTML corto, visual e interactivo con lo que se hizo.

Claude escribe un `report.json`; `scripts/reportify.py` lo valida y lo convierte en `REPORT.html`.

## Instalación

Enlaza esta carpeta como skill personal:

```bash
ln -s "$PWD" ~/.claude/skills/reportify
```

## Uso

En cualquier proyecto, dentro de Claude Code:

```
/reportify
/reportify céntrate en la comparación de tiempos
```

Deja `REPORT.html` en la raíz del proyecto y guarda cada versión en `.reportify/`.

A mano, sin Claude:

```bash
python3 scripts/reportify.py check examples/eval-herramientas.json
python3 scripts/reportify.py render examples/eval-herramientas.json -o /tmp/informe.html
```

## Piezas

`tldr`, `kpi-delta`, `steps`, `chart` (line, bar, scatter, dots, hbar, before-after, heatmap), `matrix`, `table`, `views`, `checks`, `code`, `cards`, `note`, `decisions`, `caveats`, `next` y `section`. Cuando ninguna sirve, `custom`; lo que faltó se apunta en `gaps`. El detalle de cada una está en `blocks.md`.

## Estructura

```
reportify-skill/
├── SKILL.md         instrucciones para Claude
├── blocks.md        ficha de las piezas: cuál usar y su JSON
├── scripts/         reportify.py: valida el JSON y genera el HTML
├── templates/       HTML base y JS de los bloques
├── themes/          un tema por carpeta (theme.json + decor.css opcional)
├── schema/          report.schema.json
├── i18n/            textos en es y en
├── examples/        report.json de prueba
└── tests/
```

## Pruebas

```bash
python3 -m unittest discover -s tests
```

## Requisitos

Python 3.9 o posterior (solo librería estándar). Las librerías de gráficos se cargan desde CDN con versión fijada.
