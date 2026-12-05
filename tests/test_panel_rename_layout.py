"""Tests for renaming a layout with the panel's Rename action."""

from helpers import listed_layouts


def test_renaming_changes_layout_name(project, panel, add_layout, answer_name_dialog):
    """Renaming a layout changes its name in the list and in the project."""
    add_layout("Old name")

    answer_name_dialog("New name")
    panel.layout_list.select_layout("Old name")
    panel.act_rename.trigger()

    assert len(project.layoutManager().layouts()) == 1
    assert listed_layouts(panel) == ["New name"]


def test_cancel_renaming_does_not_change_name(project, panel, add_layout, answer_name_dialog):
    """Canceling a rename does not change the layout name."""
    add_layout("Old name")

    answer_name_dialog(None)
    panel.layout_list.select_layout("Old name")
    panel.act_rename.trigger()

    assert len(project.layoutManager().layouts()) == 1
    assert "Old name" in listed_layouts(panel)
