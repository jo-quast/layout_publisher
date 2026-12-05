"""Tests for changing a project's layouts without the panel.

What the panel's actions do with these changes is tested in the panel's own tests.
"""

from layout_publisher.core import layouts
from qgis.core import QgsLayoutItemLabel, QgsPrintLayout


# ---------- Create ----------


def test_create_without_name_generates_names(project):
    """Without a name, each new layout gets the next free generated name."""
    project.setDirty(False)
    first = layouts.create(project)
    second = layouts.create(project)

    assert (first.name(), second.name()) == ("Layout 1", "Layout 2")
    assert project.isDirty()


def test_create_adds_layout_to_project(project):
    """A new layout is created and gets added to the project."""
    project.setDirty(False)
    layout = layouts.create(project, name="New layout")

    assert project.layoutManager().layoutByName("New layout") is layout
    assert project.isDirty()


def test_create_with_taken_name_returns_none(project, add_layout):
    """A layout with the name of an existing one isn't created."""
    add_layout("Site plan")

    assert layouts.create(project, name="Site plan") is None
    assert len(project.layoutManager().layouts()) == 1


# ---------- Duplicate ----------


def test_duplicate_copies_layout(project, add_layout):
    """Duplicating a layout creates a copy with the same items and settings."""
    original = add_layout("Original")
    label = QgsLayoutItemLabel(original)
    label.setText("Hello")
    original.addLayoutItem(label)
    project.setDirty(False)

    copy = layouts.duplicate(project, original, name="Copy")

    assert project.layoutManager().layoutByName("Copy") is copy
    labels = [item for item in copy.items() if isinstance(item, QgsLayoutItemLabel)]
    assert [label.text() for label in labels] == ["Hello"]
    assert project.isDirty()


def test_duplicate_without_name_generates_name(project, add_layout):
    """Duplicating a layout without a name generates a unique name."""
    original = add_layout("Original")
    project.setDirty(False)

    copy = layouts.duplicate(project, original)

    assert project.layoutManager().layoutByName("Layout 1") is copy
    assert project.isDirty()


def test_duplicate_to_taken_name_returns_none(project, add_layout):
    """A copy with the name of an existing layout isn't created."""
    original = add_layout("Original")
    add_layout("Taken")

    assert layouts.duplicate(project, original, name="Taken") is None
    assert len(project.layoutManager().layouts()) == 2


# ---------- Rename ----------


def test_rename_changes_layout_name(project, add_layout):
    """Renaming a layout changes its name in the project."""
    layout = add_layout("Old name")
    project.setDirty(False)

    layouts.rename(project, layout, "New name")

    assert project.layoutManager().layoutByName("New name") is layout
    assert project.isDirty()


def test_rename_to_taken_name_returns_false(project, add_layout):
    """Renaming to the name of another layout changes neither layout's name."""
    layout = add_layout("Old name")
    other = add_layout("Taken")

    assert layouts.rename(project, layout, "Taken") is False
    assert (layout.name(), other.name()) == ("Old name", "Taken")


def test_rename_to_own_name_returns_true(project, add_layout):
    """Renaming a layout to its current name succeeds and changes nothing."""
    layout = add_layout("Old name")

    assert layouts.rename(project, layout, "Old name") is True
    assert [lyt.name() for lyt in project.layoutManager().layouts()] == ["Old name"]


# ---------- Delete ----------


def test_delete_removes_layout(project, add_layout):
    """Deleting layouts removes them from the project."""
    layout1 = add_layout("Layout 1")
    project.setDirty(False)

    layouts.delete(project, layout1)

    assert project.layoutManager().layoutByName("Layout 1") is None
    assert project.isDirty()


def test_delete_non_existing_layout_does_nothing(project, add_layout):
    """Trying to delete a layout that is not in the project does nothing."""
    layout1 = add_layout("Layout 1")
    layout2 = QgsPrintLayout(project)
    project.setDirty(False)

    layouts.delete(project, layout2)

    assert len(project.layoutManager().layouts()) == 1
    assert project.layoutManager().layoutByName("Layout 1") is layout1
