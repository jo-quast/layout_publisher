# layout_publisher
QGIS plugin that lets the user manage print layouts and publish several at once.

Instead of opening each print layout and exporting it by hand, Layout Publisher
adds a dockable panel to the QGIS main window. It lists all print layouts of the
current project. You pick the ones you want and export them as PDF, PNG or SVG
into a folder of your choice, up to date with the current state of the project.
The panel also manages your layouts: open, create, duplicate, rename and delete
them with the toolbar above the list or its right-click menu.

<img src="docs/panel.png" alt="Layout Publisher panel" width="320">
</br>
<img src="docs/publish-progress.png" alt="Publishing progress window" width="320">

## Features

- Dockable panel listing all print layouts of the current project, kept in sync
  when layouts are added, renamed or removed, or another project is opened
- An icon next to each entry shows whether it is a print layout or a report
- Multi-selection, plus **All** / **None** buttons
- A message in place of the list when there are no layouts, or no project is
  open
- **Open:** open the selected layout in the layout designer with the first
  button above the list, or double-click it
- **New layout:** the button next to it creates an empty print layout (with
  the same dialog as QGIS's Layout Manager) and opens it in the layout designer
- **Duplicate:** the button next to it copies the selected layout, with all its
  items, under a new name and opens the copy in the layout designer
- **Rename:** the button next to it changes the name of the selected layout,
  with the same name dialog
- **Delete:** the last button deletes the selected layouts, after a
  confirmation that lists them
- Open, Duplicate, Rename and Delete are also in the menu when you right-click
  the list. They are greyed out when they don't fit the selection: all but
  Delete need exactly one selected layout
- **Publish:** export the selected layouts as **PDF**, **PNG** or **SVG**, with
  maps, legends, labels, tables and pictures showing the current state of the
  project, without refreshing them first
- A default **export location** that is remembered between sessions
- A progress window while publishing, with a green check next to every
  layout that was exported and a red cross (with the error as tooltip) for any
  that failed
- **Stop** an export from the progress window; the remaining layouts are
  skipped

## Requirements

- QGIS 3.30 or newer, including QGIS 4 (Qt6)
- No additional Python packages

## Installation

**From the QGIS Plugin Manager:**

1. In QGIS, open **Plugins → Manage and Install Plugins…**
2. Search for **Layout Publisher** and click **Install Plugin**.

**From a ZIP file:**

1. Download the plugin as a ZIP file from
   https://plugins.qgis.org/plugins/layout_publisher/. The ZIP must contain a
   single top-level folder named `layout_publisher`.
2. In QGIS, open **Plugins → Manage and Install Plugins… → Install from ZIP**
   and select the file.

To create the ZIP yourself, run this in the repository folder:

```bash
git archive --format=zip --prefix=layout_publisher/ -o layout_publisher.zip HEAD
```

It packs the plugin as of the last commit into a `layout_publisher` folder and
leaves out everything that isn't needed to run it (tests, docs, git and editor
files; see `export-ignore` in `.gitattributes`). Don't use Finder's
"Compress" command on macOS: it adds a `__MACOSX` folder that QGIS tries to
load as a plugin, and it would include all of those files.

## Usage

1. Open the panel with the Layout Publisher button in the toolbar, or via
   **Plugins → Layout Publisher**. Use the same button to hide it again.
2. To open a layout in the layout designer, double-click it in the list, or
   select it and click the Open button, the first button above the list.
   To create a layout, click the New Print Layout button above the list (it
   has the same icon as in QGIS), enter a name (or leave it empty for a
   generated one) and click **OK**. The new, empty layout opens in the layout
   designer.
   To copy a layout, select it and click the Duplicate Layout button next to
   it; the name is prefilled with "*layout name* copy".
   To rename a layout, select it, click the Rename button, change the name and
   click **OK**. Layout names must be unique, as everywhere in QGIS.
   To delete layouts, select them and click the Delete button, the last button
   above the list, then confirm with **Yes**.
   All of these except creating a layout are also in the menu when you
   right-click a layout in the list.
   Select one or more layouts in the list (Ctrl/Cmd-click or Shift-click, or
   use **All**).

### Publishing layouts

3. Choose the export format, **PDF**, **PNG** or **SVG**.
4. Click **Set…** and choose the folder to export to. The button changes to
   **Change…** once a folder is set. The folder and format are remembered.
5. Click **Publish**. A progress window opens and shows each layout as it is
   exported. When it says *Done*, click **Close**.

To stop an export, click **Stop** in the progress window (or press Esc). The
layout that is currently being exported is finished first; the remaining
layouts are skipped and marked with a grey dash.

Files are named after the layout, for example `Site plan.pdf`. Characters that
aren't allowed in file names (`\ / : * ? " < > |`) are replaced with `_`.

Published layouts always show the current state of the project, so there is
nothing to refresh first: changed layer styles and data (also data changed by
other programs), renamed or added layers in legends, label expressions,
attribute tables, settings defined by expressions (for example a color taken
from a project variable) and pictures whose file was replaced. Item settings stay as
set up in the layout designer, such as a map's extent, scale, locked layers or
the map theme it follows (a map that follows a theme shows the theme's current
layers).

