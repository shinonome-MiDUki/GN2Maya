import maya.cmds as cmds
import maya.OpenMayaUI as omui

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, 
    QDialog, QLineEdit, QPushButton, 
    QLabel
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

        self.file_area = FileDropArea(parent=self)
        self.dialog_lo.addWidget(self.file_area)

        read_blend_btn = QPushButton("Read")
        read_blend_btn.clicked.connect(self.test)
        self.dialog_lo.addWidget(read_blend_btn)

        self.setLayout(self.dialog_lo)

    def test(self):
        print(self.file_area.blend_file())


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