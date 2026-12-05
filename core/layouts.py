"""Finding, creating, duplicating, renaming and deleting a project's print layouts.

These functions change the layouts in a project's layout manager (QGIS's model of the
layouts) and nothing else: they don't ask the user anything or show messages. That is
the panel's part. Each change marks the project as modified, so QGIS asks to save it.

Layout names are unique, as everywhere in QGIS. If a change isn't possible, e.g. because
the name is taken, nothing is changed and the function returns None or False.
"""

from qgis.core import QgsMasterLayoutInterface, QgsPrintLayout


def find(project, name):
    """Return the project's layout with the given name.

    Args:
        project (QgsProject): The project to look in.
        name (str): The layout's name.

    Returns:
        QgsPrintLayout | None: The layout, or None if the project has none with that name.
    """
    return project.layoutManager().layoutByName(name)


def create(project, name=""):
    """Create an empty print layout with one page (A4 landscape) and add it to the project.

    Does what QGIS does for Project > New Print Layout.

    Args:
        project (QgsProject): The project to add the layout to.
        name (str, optional): The layout's name. If empty, a unique name such as
            "Layout 1" is generated.

    Returns:
        QgsPrintLayout | None: The new layout, now owned by the project's layout manager,
        or None if the name is taken.
    """
    manager = project.layoutManager()
    if not name:
        name = manager.generateUniqueTitle(QgsMasterLayoutInterface.Type.PrintLayout)
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()  # adds the default page
    layout.setName(name)
    if not manager.addLayout(layout):  # QGIS refuses a taken name
        return None
    project.setDirty(True)
    return layout


def duplicate(project, layout, name=""):
    """Copy a layout, with all its items and settings, and add the copy to the project.

    Does what Duplicate in QGIS's Layout Manager does.

    Args:
        project (QgsProject): The project the layout belongs to; the copy is added to it.
        layout (QgsPrintLayout): The layout to copy.
        name (str, optional): The copy's name. If empty, a unique name such as
            "Layout 1" is generated.

    Returns:
        QgsPrintLayout | None: The copy, now owned by the project's layout manager, or
        None if QGIS couldn't copy the layout, e.g. because the name is taken.
    """
    manager = project.layoutManager()
    if not name:
        name = manager.generateUniqueTitle(QgsMasterLayoutInterface.Type.PrintLayout)
    copy = manager.duplicateLayout(layout, name)
    if copy is not None:
        project.setDirty(True)
    return copy


def rename(project, layout, new_name):
    """Give a layout a new name.

    Unlike adding or duplicating a layout, QGIS's ``setName`` doesn't check that the name
    is free, so this function does.

    Args:
        project (QgsProject): The project the layout belongs to.
        layout (QgsPrintLayout): The layout to rename.
        new_name (str): The new name.

    Returns:
        bool: True if the layout now has the new name (also if it already had it), False
        if the name is empty or taken by another layout.
    """
    if new_name == layout.name():
        return True  # nothing to change
    if not new_name or find(project, new_name) is not None:
        return False
    layout.setName(new_name)
    project.setDirty(True)
    return True


def delete(project, layout):
    """Remove a layout from the project. QGIS closes its layout designer, if open.

    Args:
        project (QgsProject): The project the layout belongs to.
        layout (QgsPrintLayout): The layout to delete.

    Returns:
        bool: True if the layout was removed, False if it isn't in the project.
    """
    removed = project.layoutManager().removeLayout(layout)
    if removed:
        project.setDirty(True)
    return removed
