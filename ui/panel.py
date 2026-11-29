"""The Layout Publisher panel, docked in the QGIS main window.

The panel lists all print layouts of the current QGIS project, has buttons above the
list to open the selected layout, create a new one, duplicate, rename or delete the
selected ones, and publishes the selected layouts: it exports them as PDF, PNG or SVG
into a default export location, showing per-layout progress in a small dialog.

The export folder and format are stored with ``QgsSettings`` so they persist
across sessions and projects.
"""

import os

from qgis.core import Qgis, QgsApplication, QgsLayoutExporter, QgsProject, QgsSettings
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QAction,
    QApplication,
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from qgis.utils import iface

from ..core import layouts
from ..core.export_format import ExportFormat
from .layout_list import LayoutList
from .layout_name_dialog import LayoutNameDialog
from .progress_dialog import PublishProgressDialog
from ..core.publisher import export_layout, export_path
from .status_label import StatusLabel

# The plugin's own icons, for buttons that have no matching QGIS theme icon
ICONS_DIR = os.path.join(os.path.dirname(__file__), "icons")

# Keys under which the export folder and format are stored in QgsSettings
SETTINGS_DIR = "LayoutPublisher/export_dir"
SETTINGS_FORMAT = "LayoutPublisher/export_format"

LEVEL_CRITICAL = Qgis.MessageLevel.Critical

# Status line texts; the {placeholders} are filled in with str.format()
MSG_SELECT_LAYOUT = "Please select at least one layout."
# For actions on a single layout; {action} is the verb, e.g. "rename"
MSG_SELECT_ONE_LAYOUT = "Please select exactly one layout to {action}."
MSG_LAYOUT_NOT_FOUND = "Layout '{name}' not found."
MSG_CREATED = "Created layout '{name}'."
MSG_DUPLICATED = "Duplicated '{original}' as '{name}'."
MSG_DELETED = "Deleted {n_deleted} layout(s)."
# Added on its own line below a delete or publish summary if any layout failed
MSG_ERRORS = "Errors: {errors}"
# Entry in that error list for a layout that no longer exists
ERROR_NOT_FOUND = "'{name}' not found"

# Summary in the status line after publishing; each part goes on its own line
MSG_PUBLISHED = "Published {n_ok} layout(s) as {fmt} to {export_dir}."
MSG_PUBLISH_SKIPPED = "{n_skipped} layout(s) skipped."
# A layout whose export failed: its entry in the error list, and its tooltips in the dialog
ERROR_EXPORT_FAILED = "'{name}': export failed"
TOOLTIP_NOT_FOUND = "Layout not found"
TOOLTIP_EXPORT_FAILED = "Export failed"

# The dialog asking to confirm deleting layouts; {names} is one "• name" line per layout.
# It lists at most MAX_LISTED_NAMES names, then a line saying how many more there are.
TITLE_CONFIRM_DELETE = "Delete Layouts"
MSG_CONFIRM_DELETE = (
    "Do you really want to delete the following layout(s)?\n\n{names}\n\nThis cannot be undone."
)
MSG_MORE_LAYOUTS = "…and {n_more} other layout(s)."
MAX_LISTED_NAMES = 15


def make_group(title):
    """Create a group box with a vertical layout.

    Args:
        title (str): Title shown on the group box.

    Returns:
        tuple[QGroupBox, QVBoxLayout]: The group box and its layout, to add
        widgets to.
    """
    box = QGroupBox(title)
    return box, QVBoxLayout(box)


