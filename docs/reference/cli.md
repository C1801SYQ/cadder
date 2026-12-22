# Command line

`cadder COMMAND` in a project's repository, or `cadder --project package.module:PROJECT COMMAND` from
elsewhere. Without `--project` it uses `[tool.cadder] project` in the nearest `pyproject.toml`.
`cadder COMMAND --help` lists every option.

A project can add commands of its own, which then show here too (`Project.commands`). Output folders are the
defaults; a project can change them (`Project.outputs`), and most commands take `--out DIR`.

## Checking and exporting

| Command | What it does |
|---|---|
| `check` | Design checks and the project's key numbers |
| `stl [NAMES]` | Export the printed parts to `stl/` |
| `step [NAMES] [--print-frame]` | Export assemblies and the made parts to `step/` as STEP: exact surfaces, names, face colors, placements, one shape per distinct part (a name that is both a part and an assembly gives `NAME.step` and `NAME_assembly.step`) |
| `render [NAMES] [--inspect]` | PNGs of parts and assemblies into `renders/`; `--inspect`: every view, into `renders/inspect/` |
| `part [--list] [NAME] [--json] [--stl PATH]` | A part's (or bonded check's) material, profile and FEM specification |
| `all` | `check`, `stl`, `drilling`, the project's extra outputs (`Project.all_steps`), `render` |

## FEM checks

Guide: [FEM checks](../guide/fem.md).

| Command | What it does |
|---|---|
| `fem NAMES... [--viz]` | FEM check of parts, bonded checks and assembly checks; results in `fem/results/`, verdicts in `fem/verdicts.toml`. Exits 1 unless all pass or are marginal |
| `fem --stale`, `fem --changed-since REV` | Every check that needs it, in parallel |
| `fem NAME --quick` | A coarse run that records nothing and is not a verdict |
| `fem-summary [NAMES] [--stale] [--all] [--json]` | One line per check from its recorded result: verdict, fresh or stale, governing criterion, change since the previous run |
| `fem-status` | FEM state of every part and bonded check; stale verdicts flagged |
| `fem-setup` | Install CalculiX and show the tools a check would use (no project needed) |

## Looking and comparing

| Command | What it does |
|---|---|
| `studio [--port 8766] [--no-open]` | Browse the project's assemblies and parts at http://127.0.0.1:8766/ ([guide](../guide/studio.md)) |
| `diff [A [B]] [--open]` | What changed between two git revisions (default `HEAD` → working tree; [guide](../guide/diff.md)) |

## Buying and making

Guide: [bills of materials, cut plans and print plates](../guide/bom-and-cut-plans.md).

| Command | What it does |
|---|---|
| `bom [ASSEMBLY] [--format csv\|txt]...` | The bill of materials of the project's `root_assembly` (or of the registered assembly named), sub-assemblies included: printed; with `--format` written to `bom/<assembly>.csv` / `.txt` instead |
| `ipn [--sync]` | The project's IPN ledger (needs `ipn_ledger`): printed with the problems it has, or with `--sync` updated: new parts numbered, parts no longer registered retired |
| `cutlist ASSEMBLY` | An assembly's parts cut from stock and sheet, grouped by stock with each one's total: `cutlist/<assembly>.csv` and `.txt` |
| `cutplan ASSEMBLY [--paper a4] [--kerf MM] [--default-bar MM] [--default-sheet LxW] [--strips] [--inventory FILE] [--update-inventory] [--seed N] [--effort N] [--json]` | How to cut an assembly's bar and sheet stock and what to buy: `cutplan/<assembly>.pdf`, `.txt`, `.csv` (purchase list) and `.json`; exits 1 for stock with no spec in `Project.stock` or a piece that fits none |
| `plates ASSEMBLY [--bed 220x220] [--height 200] [--gap 5]` | Lay out an assembly's printed parts on print beds, a plate per material and print profile: `plates/<assembly>/plate_N.stl` and `parts.txt` (defaults: `Project.print_bed_mm`, `print_height_mm`); exits 1 if a part doesn't fit the printer |
| `drilling [NAMES]` | Drilling templates of the project's boards (`Project.drilled_boards`): a 1:1 SVG and a PDF centered on A0, A4 dimension sheets and a hole table, in `drawings/` |

## Documents and other tools

| Command | What it does |
|---|---|
| `docs [SOURCE] [--format html\|pdf]... [--strict]` | The project's booklet from the Markdown in `booklet/` (or `SOURCE`): `build/docs/index.html` and `<project>.pdf`; `--strict` fails on a warning ([guide](../guide/booklet.md)) |
| `freecad [NAMES] [--export-only]` | Build the project's FreeCAD assemblies into `freecad/<name>.FCStd` ([guide](../guide/freecad.md)) |
| `photo COMMAND` | Measure parts from photos: `target`, `info`, `check`, `convert`, `calibrate`, `rectify`, `crop`, `edges`, `holes`, `outline`, `point`, `height`, `triangulate`, `overlay`, `table` (also `python -m cadder.photo`; [guide](../guide/photo.md)) |
| `init PATH [--name PACKAGE] [--cadder-path CHECKOUT]` | Start a new project (no project needed; [guide](../guide/getting-started.md)) |
