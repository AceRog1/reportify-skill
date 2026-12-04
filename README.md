# reportify

Skill para Claude Code que, al terminar un trabajo largo, entrega un HTML corto, visual e interactivo con lo que se hizo.

Claude escribe un `report.json`; `scripts/reportify.py` lo valida y lo convierte en `REPORT.html`.

## Estructura

```
reportify-skill/
├── SKILL.md         instrucciones para Claude
├── scripts/         reportify.py: valida el JSON y genera el HTML
├── templates/       HTML base y JS de los bloques
├── themes/          un tema por carpeta (theme.json + decor.css opcional)
├── schema/          report.schema.json
├── recipes/         qué bloques usar en cada caso
├── i18n/            textos en es y en
├── examples/        report.json de prueba
└── tests/
```

## Requisitos

Python 3 (solo librería estándar). Las librerías de gráficos se cargan desde CDN con versión fijada.
