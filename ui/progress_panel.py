# -*- coding: utf-8 -*-
"""采集进度：使用 QGroupBox 实现标题在边框上。"""
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QGroupBox,
)


class ProgressPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 使用 QGroupBox 实现标题在边框上的效果
        group = QGroupBox("采集进度")
        group.setObjectName("panelGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)
        group_layout.setContentsMargins(12, 16, 12, 12)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["IP地址", "主机名", "厂商", "协议", "状态", "进度"])
        header = self.table.horizontalHeader()
        # 前五列拉伸填满空间，进度列固定较短
        for col in range(5):
            header.setSectionResizeMode(col, QHeaderView.Stretch)
        self.table.setColumnWidth(5, 68)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        group_layout.addWidget(self.table)
        layout.addWidget(group)

    def set_progress(
        self,
        current: int,
        total: int,
        ip: str,
        hostname: str,
        vendor: str,
        protocol: str,
        status: str,
    ):
        row = current - 1
        while self.table.rowCount() <= row:
            self.table.insertRow(self.table.rowCount())
        progress_text = f"{current}/{total}"
        self.table.setItem(row, 0, QTableWidgetItem(ip))
        self.table.setItem(row, 1, QTableWidgetItem(hostname))
        self.table.setItem(row, 2, QTableWidgetItem(vendor))
        self.table.setItem(row, 3, QTableWidgetItem(protocol))
        self.table.setItem(row, 4, QTableWidgetItem(status))
        self.table.setItem(row, 5, QTableWidgetItem(progress_text))
        self.table.scrollToBottom()

    def clear_progress(self):
        self.table.setRowCount(0)
