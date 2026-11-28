"""Tests for the dialog asking for a layout's name (``LayoutNameDialog``).

These test which names the dialog accepts. What the New layout, Duplicate and Rename
buttons do with the answer is tested in the ``test_panel_*`` modules for each button.
"""

import pytest

from helpers import ok_button, shows_warning
from layout_publisher.ui.layout_name_dialog import WARNING_NAME_EXISTS, LayoutNameDialog
from qgis.PyQt.QtWidgets import QLineEdit


# ---------- General ----------


@pytest.mark.parametrize("rename", [False, True], ids=["create", "rename"])
def test_dialog_prefills_name(add_layout, rename):
    """A name passed to the dialog is filled in, and can be confirmed if it is unused."""
    add_layout("Site plan")

    dialog = LayoutNameDialog(name="Site plan copy", rename=rename)

    assert dialog.findChild(QLineEdit).text() == "Site plan copy"
    assert ok_button(dialog).isEnabled()


@pytest.mark.parametrize("rename", [False, True], ids=["create", "rename"])
def test_dialog_warns_about_existing_name(add_layout, rename):
    """In both modes, the name of another layout disables OK and shows a warning."""
    add_layout("Old name")
    add_layout("Existing name")

    dialog = LayoutNameDialog(name="Old name", rename=rename)
    dialog.findChild(QLineEdit).setText("Existing name")

    assert not ok_button(dialog).isEnabled()
    assert shows_warning(dialog, WARNING_NAME_EXISTS)


# ---------- Creating (New layout, Duplicate) ----------


def test_dialog_ok_enabled_for_empty_name(project):  # pylint: disable=unused-argument
    """An empty name is allowed when creating a new layout: QGIS then generates one."""
    dialog = LayoutNameDialog(rename=False)

    dialog.findChild(QLineEdit).setText("")

    assert ok_button(dialog).isEnabled()


# ---------- Renaming ----------


def test_dialog_ok_disabled_for_empty_name_when_renaming(add_layout):
    """An empty name is not allowed when renaming."""
    add_layout("Site plan")
    dialog = LayoutNameDialog(name="Site plan", rename=True)

    dialog.findChild(QLineEdit).setText("")

    assert not ok_button(dialog).isEnabled()


def test_dialog_allows_current_name_when_renaming(add_layout):
    """Renaming a layout to its current name is possible."""
    add_layout("Site plan")

    dialog = LayoutNameDialog(name="Site plan", rename=True)

    assert ok_button(dialog).isEnabled()
    assert not shows_warning(dialog, WARNING_NAME_EXISTS)
