from pathlib import Path
from typing import Literal, Any
from functools import partial

import maya.cmds as cmds
import maya.OpenMayaUI as omui

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, 
    QDialog, QLineEdit, QPushButton, 
    QLabel, QComboBox
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QDoubleValidator

from shiboken6 import wrapInstance

from gn2maya.blend_read import BlenderOperator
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
        self.blender_operator = BlenderOperator()
        self.obj_name = None
        self.gn_name = None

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

        using_obj_lo = QHBoxLayout()
        using_obj_lo.addWidget(QLabel("Using Blender object : "))
        self.usable_obj_combo = QComboBox()
        self.usable_obj_combo.clear()
        self.usable_obj_combo.addItems([""] + self._get_usable_obj())
        self.usable_obj_combo.setCurrentText("")
        self.usable_obj_combo.currentTextChanged.connect(self._set_using_obj)
        using_obj_lo.addWidget(self.usable_obj_combo)
        self.dialog_lo.addLayout(using_obj_lo)

        self.dialog_lo.addSpacing(10)

    def _make_gn_select_ui(self) -> QVBoxLayout:
        gn_select_lo = QVBoxLayout()
        gn_select_sublo = QHBoxLayout()
        gn_select_sublo.addWidget(QLabel("Using Geometry Nodes graph : "))
        self.usable_gn_combo = QComboBox()
        self.usable_gn_combo.clear()
        self.usable_gn_combo.addItems([""] + self._get_usable_gn())
        self.usable_gn_combo.setCurrentText("")
        self.usable_gn_combo.currentTextChanged.connect(self._set_using_gn)
        gn_select_sublo.addWidget(self.usable_gn_combo)
        gn_select_lo.addLayout(gn_select_sublo)

        return gn_select_lo

    def _make_gn_wrangle_ui(self) -> QVBoxLayout:
        gn_wrangle_lo = QVBoxLayout()
        params = self._get_configed_params()
        for param_name, param_info in params.items():
            node_name = str(param_info["node"])
            param_idx = int(param_info["input_idx"])
            val_idx = int(param_info["val_idx"])

            param_lo = QHBoxLayout()
            param_lo.addWidget(QLabel(f"{param_name} : "))
            param_val_input = QLineEdit(
                str(self.blender_operator.get_node_val(
                    node_name=node_name,
                    param_idx=param_idx
                ))
            )
            param_val_input.setValidator(QDoubleValidator())
            param_val_input.editingFinished.connect(
                partial(self.modify_node, node_name, param_idx, val_idx, param_val_input)
            )
            self.modify_node(
                node_name=node_name, param_idx=param_idx, val_idx=val_idx,
                input_space=param_val_input
            )
            param_lo.addWidget(param_val_input)
            gn_wrangle_lo.addLayout(param_lo)

        gn_wrangle_lo.addStretch()
        save_btn = QPushButton("Save in Blender")
        save_btn.clicked.connect(self.blender_operator.save_blend)
        gn_wrangle_lo.addWidget(save_btn)

        return gn_wrangle_lo

    def modify_node(self, node_name: str, param_idx: int, val_idx: int, input_space: QLineEdit):
        new_val = input_space.text()
        if not new_val:
            return
        self.blender_operator.modify_node(
            node_name=node_name,
            param_idx=param_idx,
            val_idx=val_idx,
            val=new_val
        )

    def _set_using_obj(self):
        obj_name = self.usable_obj_combo.currentText().strip()
        if not obj_name:
            return
        self.obj_name =obj_name
        self.blender_operator.set_object(obj_name=self.obj_name)
        self.gn_select_lo = self._make_gn_select_ui()
        self.dialog_lo.addLayout(self.gn_select_lo)

    def _set_using_gn(self):
        gn_name = self.usable_gn_combo.currentText().strip()
        if not gn_name:
            return
        self.gn_name = gn_name
        self.blender_operator.set_gn(gn_name=self.gn_name)
        self.gn_wrangle_lo = self._make_gn_wrangle_ui()
        self.dialog_lo.addLayout(self.gn_wrangle_lo)

    def _read_in_blend_file(self):
        using_blend_file = self.file_area.blend_file()
        self.blender_operator.load_blend(blend_file_path=using_blend_file)
        self._build_use_gn_ui(using_blend_file=using_blend_file)

    def _get_usable_obj(self) -> list[str]:
        return self.blender_operator.get_gn2maya_objlist()

    def _get_usable_gn(self) -> list[str]:
        if self.obj_name is None:
            return
        return self.blender_operator.get_gn2maya_gnlist(obj_name=self.obj_name)

    def _get_configed_params(self) -> dict[str, dict[Literal["node", "input_idx", "val_idx"], Any]]:
        if self.obj_name is None or self.gn_name is None:
            return
        return self.blender_operator.get_gn2maya_params(
            obj_name=self.obj_name,
            gn_name=self.gn_name
        )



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