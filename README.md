# reportify

Una skill para [Claude Code](https://claude.com/claude-code) que cambia el resumen largo en markdown por un informe corto y visual.

Al terminar un trabajo, escribes `/reportify` y Claude deja un `REPORT.html` en tu proyecto: la conclusión arriba, las cifras con su meta, los gráficos, lo que se comprobó y lo que falló.

![La cabecera de un informe: conclusión, cifras con meta e índice](docs/informe-claro.png)

## Por qué

Después de un trabajo largo, Claude suele entregar un `.md` enorme que nadie lee. reportify parte de otra idea:

- **Poco texto, mucha evidencia.** Números, gráficos, tablas y diffs en lugar de párrafos.
- **El resumen a la vista, el detalle a un clic.** La cabecera no crece; el detalle va plegado.
- **Honesto por diseño.** Cada cifra sale de un archivo o de un comando. Lo que falló, lo que se descartó y lo que no se midió tienen su sitio fijo.
- **Todos los informes se ven igual.** Claude no escribe HTML: escribe los datos, y un programa arma la página.

![Gráficos con margen de error, meta y colores por papel, en oscuro](docs/informe-oscuro.png)

## Instalación

Necesitas Claude Code y Python 3.9 o posterior. No hay nada más que instalar.

```bash
git clone https://github.com/AceRog1/reportify-skill.git ~/.claude/skills/reportify
```

Eso es todo. Abre una sesión nueva de Claude Code (o escribe `/reload-skills` en una abierta) y el comando `/reportify` ya existe en todos tus proyectos.

Para actualizarla:

```bash
git -C ~/.claude/skills/reportify pull
```

<details>
<summary>Otras formas de instalarla</summary>

**Si ya tienes el repositorio en otra carpeta**, enlázalo en vez de clonarlo otra vez:

```bash
ln -s /ruta/a/reportify-skill ~/.claude/skills/reportify
```

La skill usa lo que haya en esa carpeta en cada momento, incluida la rama que tengas puesta.

**Solo para un proyecto**, clónala dentro de ese proyecto:

```bash
git clone https://github.com/AceRog1/reportify-skill.git .claude/skills/reportify
```

**Para quitarla**, borra `~/.claude/skills/reportify`.

</details>

## Uso

No hay que preparar nada en cada proyecto: la primera vez que la usas, crea lo que necesita.

Dentro de Claude Code, al terminar un trabajo:

```
/reportify
```

Si quieres que se centre en algo, dilo detrás:

```
/reportify céntrate en los tiempos y en lo que sigue roto
```

También vale pedirlo con tus palabras («hazme el informe de esto»). Y si acabas un trabajo largo sin pedirlo, Claude te lo ofrece en una línea y espera tu respuesta; nunca lo genera por su cuenta.

Al acabar, Claude te dice dónde quedó y te da la conclusión en dos o tres líneas:

```
Informe listo: REPORT.html

XGBoost llega a F1 0,807 en test, frente a 0,739 del baseline, y pasa la meta
de 0,80 por poco. La meta no se cumple por segmento: prepago se queda en 0,62
con solo 150 clientes. El test es de un solo mes.

Apunté 3 cosas que las piezas no dejaron mostrar bien.
```

Abre `REPORT.html` en el navegador. Tiene modo claro y oscuro, se puede imprimir y lleva flechas para pasar de una versión a otra.

**¿Algo no te convence?** Pídele el cambio a Claude en la misma sesión. Cada informe que ves es una versión nueva, así que queda registrado qué se corrigió.

### Qué deja en tu proyecto

```
tu-proyecto/
├── REPORT.html              el último informe
└── .reportify/
    ├── config.json          idioma, tema y si se versiona
    ├── draft.json           el borrador que escribe Claude
    ├── ledger.jsonl         una línea por informe
    └── reports/
        ├── 0001-2026-12-05-baseline-xgboost/
        │   ├── report.json
        │   └── report.html
        └── 0002-2026-12-06-ajuste-de-lr/
```

En un repositorio git, la primera vez añade `REPORT.html`, `HISTORY.html` (un nombre reservado para más adelante) y `.reportify/` a `.gitignore` y te avisa: el historial vive solo en tu máquina. Si prefieres guardarlo en git, borra esas líneas y pon `"track": true` en `.reportify/config.json`.

El informe sale en el idioma en que le hablas a Claude, en español o en inglés.

## Qué puede mostrar

| Quieres mostrar… | Pieza |
|---|---|
| La conclusión, en una frase | `tldr` |
| 3 o 4 cifras clave, con su antes, su meta o su margen | `kpi-delta` |
| Qué se hizo, en orden, y cómo acabó cada paso | `steps` |
| Varias opciones contra una meta, con margen de error | `chart` · `dots` |
| Una cantidad por opción, con línea de límite | `chart` · `hbar` |
| Antes y después de un cambio, por grupo | `chart` · `before-after` |
| Una cifra por cada cruce de fila y columna | `chart` · `heatmap` |
| Una evolución, una comparación, una relación | `chart` · `line`, `bar`, `scatter` |
| Qué opción sirve en cada caso: sí, dudoso, no | `matrix` |
| El detalle fila a fila, para ordenar y buscar | `table` |
| El mismo cuadro para varios grupos, con botones | `views` |
| Qué se comprobó y cómo salió | `checks` |
| Un diff, un fragmento de código o una salida de consola | `code` |
| El contexto: datos, método, entorno | `cards`, `note` |
| Qué se eligió, qué se descartó y por qué | `decisions` |
| Lo que puede estar mal o falta por medir | `caveats` |
| Qué viene después | `next` |

El detalle de cada pieza, con su JSON, está en [`blocks.md`](blocks.md). Un informe entero de ejemplo: [`examples/eval-herramientas.json`](examples/eval-herramientas.json).

### Cuando ninguna pieza sirve

Claude puede dibujar una **pieza libre** (`custom`): un gráfico propio o un dibujo, con los colores del tema. Para usarla tiene que escribir qué quería mostrar y por qué ninguna pieza le servía.

Y cuando se las arregla con una pieza que no encajaba del todo, lo apunta en `gaps`. Nada de eso se ve en el informe: queda guardado en `.reportify/`, y sirve para decidir qué piezas añadir después.

## Cómo funciona

```
Claude reúne la evidencia → escribe report.json → reportify.py lo valida → REPORT.html
```

1. Claude junta las cifras desde los archivos y comandos del trabajo.
2. Escribe un `report.json` eligiendo piezas del catálogo.
3. El programa lo valida. Si algo está mal, no genera nada y dice dónde está el problema y cómo arreglarlo.
4. Arma la página, la guarda como versión nueva y actualiza `REPORT.html`.

Tus datos no salen de tu máquina. Lo único que viene de internet es la librería de gráficos ([ECharts](https://echarts.apache.org), con versión fija), que el navegador descarga al abrir el informe. Sin conexión no se dibujan los gráficos de líneas, barras y dispersión ni los gráficos libres; todo lo demás se ve igual.

## A mano, sin Claude

El programa también se puede usar solo:

```bash
cd ~/.claude/skills/reportify

python3 scripts/reportify.py check examples/eval-herramientas.json
python3 scripts/reportify.py render examples/eval-herramientas.json -o /tmp/informe.html
```

| Comando | Qué hace |
|---|---|
| `check informe.json` | Valida, sin generar nada |
| `render informe.json` | Valida, publica una versión nueva y actualiza `REPORT.html` |
| `render informe.json --replace` | Reemplaza la última versión en vez de crear otra |
| `render informe.json -o salida.html` | Genera un HTML suelto, sin versionar |
| `render informe.json --project carpeta` | Publica en esa carpeta en vez de en la actual |

## Lo que todavía no hace

- El histórico del proyecto (`HISTORY.html`).
- Flujos y grafos interactivos.
- Temas propios: por ahora solo está el tema `reportify`.
- Guardar el punto de partida al empezar un trabajo, para comparar al final.

## Desarrollo

```bash
python3 -m unittest discover -s tests
```

```
reportify-skill/
├── SKILL.md         instrucciones para Claude
├── blocks.md        ficha de las piezas: cuál usar y su JSON
├── scripts/         reportify.py: valida el JSON y genera el HTML
├── templates/       HTML base, CSS y JS del informe
├── themes/          un tema por carpeta
├── schema/          report.schema.json
├── i18n/            textos en español e inglés
├── examples/        informes de ejemplo
├── docs/            imágenes de este README
└── tests/
```

Solo usa la librería estándar de Python. El informe necesita un navegador de 2024 en adelante.

## Licencia

[Apache 2.0](LICENSE). © 2026 AceRog1.
