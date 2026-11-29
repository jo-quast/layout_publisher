"""Creating, duplicating and exporting single layouts, without any user interface.

The panel decides which layouts to process and reports the results; the functions
here do the work for one layout at a time. They can be tested without creating
the panel.
"""

import os
import re

from qgis.core import (
    QgsLayoutExporter,
    QgsMasterLayoutInterface,
    QgsPrintLayout,
)

from .export_format import ExportFormat

# Characters that are not allowed in file names on Windows (the strictest system)
UNSAFE_FILENAME_CHARS = r'[\\/:*?"<>|]'


def create_layout(project, name=""):
    """Create an empty print layout with one page (A4 landscape) and add it to the project.

    Does what QGIS does for Project > New Print Layout.

    Args:
        project (QgsProject): The project to add the layout to.
        name (str, optional): The layout's name. If empty, a unique name such as
            "Layout 1" is generated.

    Returns:
        QgsPrintLayout: The new layout, now owned by the project's layout manager.
    """
    manager = project.layoutManager()
    if not name:
        name = manager.generateUniqueTitle(QgsMasterLayoutInterface.Type.PrintLayout)
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()  # adds the default page
    layout.setName(name)
    manager.addLayout(layout)
    return layout


def duplicate_layout(project, layout, name=""):
    """Copy a layout, with all its items and settings, and add the copy to the project.

    Does what Duplicate in QGIS's Layout Manager does.

    Args:
        project (QgsProject): The project the layout belongs to; the copy is added to it.
        layout (QgsPrintLayout): The layout to copy.
        name (str, optional): The copy's name. If empty, a unique name such as
            "Layout 1" is generated.

    Returns:
        QgsPrintLayout: The copy, now owned by the project's layout manager, or None
        if QGIS couldn't copy the layout.
    """
    manager = project.layoutManager()
    if not name:
        name = manager.generateUniqueTitle(QgsMasterLayoutInterface.Type.PrintLayout)
    return manager.duplicateLayout(layout, name)


def export_path(export_dir, name, fmt):
    """Return the file path a layout is exported to.

    The file is named after the layout, with characters that aren't allowed in
    file names replaced by ``_``.

    Args:
        export_dir (str): The export folder.
        name (str): The layout's name.
        fmt (ExportFormat): The export format, which gives the file extension.

    Returns:
        str: The path, e.g. ``<export_dir>/Site plan.pdf``.
    """
    safe_name = re.sub(UNSAFE_FILENAME_CHARS, "_", name).strip() or "layout"
    return os.path.join(export_dir, f"{safe_name}.{fmt.extension}")


def export_layout(layout, path, fmt):
    """Export a layout to the given path in the given format, up to date with the project.

    The layout is refreshed first, like Refresh view in the layout designer. Maps, legends,
    labels and tables show the current state on export anyway, but data-defined settings
    (set by expressions, e.g. a color from a project variable) are only re-evaluated by a
    refresh, and pictures only reload a replaced image file then (once QGIS's image cache
    notices the change, after up to 30 seconds). The refresh itself is quick, also for maps.

    Args:
        layout (QgsLayout): The layout to export.
        path (str): The file path to export to.
        fmt (ExportFormat): The format to export in.

    Returns:
        QgsLayoutExporter.ExportResult: The result of the export operation.

    Raises:
        ValueError: If the format is unsupported.
    """
    layout.refresh()  # all items, including maps; see the docstring for why
    exporter = QgsLayoutExporter(layout)
    if fmt == ExportFormat.PDF:
        return exporter.exportToPdf(path, QgsLayoutExporter.PdfExportSettings())
    if fmt == ExportFormat.PNG:
        return exporter.exportToImage(path, QgsLayoutExporter.ImageExportSettings())
    if fmt == ExportFormat.SVG:
        return exporter.exportToSvg(path, QgsLayoutExporter.SvgExportSettings())
    raise ValueError(f"Unsupported format: {fmt.value}")
