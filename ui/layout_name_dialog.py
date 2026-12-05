"""The dialog asking for the name of a print layout.

It is set up like the dialog QGIS shows for Project > New Print Layout and for
Create in the Layout Manager (``QgisApp::uniqueLayoutTitle`` in the QGIS source).
The panel uses it to create, duplicate and rename a layout.
"""

from qgis.core import QgsProject, QgsStringUtils
from qgis.gui import QgsGui, QgsHelp, QgsNewNameDialog
from qgis.PyQt.QtWidgets import QDialogButtonBox

LAYOUT_TYPE = "print layout"
HINT = f"Enter a unique {LAYOUT_TYPE} title"
HINT_EMPTY_TITLE = "A title will be automatically generated if left empty"
WARNING_NAME_EXISTS = "Title already exists!"
# The page of the QGIS user manual opened by the Help button
HELP_PAGE = "print_composer/overview_composer.html#the-layout-manager"


def window_title(rename=False):
    """Return the dialog's window title.

    QGIS uses title case for dialog titles where its interface guidelines ask for it
    (in English, "Create Print Layout"), and sentence case otherwise.

    Args:
        rename (bool): Whether the dialog is for renaming an existing layout.
    Returns:
        str: The window title.
    """
    verb = "Rename" if rename else "Create"
    title = f"{verb} {LAYOUT_TYPE}"
    if QgsGui.higFlags() & QgsGui.HigFlag.HigDialogTitleIsTitleCase:
        return QgsStringUtils.capitalize(title, QgsStringUtils.Capitalization.TitleCase)
    return title


class LayoutNameDialog(QgsNewNameDialog):
    """Asks for the name of a print layout, with OK, Cancel and Help buttons.

    The name must not be the name of an existing layout: OK is disabled and a warning
    shown while it is. When creating, the name may be left empty (the caller then
    generates one). When renaming, it must not be empty, and the layout's own current
    name is allowed.
    """

    def __init__(self, parent=None, name="", rename=False):
        """Set up the dialog for the current project's layouts.

        Args:
            parent (QWidget, optional): Parent widget.
            name (str, optional): Name filled in when the dialog opens, e.g. a
                suggestion for a copy. Empty by default.
            rename (bool, optional): Whether the dialog is for renaming an existing layout.
        """
        existing = [lyt.name() for lyt in QgsProject.instance().layoutManager().layouts()]
        if rename:
            try:
                existing.remove(name)  # allow the current name when renaming
            except ValueError:
                pass  # not an existing layout's name: nothing to allow
        super().__init__(LAYOUT_TYPE, name, [], existing, parent=parent)

        if rename:
            self.setWindowTitle(window_title(rename=True))
            self.setHintString(HINT)
            self.setAllowEmptyName(False)
        else:
            self.setWindowTitle(window_title())
            self.setHintString(f"{HINT}\n{HINT_EMPTY_TITLE}")
            self.setAllowEmptyName(True)

        self.setConflictingNameWarning(WARNING_NAME_EXISTS)
        self.setOverwriteEnabled(False)

        self.buttonBox().addButton(QDialogButtonBox.StandardButton.Help)
        self.buttonBox().helpRequested.connect(lambda: QgsHelp.openHelp(HELP_PAGE))
