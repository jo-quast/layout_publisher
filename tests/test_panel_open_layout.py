"""Tests for opening a layout with the panel's Open action."""


def test_open_opens_selected_layout(panel, add_layout, opened_layouts):
    """Open opens exactly the selected layout, not another one, and only once."""
    add_layout("Overview")
    add_layout("Site plan")
    add_layout("Detail")
    panel.layout_list.select_layout("Site plan")

    panel.act_open.trigger()

    assert opened_layouts == ["Site plan"]
