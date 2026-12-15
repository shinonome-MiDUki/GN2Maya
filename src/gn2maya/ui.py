from pathlib import Path

import maya.cmds as cmds
import maya.OpenMayaUI as omui

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, 
    QDialog, QLineEdit, QPushButton, 
    QLabel, QComboBox
)
from PySide6.QtCore import Qt

from shiboken6 import wrapInstance

from gn2maya.mesh import get_mesh_buffers, blender_to_maya
from gn2maya.ui_element import FileDropArea


def get_maya_main_window():
    main_window_ptr = omui.MQtUtil.mainWindow()
    if main_window_ptr is not None:
        return wrapInstance(int(main_window_ptr), QWidget)
    return None


class GN2Maya_ToolWindow(QDialog):
    OBJECT_NAME = "GN2Maya"

    def __init__(self, parent=get_maya_main_window()):
        super().__init__(parent)

        self.setObjectName(self.OBJECT_NAME)
        self.setWindowTitle("My Custom Tool")
        self.resize(300, 150)
        self.setWindowFlags(self.windowFlags() ^ Qt.WindowContextHelpButtonHint)
        self.dialog_lo = QVBoxLayout()

        self._build_select_blend_ui()

        self.setLayout(self.dialog_lo)

    def _clear_dialog_lo(self):
        while self.dialog_lo.count():
            widget = self.dialog_lo.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()

    def _build_select_blend_ui(self):
        self._clear_dialog_lo()

        self.file_area = FileDropArea(parent=self)
        self.dialog_lo.addWidget(self.file_area)

        read_blend_btn = QPushButton("Read")
        read_blend_btn.clicked.connect(self._read_in_blend_file)
        self.dialog_lo.addWidget(read_blend_btn)

    def _build_use_gn_ui(self, using_blend_file: Path):
        self._clear_dialog_lo()

        self.using_blend_file_label = QLabel(f"Using : {str(using_blend_file)}")
        self.dialog_lo.addWidget(self.using_blend_file_label)

        using_gn_lo = QHBoxLayout()
        using_gn_lo.addWidget(QLabel("Using Geometry Nodes graph : "))
        self.usable_gn_combo = QComboBox()
        self.usable_gn_combo.clear()
        self.usable_gn_combo.addItems(self._get_usable_gn())
        using_gn_lo.addWidget(self.usable_gn_combo)
        self.dialog_lo.addLayout(using_gn_lo)

        self.dialog_lo.addSpacing(10)

    def _read_in_blend_file(self):
        using_blend_file = self.file_area.blend_file()
        self._build_use_gn_ui(using_blend_file=using_blend_file)

    def _get_usable_gn(self) -> list[str]:
        return []


def show_ui():
    maya_main = get_maya_main_window()
    if maya_main:
        for widget in maya_main.findChildren(QDialog):
            if widget.objectName() == GN2Maya_ToolWindow.OBJECT_NAME:
                widget.close()
                widget.deleteLater()

    window = GN2Maya_ToolWindow()
    window.show()
    return window


if __name__ == "__main__":
    ui = show_ui()