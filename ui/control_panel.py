# -*- coding: utf-8 -*-
"""控制面板：使用 QGroupBox 实现标题在边框上，按钮横向排列。"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QGroupBox, QStyle


class ControlPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 使用 QGroupBox 实现标题在边框上的效果
        group = QGroupBox("控制面板")
        group.setObjectName("panelGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(10)
        group_layout.setContentsMargins(12, 16, 12, 12)

        # 按钮布局
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(8)

        self.btn_start = QPushButton("开始采集")
        self.btn_start.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.btn_start.setMinimumHeight(36)
        self.btn_start.setObjectName("btnStart")

        self.btn_stop = QPushButton("停止采集")
        self.btn_stop.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_MediaStop))
        self.btn_stop.setMinimumHeight(36)
        self.btn_stop.setEnabled(False)
        self.btn_stop.setObjectName("btnStop")

        self.btn_test = QPushButton("连接测试")
        self.btn_test.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView))
        self.btn_test.setMinimumHeight(36)
        self.btn_test.setObjectName("btnTest")

        self.btn_report = QPushButton("查看报告")
        self.btn_report.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
        self.btn_report.setMinimumHeight(36)
        self.btn_report.setObjectName("btnReport")

        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_stop)
        btn_layout.addWidget(self.btn_test)
        btn_layout.addWidget(self.btn_report)
        btn_layout.addStretch()
        group_layout.addLayout(btn_layout)
        group_layout.addStretch()
        layout.addWidget(group)
