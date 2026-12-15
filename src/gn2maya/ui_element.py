from pathlib import Path
from typing import Optional

import maya.cmds as cmds
import maya.OpenMayaUI as omui

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, 
    QDialog, QLineEdit, QPushButton, 
    QLabel, QFileDialog, 
)
from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QDragEnterEvent, QDropEvent, QDragLeaveEvent
)

from shiboken6 import wrapInstance

from gn2maya.mesh import get_mesh_buffers, blender_to_maya

class FileDropArea(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        area_lo = QVBoxLayout()

        area_label = QLabel("Blender file : ")
        area_lo.addWidget(area_label)

        blend_file_lo = QHBoxLayout()
        self.file_name_input = QLineEdit("")
        self.file_name_input.setPlaceholderText("Path to a .blend file ...")
        self.file_name_input.setToolTip(
            "Input a path to a Blender file, in which the wanted geometry nodes contains"
        )
        self.file_name_input.setStyleSheet("background: #2b2b2b")
        self.file_name_input.editingFinished.connect(self._finish_edit_filename)
        blend_file_lo.addWidget(self.file_name_input)

        browse_btn = QPushButton("Browse")
        browse_btn.setMaximumWidth(60)
        browse_btn.clicked.connect(self._browse_blend_file)
        blend_file_lo.addWidget(browse_btn)
        area_lo.addLayout(blend_file_lo)
        area_lo.addStretch()

        self.setAcceptDrops(True)
        
        self.setLayout(area_lo)

    def _browse_blend_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            None,
            "Open a .blend file",
            "",
            "Blender file (*.blend)",
        )
        if file_path:
            self.file_name_input.setText(file_path)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            url = event.mimeData().urls()[0]
            local_path = url.toLocalFile()
            if local_path and Path(local_path).exists and Path(local_path).suffix == ".blend":
                self.file_name_input.setText(local_path)
            else:
                self.file_name_input.setText("Not a .blend file")
                self.file_name_input.setStyleSheet("background: #c7504e")
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.file_name_input.setText("")
        self.file_name_input.setStyleSheet("background: #2b2b2b")
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        url = event.mimeData().urls()[0]
        local_path = url.toLocalFile()
        if local_path and Path(local_path).suffix == ".blend":
            self.file_name_input.setText(local_path)
        else:
            self.file_name_input.setText("")
            self.file_name_input.setStyleSheet("background: #2b2b2b")
        event.acceptProposedAction()

    def _finish_edit_filename(self):
        if self.file_name_input.text() and not self.blend_file():
            self.file_name_input.setStyleSheet("background: #c7504e")
        else:
            self.file_name_input.setStyleSheet("background: #2b2b2b")

    def blend_file(self) -> Optional[Path]:
        blend_file = self.file_name_input.text().strip()
        if not blend_file:
            return None
        blend_file = Path(blend_file)
        if not blend_file.exists() or blend_file.suffix != ".blend":
            return None
        return blend_file