class LayoutPublisherPanel(QDockWidget):
    """Dockable panel to manage and publish the project's print layouts.

    The panel puts together the toolbar row, the layout list, the Publish
    group and the status line, and carries out the actions on the layouts.
    """

    def __init__(self, parent=None):
        """Build the panel; the layout list connects to the project and fills itself.

        Args:
            parent (QWidget, optional): Parent widget, usually the QGIS
                main window.
        """
        super().__init__("Layout Publisher", parent)
        # QGIS saves the panel's position and visibility under this name. Keep it unchanged
        # (it dates from when the class was called LayoutPublisherDock), or users' panels
        # would go back to the default position after an update.
        self.setObjectName("LayoutPublisherDock")
        self.settings = QgsSettings()
        self._publish_dialog = None  # reference so the dialog isn't garbage-collected

        body = QWidget()
        box_layout = QVBoxLayout(body)
        self._create_user_actions()
        box_layout.addLayout(self._build_toolbar_row())
        # The list must be built before the selection row, which connects to it
        self.layout_list = LayoutList()
        # A double-click selects the item first, so it opens the clicked layout
        self.layout_list.list_widget.itemDoubleClicked.connect(
            lambda _item: self._run_on_selected_layout("open", self.open_layout)
        )
        self.layout_list.list_widget.itemSelectionChanged.connect(self.update_layout_actions_state)
        self.layout_list.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        self.layout_list.list_widget.addActions(
            [self.act_open, self.act_duplicate, self.act_rename, self.act_delete]
        )
        self.layout_list.setToolTip("Double-click a layout to open it in the layout designer")
        box_layout.addWidget(self.layout_list, 1)  # stretch: the list takes the free space

        box_layout.addLayout(self._build_selection_row())
        box_layout.addWidget(self._build_publish_group())
        self.status = StatusLabel()
        box_layout.addWidget(self.status)
        self.setWidget(body)

        self.refresh_dir_display()
        self.update_selection_buttons()

    # ---------- building the panel ----------

    def _create_user_actions(self):
        """Create the actions on the selected layouts: Open, Duplicate, Rename and Delete.

        The toolbar buttons show these actions, so their icon, tooltip and enabled state
        are set here. They start disabled and are enabled to match the selection. Each
        runs its action method with the selected layout name(s).
        """
        self.act_open = QAction(
            QIcon(os.path.join(ICONS_DIR, "open_layout.svg")), "Open layout", self
        )
        self.act_open.setToolTip("Open the selected layout in the layout designer")
        self.act_open.setEnabled(False)
        self.act_open.triggered.connect(
            lambda: self._run_on_selected_layout("open", self.open_layout)
        )

        self.act_duplicate = QAction(
            QgsApplication.getThemeIcon("mActionDuplicateLayout.svg"), "Duplicate layout…", self
        )
        self.act_duplicate.setToolTip("Duplicate the selected layout")
        self.act_duplicate.setEnabled(False)
        self.act_duplicate.triggered.connect(
            lambda: self._run_on_selected_layout("duplicate", self.duplicate_layout)
        )

        self.act_rename = QAction(
            QIcon(os.path.join(ICONS_DIR, "rename_layout.svg")), "Rename layout…", self
        )
        self.act_rename.setToolTip("Rename the selected layout")
        self.act_rename.setEnabled(False)
        self.act_rename.triggered.connect(
            lambda: self._run_on_selected_layout("rename", self.rename_layout)
        )

        self.act_delete = QAction(
            QIcon(os.path.join(ICONS_DIR, "delete_layout.svg")), "Delete layouts…", self
        )
        self.act_delete.setToolTip("Delete the selected layouts")
        self.act_delete.setEnabled(False)
        self.act_delete.triggered.connect(
            lambda: self._run_on_selected_layouts(self.delete_layouts)
        )

    def _build_toolbar_row(self):
        """Create the row of tool buttons above the layout list: Open, New, Duplicate, Rename
        and Delete.

        Returns:
            QHBoxLayout: The row of buttons.
        """
        row = QHBoxLayout()
        buttons = []

        self.btn_open = QToolButton()
        self.btn_open.setDefaultAction(self.act_open)
        buttons.append(self.btn_open)

        self.btn_new = QToolButton()
        self.btn_new.setIcon(QgsApplication.getThemeIcon("mActionNewLayout.svg"))
        self.btn_new.setToolTip("Create a new print layout")
        self.btn_new.clicked.connect(self.new_layout)
        buttons.append(self.btn_new)

        self.btn_duplicate = QToolButton()
        self.btn_duplicate.setDefaultAction(self.act_duplicate)
        buttons.append(self.btn_duplicate)

        self.btn_rename = QToolButton()
        self.btn_rename.setDefaultAction(self.act_rename)
        buttons.append(self.btn_rename)

        self.btn_delete = QToolButton()
        self.btn_delete.setDefaultAction(self.act_delete)
        buttons.append(self.btn_delete)

        for btn in buttons:
            btn.setAutoRaise(True)  # flat until hovered
            row.addWidget(btn)

        row.addStretch()
        return row

    def _build_selection_row(self):
        """Create the All / None buttons below the layout list.

        Returns:
            QHBoxLayout: The row of buttons.
        """
        list_widget = self.layout_list.list_widget
        row = QHBoxLayout()
        self.btn_all = QPushButton("All")
        self.btn_none = QPushButton("None")
        self.btn_all.clicked.connect(list_widget.selectAll)
        self.btn_none.clicked.connect(list_widget.clearSelection)
        self.layout_list.populated.connect(self.update_selection_buttons)

        row.addWidget(self.btn_all)
        row.addWidget(self.btn_none)

        row.addStretch()
        return row

    def _build_publish_group(self):
        """Create the Publish group: format, export location and the Publish button.

        The last used format is restored from the settings, and saved again
        whenever it changes.

        Returns:
            QGroupBox: The group box.
        """
        box, box_layout = make_group("Publish")

        fmt_row = QHBoxLayout()
        fmt_row.addWidget(QLabel("Format:"))
        self.format_combo = QComboBox()
        for fmt in ExportFormat:
            # Show the format's name; keep the ExportFormat itself as the item's data
            self.format_combo.addItem(fmt.value, fmt)
        # Restore the last used format, falling back to PDF if none or an unknown one is saved
        try:
            saved_fmt = ExportFormat(self.settings.value(SETTINGS_FORMAT, ExportFormat.PDF.value))
        except ValueError:
            saved_fmt = ExportFormat.PDF
        self.format_combo.setCurrentIndex(self.format_combo.findText(saved_fmt.value))
        self.format_combo.currentIndexChanged.connect(
            lambda: self.settings.setValue(SETTINGS_FORMAT, self.format_combo.currentData().value)
        )
        fmt_row.addWidget(self.format_combo, 1)
        box_layout.addLayout(fmt_row)

        box_layout.addWidget(QLabel("Export location:"))
        loc_row = QHBoxLayout()
        self.dir_edit = QLineEdit()
        self.dir_edit.setReadOnly(True)  # changed only via the folder dialog
        self.dir_edit.setPlaceholderText("Not set")
        loc_row.addWidget(self.dir_edit, 1)
        self.btn_dir = QPushButton("Set…")
        self.btn_dir.clicked.connect(self.choose_export_dir)
        loc_row.addWidget(self.btn_dir)
        box_layout.addLayout(loc_row)

        btn_publish = QPushButton("Publish")
        btn_publish.clicked.connect(lambda: self._run_on_selected_layouts(self.publish_layouts))
        box_layout.addWidget(btn_publish)
        return box

    def disconnect_signals(self):
        """Disconnect the layout list from the project's signals.

        Called by the plugin before the panel is deleted on unload.
        """
        self.layout_list.disconnect_signals()

    # ---------- layout actions ----------

    def new_layout(self):
        """Ask for a name, then create an empty print layout and open it in the layout designer.

        If the name is left empty, a unique one such as "Layout 1" is generated. The
        new layout is selected in the list. If it can't be created, an error is shown.
        """
        name = self._ask_layout_name()
        if name is None:
            return  # cancelled
        lyt = layouts.create(QgsProject.instance(), name)
        if lyt is None:
            self.show_error(f"Layout '{name}' could not be created.")
            return
        self._show_added_layout(lyt, MSG_CREATED.format(name=lyt.name()))

    def duplicate_layout(self, original_name):
        """Ask for a name, then copy a layout and open the copy in the layout designer.

        The copy has the same items and settings as the original. The name is prefilled
        with "<original name> copy"; if it is left empty, a unique one is generated. The
        copy is selected in the list. If it can't be created, an error is shown.

        Args:
            original_name (str): The name of the layout to copy.
        """
        name = self._ask_layout_name(f"{original_name} copy")
        if name is None:
            return  # cancelled
        original = self._find_layout(original_name)
        if original is None:
            return
        lyt = layouts.duplicate(QgsProject.instance(), original, name)
        if lyt is None:
            self.show_error(f"Layout '{original_name}' could not be duplicated.")
            return
        self._show_added_layout(lyt, MSG_DUPLICATED.format(original=original_name, name=lyt.name()))

    def _ask_layout_name(self, name="", rename=False):
        """Ask for the name of a layout, with the same dialog as QGIS's Layout Manager.

        Names of existing layouts can't be confirmed in the dialog (when renaming, except
        the layout's own current name).

        Args:
            name (str, optional): Name filled in when the dialog opens; when renaming, the
                layout's current name.
            rename (bool, optional): Whether the dialog is for renaming a layout, which
                doesn't allow an empty name.

        Returns:
            str | None: The entered name, which may be empty when creating (the caller then
            generates one), or None if the dialog was cancelled.
        """
        dialog = LayoutNameDialog(self, name=name, rename=rename)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.name()

    def _show_added_layout(self, lyt, message):
        """Select a newly added layout, report it and open it in the layout designer.

        Args:
            lyt (QgsPrintLayout): The layout that was just added to the project.
            message (str): The message for the status line.
        """
        # The manager's layoutAdded signal has already added it to the list
        self.layout_list.select_layout(lyt.name())
        self.status.setText(message)
        iface.openLayoutDesigner(lyt)

    # The actions take layout names, not layout objects, and look each layout up right
    # before using it: a layout can be deleted in QGIS meanwhile, e.g. while a dialog is
    # open or between two exports, and then is reported as not found.

    def _selected_name(self, action):
        """Return the name of the single selected layout, for an action that needs one.

        If not exactly one layout is selected, the status line says so and None is
        returned. The actions are disabled for other selections anyway, so this is a
        safety net, e.g. for direct calls.

        Args:
            action (str): The action's verb for the message, e.g. "rename".

        Returns:
            str | None: The selected layout's name, or None.
        """
        selected = self.layout_list.selected_names()
        if len(selected) != 1:
            self.status.setText(MSG_SELECT_ONE_LAYOUT.format(action=action))
            return None
        return selected[0]

    def _find_layout(self, name):
        """Return the project's layout with the given name, or None after showing an error.

        Args:
            name (str): The layout's name.

        Returns:
            QgsPrintLayout | None: The layout, or None if there is none with that name.
        """
        lyt = layouts.find(QgsProject.instance(), name)
        if lyt is None:
            self.show_error(MSG_LAYOUT_NOT_FOUND.format(name=name))
        return lyt

    def _run_on_selected_layout(self, action, method):
        """Call an action for one layout with the selected layout's name.

        Connected to the actions' signals instead of the action methods themselves,
        because ``triggered`` passes an argument (``checked``) the methods don't take.

        Args:
            action (str): The action's verb for the message, e.g. "rename".
            method (Callable[[str], None]): The action method, called with the name.
        """
        name = self._selected_name(action)
        if name is not None:
            method(name)

    def _run_on_selected_layouts(self, method):
        """Call an action for several layouts with the selected layouts' names.

        If no layout is selected, the status line says so and the action isn't called.

        Args:
            method (Callable[[list[str]], None]): The action method, called with the names.
        """
        names = self.layout_list.selected_names()
        if not names:
            self.status.setText(MSG_SELECT_LAYOUT)
            return
        method(names)

    def open_layout(self, name):
        """Open a layout in the layout designer.

        Run by the Open action and a double-click in the layout list (which selects the
        clicked layout first). If the layout is already open, QGIS brings its designer
        window to the front instead of opening a second one.

        Args:
            name (str): The layout's name.
        """
        lyt = self._find_layout(name)
        if lyt is not None:
            iface.openLayoutDesigner(lyt)

    def delete_layouts(self, names):
        """Delete layouts from the project, after the user confirms.

        A dialog lists the layouts to delete; nothing is deleted unless the user
        clicks Yes. QGIS closes the layout designer of a deleted layout itself. Layouts
        that can't be deleted are listed as errors in the status line.

        Args:
            names (list[str]): The layouts' names.
        """
        if not self._confirm_delete(names):
            return  # cancelled

        project = QgsProject.instance()
        n_deleted = 0
        errors = []
        for name in names:
            lyt = layouts.find(project, name)
            if lyt is None:
                errors.append(ERROR_NOT_FOUND.format(name=name))
                continue
            # The manager's layoutRemoved signal removes it from the list
            if layouts.delete(project, lyt):
                n_deleted += 1
            else:
                errors.append(f"'{name}' could not be deleted")

        msg = MSG_DELETED.format(n_deleted=n_deleted)
        if errors:
            msg += "\n" + MSG_ERRORS.format(errors="; ".join(errors))
        self.status.setText(msg)

    def _confirm_delete(self, names):
        """Ask whether to delete the given layouts, listing their names.

        At most a fixed number of names are listed, so the dialog stays small; the
        rest are counted in a last line.

        Args:
            names (list[str]): Names of the layouts to delete.

        Returns:
            bool: True if the user clicked Yes.
        """
        lines = [f"• {name}" for name in names[:MAX_LISTED_NAMES]]
        n_more = len(names) - MAX_LISTED_NAMES
        if n_more > 0:
            lines.append(MSG_MORE_LAYOUTS.format(n_more=n_more))
        answer = QMessageBox.question(
            self,
            TITLE_CONFIRM_DELETE,
            MSG_CONFIRM_DELETE.format(names="\n".join(lines)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,  # the default button, so Enter doesn't delete
        )
        return answer == QMessageBox.StandardButton.Yes

    def update_selection_buttons(self):
        """Enable the All / None buttons only when the layout list isn't empty.

        Connected to the list's signal that it was filled, and called once when the panel
        is built, because the list is first filled before this connection exists.
        """
        enabled = not self.layout_list.is_empty()
        self.btn_all.setEnabled(enabled)
        self.btn_none.setEnabled(enabled)

    def update_layout_actions_state(self):
        """Enable the buttons that act on the selected layouts, depending on the selection.

        Open, Duplicate and Rename need exactly one selected layout, Delete at least one.
        """
        n_selected = len(self.layout_list.selected_names())
        self.act_open.setEnabled(n_selected == 1)
        self.act_duplicate.setEnabled(n_selected == 1)
        self.act_rename.setEnabled(n_selected == 1)
        self.act_delete.setEnabled(n_selected > 0)

    def rename_layout(self, old_name):
        """Rename a layout, asking for the new name with the layout name dialog.

        The dialog opens with the current name and only accepts a name that is not empty
        and not used by another layout, because layout names are unique in QGIS. If the
        layout can't be renamed, an error is shown.

        Args:
            old_name (str): The layout's current name.
        """
        new_name = self._ask_layout_name(old_name, rename=True)
        if new_name is None:
            return  # cancelled
        new_name = new_name.strip()
        if new_name == old_name:
            return  # unchanged
        lyt = self._find_layout(old_name)
        if lyt is None:
            return

        if not layouts.rename(QgsProject.instance(), lyt, new_name):
            self.show_error(f"Layout '{old_name}' could not be renamed to '{new_name}'.")
            return
        # The manager's layoutRenamed signal has already refreshed the list,
        # but the old name is no longer selected, so select the new one.
        self.layout_list.select_layout(new_name)
        self.status.setText(f"Renamed '{old_name}' to '{new_name}'.")

    # ---------- export location ----------

    def export_dir(self):
        """Return the saved export folder, or an empty string if not set."""
        return str(self.settings.value(SETTINGS_DIR, "") or "")

    def refresh_dir_display(self):
        """Show the saved export folder and label the button "Set…"/"Change…"."""
        path = self.export_dir()
        self.dir_edit.setText(path)
        self.dir_edit.setToolTip(path)
        self.btn_dir.setText("Change…" if path else "Set…")

    def choose_export_dir(self):
        """Let the user pick the export folder and save it in the settings."""
        start = self.export_dir() or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, "Select export location", start)
        if path:
            self.settings.setValue(SETTINGS_DIR, path)
            self.refresh_dir_display()
            self.status.setText("")

    # ---------- messages ----------

    def show_error(self, text):
        """Show an error in the panel's status line and the QGIS message bar.

        Args:
            text (str): The error message.
        """
        self.status.setText(text)
        iface.messageBar().pushMessage("Layout Publisher", text, level=LEVEL_CRITICAL, duration=6)

    # ---------- publish layouts ----------

    def publish_layouts(self, names):
        """Export layouts to the export folder in the selected format.

        Shows an error if no export folder is set (or it no longer exists)
        and nothing is exported. Otherwise a progress dialog is opened and
        each layout is exported as ``<layout name>.<extension>``; existing
        files with the same name are overwritten.

        The user can stop the export in the progress dialog. The layout being
        exported is finished first (the export can't be interrupted), and the
        remaining layouts are skipped. A summary, including any errors and
        skipped layouts, is shown in the status line afterwards.

        Args:
            names (list[str]): The layouts' names, in the order they are exported.
        """
        export_dir = self.export_dir()
        if not export_dir:
            self.show_error("Please set an export location.")
            return
        if not os.path.isdir(export_dir):
            self.show_error(f"Export location does not exist: {export_dir}")
            return

        fmt = self.format_combo.currentData()
        project = QgsProject.instance()
        n_ok = 0
        n_skipped = 0
        errors = []

        dialog = PublishProgressDialog(names, fmt, export_dir, iface.mainWindow())
        self._publish_dialog = dialog  # keep a reference
        dialog.show()
        # Each export blocks the main thread, so let Qt repaint the dialog
        # between layouts to keep the marks and progress bar up to date.
        QApplication.processEvents()

        for name in names:
            if dialog.stop_requested:
                dialog.set_skipped(name)
                n_skipped += 1
                continue

            dialog.set_running(name)
            QApplication.processEvents()

            lyt = layouts.find(project, name)
            if lyt is None:
                errors.append(ERROR_NOT_FOUND.format(name=name))
                dialog.set_failed(name, TOOLTIP_NOT_FOUND)
            else:
                try:
                    result = export_layout(lyt, export_path(export_dir, name, fmt), fmt)
                    if result == QgsLayoutExporter.ExportResult.Success:
                        n_ok += 1
                        dialog.set_done(name)
                    else:
                        errors.append(ERROR_EXPORT_FAILED.format(name=name))
                        dialog.set_failed(name, TOOLTIP_EXPORT_FAILED)
                except Exception as e:
                    # Report the failure but keep going with the other layouts
                    errors.append(f"'{name}': {e}")
                    dialog.set_failed(name, str(e))

            dialog.advance()
            QApplication.processEvents()

        dialog.finish(n_ok, len(errors), n_skipped)

        msg = MSG_PUBLISHED.format(n_ok=n_ok, fmt=fmt.value, export_dir=export_dir)
        if errors:
            msg += "\n" + MSG_ERRORS.format(errors="; ".join(errors))
        if n_skipped:
            msg += "\n" + MSG_PUBLISH_SKIPPED.format(n_skipped=n_skipped)
        self.status.setText(msg)
