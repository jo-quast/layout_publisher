# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this
repository. Personal preferences go in `CLAUDE.local.md` (gitignored).

## Project

Layout Publisher is a QGIS plugin (QGIS 3.30 and newer, including QGIS 4 with Qt6; Python, no
extra packages) that adds a dockable panel listing the current project's print layouts, so they
can be managed (open, create, duplicate, rename, delete) and several exported (PDF/PNG/SVG) at
once. The repo root *is* the plugin folder; QGIS loads it as the package `layout_publisher`.

## Commands

There is no build step. `qgis` is not pip-installable; it ships with QGIS, so tests and anything
importing `qgis` must use QGIS's bundled Python wrapper (not the `python3.12` binary next to it,
which fails without the wrapper's `PYTHONHOME`).

Tests (pytest + pytest-qgis, installed with `pip install --user` for QGIS's Python; config in
`pyproject.toml`, which runs QGIS headless with a stub `iface`). Paths are for macOS; on Windows
and Linux use the Python that comes with the QGIS installation:

```bash
/Applications/QGIS.app/Contents/MacOS/python -m pytest              # all tests
/Applications/QGIS.app/Contents/MacOS/python -m pytest tests/test_publisher.py::test_export_pdf
```

The suite runs unchanged on QGIS 3 (Qt5) and QGIS 4 (Qt6); run it with each QGIS's Python when a
change touches Qt or QGIS APIs. Where a QGIS 4 install is on this machine is in `CLAUDE.local.md`.

- `tests/conftest.py` has the fixtures `project` (fresh project per test), `panel` (the panel,
  disconnected afterwards) and `add_layout(name)`; `tests/helpers.py` reads the panel state.
- Imports work as `layout_publisher.…` because `pythonpath = [".."]`: this relies on the repo
  folder being named `layout_publisher`.
- pytest-qgis keeps test settings in `.qgis-settings/` (gitignored), not in the user's profile.

Linting: Ruff (line length 100) and Pylint, configured in `pyproject.toml`. Pylint uses
`ignored-modules` for `qgis`/`PyQt5`; `extension-pkg-allow-list` made it hang in VS Code.

UI behaviour still needs a manual check in QGIS, e.g. with the repo symlinked into the QGIS
profile's plugin folder and reloaded with Plugin Reloader. QGIS 3 and QGIS 4 have separate
profiles (`QGIS3/` and `QGIS4/` folders), each with its own plugin folder. Check icons by eye:
`QgsApplication.getThemeIcon()` returns an empty icon for an unknown name, which tests don't catch.

Packaging (the ZIP must contain a single top-level `layout_publisher/` folder):

```bash
git archive --format=zip --prefix=layout_publisher/ -o layout_publisher.zip HEAD
```

`git archive` packs the last commit only (uncommitted changes are not included) and skips files
marked `export-ignore` in `.gitattributes` (`.gitignore`, `.gitattributes`, `docs/`,
`pyproject.toml`, `tests/`, `CLAUDE.md`); add new non-plugin files there. Untracked/ignored files
such as `CLAUDE.local.md`, `.vscode/` and caches are never included. Don't use `zip -r` on the
folder: it would pack `.git` and editor files. `*.zip` is gitignored.

## Architecture

The root holds only what QGIS needs there (`__init__.py`, `plugin.py`, `metadata.txt`, `icon.png`)
plus docs and tests. The code lives in two subpackages, each with an empty `__init__.py` (regular
packages, not namespace packages): `core/` for work without UI, `ui/` for widgets and dialogs.
Plugin modules import each other relatively (`from ..core import layouts`); tests import
absolutely (`layout_publisher.ui.panel`), since `tests/` is not part of the package.

Root:

- `__init__.py`: `classFactory(iface)`, the QGIS entry point; imports `plugin` lazily.
- `plugin.py`: `LayoutPublisherPlugin` lifecycle. `initGui` creates the panel and reuses its
  `toggleViewAction()` as the toolbar/menu action; `unload` must call `panel.disconnect_signals()`
  before deleting the panel so project signals don't reach a deleted widget.

`core/`:

- `layouts.py`: changes a project's layouts (the layout manager is QGIS's model of them):
  `find`, `create`, `duplicate`, `rename`, `delete`. Used as a module
  (`from ..core import layouts`, then `layouts.create(...)`). Each change marks the project
  dirty. Rule: everything that changes layouts goes here; the panel only talks to the user
  (selection, dialogs, messages) and never calls `layoutManager()` itself.
  - Layout names are unique, as in QGIS: `addLayout` and `duplicateLayout` refuse a taken
    name, but `QgsLayout.setName` doesn't check, so `rename` does. Don't allow duplicate
    names: the plugin finds layouts by name, and exports are named after them.
  - A change that isn't possible (a taken or empty name, deleting a layout that isn't in the
    project) changes nothing and returns `None`/`False` instead of raising; the panel turns
    that into an error message.
