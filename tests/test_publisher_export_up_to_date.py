"""Tests that an exported layout shows the current state of the project, for every kind of item.

Each test exports a layout, changes what one kind of item shows (data, style, a layer's
name, ...) and exports the same layout again. That second export must look
exactly like the export of a new layout that is set up the same way, which can only show
the current state, and different from the first export. Whether an item is brought up to
date by the plugin or by QGIS itself is not these tests' concern.
"""

from types import SimpleNamespace

import pytest
from layout_publisher.core.export_format import ExportFormat
from layout_publisher.core.publisher import export_layout
from qgis.core import (
    QgsExpressionContextUtils,
    QgsFeature,
    QgsGeometry,
    QgsLayoutFrame,
    QgsLayoutItemAttributeTable,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutObject,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsMarkerSymbol,
    QgsPointXY,
    QgsProperty,
    QgsRectangle,
    QgsSingleSymbolRenderer,
    QgsVectorLayer,
)
from qgis.PyQt.QtGui import QImage


@pytest.fixture
def state(project):
    """Return what the layouts show: a point layer with one red point, a title and a color.

    The color is the project variable ``highlight_color``, used by data-defined settings.

    The layer is a memory layer; features added through its data provider stand in for
    changes made outside QGIS, e.g. by another program writing to the file or database.
    """
    project.setTitle("Old title")
    QgsExpressionContextUtils.setProjectVariable(project, "highlight_color", "red")
    places = QgsVectorLayer("Point?crs=EPSG:3857&field=name:string", "places", "memory")
    set_color(places, "red")
    project.addMapLayer(places)
    add_place(places, "Alpha", 0, 0)
    return SimpleNamespace(project=project, places=places)


def set_color(layer, color):
    """Draw the layer's points as large circles of the given color."""
    symbol = QgsMarkerSymbol.createSimple({"color": color, "size": "8"})
    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def add_place(layer, name, x, y):
    """Add a point directly to the layer's data provider, bypassing any edit session."""
    feature = QgsFeature(layer.fields())
    feature.setAttributes([name])
    feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x, y)))
    layer.dataProvider().addFeatures([feature])


def place(item, x, y, width, height):
    """Move and resize a layout item, in millimeters on the page."""
    item.attemptMove(QgsLayoutPoint(x, y))
    item.attemptResize(QgsLayoutSize(width, height))


# ---------- the kinds of items: how to add one, and what to change ----------


def add_map(layout, st):
    """Add a map of the point layer."""
    map_item = QgsLayoutItemMap(layout)
    place(map_item, 10, 10, 100, 100)
    map_item.setLayers([st.places])
    map_item.setExtent(QgsRectangle(-100, -100, 100, 100))
    layout.addLayoutItem(map_item)
    return map_item


def change_map(st):
    """Add a point (as if from outside QGIS) and change the style."""
    add_place(st.places, "Beta", 50, 50)
    set_color(st.places, "blue")


def add_legend(layout, st):
    """Add a legend for a map, listing the project's layers."""
    legend = QgsLayoutItemLegend(layout)
    legend.setLinkedMap(add_map(layout, st))
    legend.setAutoUpdateModel(True)
    legend.attemptMove(QgsLayoutPoint(120, 10))
    layout.addLayoutItem(legend)


def change_legend(st):
    """Rename the layer and add another one."""
    st.places.setName("sites")
    st.project.addMapLayer(QgsVectorLayer("LineString?crs=EPSG:3857", "roads", "memory"))


def add_label(layout, st):
    """Add a title-like label with the project title and the number of points."""
    label = QgsLayoutItemLabel(layout)
    label.setText("[% @project_title %]: [% aggregate('places', 'count', \"name\") %] places")
    place(label, 10, 10, 200, 20)
    layout.addLayoutItem(label)


def change_label(st):
    """Change the project title and add a point (as if from outside QGIS)."""
    st.project.setTitle("New title")
    add_place(st.places, "Beta", 50, 50)


def add_table(layout, st):
    """Add an attribute table of the point layer."""
    table = QgsLayoutItemAttributeTable.create(layout)
    table.setVectorLayer(st.places)
    layout.addMultiFrame(table)
    frame = QgsLayoutFrame(layout, table)
    place(frame, 10, 10, 100, 60)
    table.addFrame(frame)


def change_table(st):
    """Add a point (as if from outside QGIS)."""
    add_place(st.places, "Beta", 50, 50)


def add_data_defined_label(layout, st):
    """Add a label whose background color and position come from expressions.

    Settings set with the expression button next to them in the layout designer are
    "data-defined"; here they follow the project variable ``highlight_color``.
    """
    label = QgsLayoutItemLabel(layout)
    label.setText("Highlighted")
    place(label, 10, 10, 60, 20)
    label.setBackgroundEnabled(True)
    properties = label.dataDefinedProperties()
    properties.setProperty(
        QgsLayoutObject.DataDefinedProperty.BackgroundColor,
        QgsProperty.fromExpression("@highlight_color"),
    )
    properties.setProperty(
        QgsLayoutObject.DataDefinedProperty.PositionX,
        QgsProperty.fromExpression("if(@highlight_color = 'red', 10, 100)"),
    )
    layout.addLayoutItem(label)


def change_data_defined_label(st):
    """Change the project variable the label's background color and position follow."""
    QgsExpressionContextUtils.setProjectVariable(st.project, "highlight_color", "blue")


ITEM_KINDS = {
    "map": (add_map, change_map),
    "legend": (add_legend, change_legend),
    "label": (add_label, change_label),
    "attribute table": (add_table, change_table),
    "data-defined settings": (add_data_defined_label, change_data_defined_label),
}


# ---------- the test ----------


@pytest.mark.parametrize("kind", ITEM_KINDS)
def test_export_shows_current_state(state, add_layout, tmp_path, kind):
    """An exported layout shows changes made since its last export, like a new layout."""
    add_item, change = ITEM_KINDS[kind]
    layout = add_layout("Existing layout")
    add_item(layout, state)
    before = exported_image(layout, tmp_path / "before.png")

    change(state)
    after = exported_image(layout, tmp_path / "after.png")

    new_layout = add_layout("New layout")
    add_item(new_layout, state)
    assert after == exported_image(new_layout, tmp_path / "new.png")
    assert after != before  # the change really shows in the export


def exported_image(layout, path):
    """Export the layout as PNG, as when publishing, and return the exported image."""
    export_layout(layout, str(path), ExportFormat.PNG)
    return QImage(str(path))