## Known limitations

The plugin does only what is listed above. Please be aware of the following:

- **Atlas layouts** are exported like normal layouts, as a single file. There
  is no export of one file per atlas page.
- **Export settings can't be changed.** Layouts are exported with QGIS's
  default PDF, image and SVG export settings, so resolution follows each
  layout's own export resolution. There are no options for DPI, compression,
  metadata or other settings in the panel.
- **Only PDF, PNG and SVG** are supported (no JPEG, TIFF, ...).
- **SVG has limits.** SVG can't represent everything a layout can contain
  (for example some blend modes and effects), and raster content such as
  basemaps is embedded as images. Check SVG exports before using them.
- **Existing files are overwritten** without asking if a file with the same
  name is already in the export folder.
- **File name collisions:** because special characters are replaced with `_`,
  two layouts such as `A/B` and `A:B` would both become `A_B` and the second
  would overwrite the first.
- **Multi-page layouts** exported as PNG or SVG may produce one file per
  page, with the file naming for additional pages decided by QGIS. This
  hasn't been tested thoroughly.
- **Stop takes effect between layouts.** Each layout is exported on QGIS's
  main thread, so QGIS can briefly seem unresponsive while a large layout is
  rendered. The progress window only updates between layouts, and a click on
  Stop ends the export only after the current layout has finished.
- **Map settings aren't changed.** Maps are exported as they are set up in the
  layout designer. Their extent isn't synced with the main map canvas, and
  their scale, locked layers and followed theme stay as they are.
- **Replaced pictures can take up to 30 seconds to show.** QGIS checks whether
  an image file has changed at most every 30 seconds, so a picture replaced
  just before publishing may still be exported in its old version. Publishing
  again a little later exports the new one.
- **Reports can't be published.** QGIS *reports* appear in the list with their
  own icon and can be opened, duplicated, renamed and deleted like print
  layouts, but publishing one fails: the progress window marks it with a red
  cross and a technical error message.
- **One export location for all projects.** The folder and format are stored
  in your QGIS profile, not in the project.
- **Exports aren't verified.** A layout is shown as successful when QGIS
  reports success. The plugin does not inspect the written file.
- **Limited testing.** The plugin was developed and tested on macOS, with
  QGIS 3 and QGIS 4.2.3. It hasn't been tested on Windows or Linux.
- The interface is in **English only**.

## Possible future features

These are ideas, not promises, and they are in no particular order:

- Export atlas layouts, one file per atlas page
- Combine all exported PDFs into one file
- Settings for export resolution (DPI) and other PDF/PNG/SVG options
- More formats, such as JPEG or TIFF
- Ask before overwriting, or choose a file name pattern (for example with a
  date or the project name)
- Keeping the interface responsive while exporting, and stopping during a
  layout's export
- Store the export location per project
- Set up a folder structure for exported layouts
- Support for QGIS reports
- Testing on Windows and Linux
- i18n Translations
- Rename several layouts at once (for example with a prefix/suffix or find/replace)

Suggestions are welcome. Open an issue and describe how you'd use it.

## Reporting problems and contributing

Bug reports and feature requests go to the
[issue tracker](https://github.com/jo-quast/layout_publisher/issues). When
reporting a bug, please include your QGIS version, your operating system and
any error text shown in the panel or in the Python console
(**Plugins → Python Console**) or the **Log Messages** panel.

Pull requests are welcome. Please keep the code PEP 8 compliant (maximum line
length 100), add docstrings for new classes and methods, and add or update
tests for your changes.

### Running the tests

The tests use [pytest](https://pytest.org) and
[pytest-qgis](https://github.com/GispoCoding/pytest-qgis). They need QGIS's
own Python, because the `qgis` module ships with QGIS and can't be installed
with pip. Install the two packages into it once:

```bash
/Applications/QGIS.app/Contents/MacOS/python -m pip install --user pytest pytest-qgis
```

Then run the tests from the repository folder:

```bash
/Applications/QGIS.app/Contents/MacOS/python -m pytest
```

To test with QGIS 4, run the same commands with the Python of your QGIS 4
installation. These paths are for macOS. On Windows and Linux, use the Python
that comes with your QGIS installation instead (on Windows, for example, from
the OSGeo4W Shell). The tests run QGIS without a window, so QGIS doesn't need
to be open. The repository folder must be named `layout_publisher`, because the
tests import the plugin under that name.

## Development

This plugin was developed with the help of Claude, an AI assistant by
Anthropic, which generated much of the initial code and documentation. I
engineered, reviewed, tested and adapted the result and am responsible for
the plugin and its maintenance.

I also use this project to learn Python and PyQGIS, so I now work with
[Claude Code](https://claude.com/claude-code) as a pair programmer. I write
new features, fixes and tests myself. Claude Code explains the PyQGIS and Qt
APIs I need, and reviews my changes. It also helps with documentation such as
docstrings, this README, the changelog, with packaging and git tasks.

## License

Layout Publisher is free software, released under the
[GNU General Public License, version 3](LICENSE).

## Author

Jonathan Quast