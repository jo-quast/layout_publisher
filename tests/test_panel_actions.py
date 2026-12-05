"""Tests for the panel's actions on the selected layouts: Open, Duplicate, Rename, Delete.

The toolbar buttons and the layout list's context menu only show these actions: Qt makes
a button follow its action's enabled state and greys out a disabled action in the menu.
So these tests check the actions themselves (when they are enabled) and that they are
shown in both places. What each action does is tested in the panel's tests for that
action, which trigger the action directly.
"""

import pytest
from qgis.PyQt.QtCore import Qt

ACTION_NAMES = ("open", "duplicate", "rename", "delete")


def action(panel, name):
    """Return the panel's action with the given name, e.g. ``panel.act_open`` for "open"."""
    return getattr(panel, f"act_{name}")


def select(panel, *names):
    """Select exactly the given layouts in the panel's list."""
    list_widget = panel.layout_list.list_widget
    list_widget.clearSelection()
    for name in names:
        list_widget.findItems(name, Qt.MatchFlag.MatchExactly)[0].setSelected(True)


# ---------- when the actions are enabled ----------


@pytest.mark.parametrize(
    ("selected", "expected_enabled"),
    [
        ((), {"open": False, "duplicate": False, "rename": False, "delete": False}),
        (("A",), {"open": True, "duplicate": True, "rename": True, "delete": True}),
        (("A", "B"), {"open": False, "duplicate": False, "rename": False, "delete": True}),
    ],
    ids=["none selected", "one selected", "two selected"],
)
def test_actions_enabled_for_selection(panel, add_layout, selected, expected_enabled):
    """Open, Duplicate and Rename need exactly one selected layout, Delete at least one."""
    add_layout("A")
    add_layout("B")

    select(panel, *selected)

    enabled = {name: action(panel, name).isEnabled() for name in ACTION_NAMES}
    assert enabled == expected_enabled


# ---------- where the actions are shown ----------


def test_context_menu_shows_actions(panel):
    """A right click on the layout list shows the actions, in the toolbar's order."""
    list_widget = panel.layout_list.list_widget

    assert list_widget.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu
    assert list_widget.actions() == [action(panel, name) for name in ACTION_NAMES]


def test_toolbar_buttons_show_actions(panel):
    """Each toolbar button shows its action, so it follows the action's enabled state."""
    for name in ACTION_NAMES:
        button = getattr(panel, f"btn_{name}")

        assert button.defaultAction() is action(panel, name)
