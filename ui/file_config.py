# -*- coding: utf-8 -*-
"""文件配置：设备文件 + 输出目录，使用 QGroupBox 实现标题在边框上。"""
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QFileDialog,
    QGroupBox,
    QStyle,
)


class FileConfigPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 使用 QGroupBox 实现标题在边框上的效果
        group = QGroupBox("文件配置")
        group.setObjectName("panelGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)
        group_layout.setContentsMargins(12, 16, 12, 12)

        # 设备文件行
        dev_layout = QHBoxLayout()
        dev_layout.addWidget(QLabel("设备文件:"))
        self.device_file_edit = QLineEdit()
        self.device_file_edit.setPlaceholderText("选择 .xlsx 或 .csv 表格...")
        dev_layout.addWidget(self.device_file_edit, 1)
        btn_browse = QPushButton()
        btn_browse.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        btn_browse.setToolTip("浏览...")
        btn_browse.setFixedSize(36, 28)
        btn_browse.clicked.connect(self._browse_device_file)
        dev_layout.addWidget(btn_browse)
        group_layout.addLayout(dev_layout)

        # 输出目录行
        out_layout = QHBoxLayout()
        out_layout.addWidget(QLabel("输出目录:"))
        self.output_dir_edit = QLineEdit()
        self.output_dir_edit.setPlaceholderText("采集结果保存路径...")
        out_layout.addWidget(self.output_dir_edit, 1)
        btn_out = QPushButton()
        btn_out.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        btn_out.setToolTip("浏览...")
        btn_out.setFixedSize(36, 28)
        btn_out.clicked.connect(self._browse_output_dir)
        out_layout.addWidget(btn_out)
        group_layout.addLayout(out_layout)
        
        layout.addWidget(group)

    def _browse_device_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择设备表格",
            "",
            "表格 (*.xlsx *.csv);;所有文件 (*)",
        )
        if path:
            self.device_file_edit.setText(path)

    def _browse_output_dir(self):
        path = QFileDialog.getExistingDirectory(self, "选择输出目录", "")
        if path:
            self.output_dir_edit.setText(path)

    def get_device_file(self) -> str:
        return self.device_file_edit.text().strip()

    def get_output_dir(self) -> str:
        return self.output_dir_edit.text().strip()