- `publisher.py`: publishing one layout without UI: `export_path`, `export_layout`.
  - `export_layout` first calls `layout.refresh()` (all items, including maps; costs a few
    ms), so data-defined settings are re-evaluated and pictures show replaced files (after
    QGIS's image cache notices, up to 30 s); QGIS keeps maps, legends, labels and tables
    current on export itself. `tests/test_publisher_export_up_to_date.py` checks the exported
    result per item kind, not how it is achieved.
  - Tests that fake the export patch `layout_publisher.ui.panel.export_layout` (where it's
    used).
- `export_format.py`: the `ExportFormat` enum (value = shown/saved name, `extension` property).

`ui/`:

- `panel.py`: `LayoutPublisherPanel` (a `QDockWidget`; QGIS calls dock widgets "panels") puts
  the parts together and carries out the actions on the layouts (open, create, duplicate,
  rename, delete, publish). Its object name stays `"LayoutPublisherDock"`: QGIS saves
  the panel's position under it.
  - `__init__` only outlines the panel; the groups are built in `_build_*` methods. Create the
    `LayoutList` before the selection row (the row connects to its `list_widget`).
  - Open, Duplicate, Rename and Delete are `QAction`s (`act_*`), shown both by the toolbar
    buttons (`setDefaultAction`) and by the list's right-click menu (`ActionsContextMenu`).
    `update_layout_actions_state` enables them for the selection (exactly one layout, or at
    least one for Delete). `triggered` passes `checked`, so they're connected via lambdas;
    tests call `act_*.trigger()`.
  - Export folder and format persist in `QgsSettings` (`LayoutPublisher/export_dir`,
    `LayoutPublisher/export_format`), i.e. per QGIS profile, not per project.
  - Publishing runs synchronously on the main thread; `QApplication.processEvents()` between
    layouts keeps `PublishProgressDialog` repainting and lets its Stop button be clicked.
    Per-layout failures are collected and reported, not raised.
  - Feedback: `self.status` (`StatusLabel`) for normal messages, `show_error()` for errors
    (status line + QGIS message bar). Message texts are `MSG_*` constants that tests import.
- `layout_list.py`: `LayoutList`, the list and empty-state message (the double-click hint is a
  tooltip).
  - Stays in sync via `populate`, connected to every signal returned by `_project_signals()`;
    that single tuple is used for both connecting and disconnecting, so add new project signals
    there only. The panel's `disconnect_signals()` delegates to it.
  - When there are no layouts, `populate` shows a message instead of the list; `project_in_use()`
    decides which one (QGIS always has a project, so "in use" = has a file name or is dirty).
  - List items hold only the layout **name** (`selected_names()`). The panel's actions take
    names (`open_layout(name)`, `delete_layouts(names)`, ...) and look each layout up right
    before using it, via `layouts.find()` / the panel's `_find_layout()`, and must handle
    `None`: a layout can be deleted meanwhile (e.g. while a dialog is open or between exports).
- `layout_name_dialog.py`: `LayoutNameDialog` (a `QgsNewNameDialog` set up like QGIS's own
  "Create Print Layout" dialog), used by New layout, Duplicate (with a prefilled name) and
  Rename (`rename=True`: current name prefilled and allowed, empty name not allowed) via the
  panel's `_ask_layout_name`. Tests replace its `exec` to answer it headlessly
  (`answer_name_dialog` fixture).
- `icons/`: the plugin's own SVG icons, only for buttons without a matching QGIS theme icon
  (`open_layout.svg`, `rename_layout.svg`, `delete_layout.svg`, loaded via `panel.ICONS_DIR`,
  which is relative to `ui/`). Prefer `QgsApplication.getThemeIcon()`.
- `progress_dialog.py`: `PublishProgressDialog`, one row per layout with a status mark.
- `status_label.py`: `StatusLabel`, the status line with a clear button.

## Conventions

- PEP 8, max line length 100; Google-style docstrings (`Args:` / `Returns:`) on classes and methods.
- Docstrings describe behaviour; mention the plugin's own functions, classes, constants and
  test modules by name only where unavoidable (e.g. a class's own attributes), so renames
  don't leave them outdated. Names of QGIS/Qt APIs are fine.
- The same code runs on QGIS 3 (Qt5) and QGIS 4 (Qt6). Import Qt via `qgis.PyQt` (it maps to
  PyQt5 or PyQt6, and still offers `QAction` in `QtWidgets` under Qt6), use fully qualified
  enums (e.g. `Qt.AlignmentFlag.AlignTop`, `QgsLayoutExporter.ExportResult.Success`) and
  `exec()`, not `exec_()`. Avoid QGIS APIs that only exist in one of the two; an API deprecated
  in QGIS 4 may stay in use while its replacement is missing in QGIS 3.30.
- UI text is English only.

## Releases

On a version change, update `version=` and the `changelog=` entry in `metadata.txt`.
`qgisMaximumVersion=4.99` there means all of QGIS 4: the PyQGIS API stays stable within a major
version, so it's set per major version, not to the latest release (without it, QGIS assumes the
minimum's major version + `.99`, which would exclude QGIS 4). `supportsQt6=True` marks the plugin
as Qt6-ready on plugins.qgis.org.

When behaviour changes, keep the README's "Features", "Known limitations" and "Possible future
features" sections in sync, since they document exactly what the plugin does and doesn't do.
