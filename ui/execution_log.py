# -*- coding: utf-8 -*-
"""执行日志区域：使用 QGroupBox 实现标题在边框上，两标签页（错误日志、详细日志）。"""
try:
    from net_config_collector.config.constants import EXECUTION_LOG_MAX_BLOCKS
except ImportError:
    from ..config.constants import EXECUTION_LOG_MAX_BLOCKS

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QTabWidget,
    QGroupBox,
)


class ExecutionLogPanel(QWidget):
    """底部全宽执行日志，含两个标签：错误日志、详细日志。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 使用 QGroupBox 实现标题在边框上的效果
        group = QGroupBox("执行日志")
        group.setObjectName("panelGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)
        group_layout.setContentsMargins(12, 16, 12, 12)

        self.tabs = QTabWidget()
        self.tab_error = QPlainTextEdit()
        self.tab_error.setReadOnly(True)
        self.tab_error.setMaximumBlockCount(EXECUTION_LOG_MAX_BLOCKS)
        self.tab_error.setPlaceholderText("设备连接错误将在此显示（地址不可达 / 用户名或密码错误）")
        self.tabs.addTab(self.tab_error, "错误日志")

        self.tab_detail = QPlainTextEdit()
        self.tab_detail.setReadOnly(True)
        self.tab_detail.setMaximumBlockCount(EXECUTION_LOG_MAX_BLOCKS)
        self.tab_detail.setPlaceholderText("当前登录设备 IP、主机名及正在执行的命令将在此实时显示")
        self.tabs.addTab(self.tab_detail, "详细日志")

        group_layout.addWidget(self.tabs)
        layout.addWidget(group)

    def append_error(self, target: str, reason: str):
        self.tab_error.appendPlainText(f"[{target}] {reason}")

    def append_detail(self, ip: str, hostname: str, command: str):
        self.tab_detail.appendPlainText(f"[{ip}] {hostname} 执行: {command}")
        self.tab_detail.verticalScrollBar().setValue(self.tab_detail.verticalScrollBar().maximum())

    def replace_last_detail_with_duration(self, ip: str, hostname: str, command: str, duration_sec: float):
        """将详细日志最后一行（本条「执行: xxx」）替换为带用时的单行：执行: xxx （60.04s）。若当前无行则追加一行。"""
        text = self.tab_detail.toPlainText()
        lines = text.rstrip().split("\n") if text.strip() else []
        new_line = f"[{ip}] {hostname} 执行: {command} （{duration_sec:.2f}s）"
        if lines:
            lines[-1] = new_line
        else:
            lines = [new_line]
        self.tab_detail.setPlainText("\n".join(lines) + "\n")
        self.tab_detail.verticalScrollBar().setValue(self.tab_detail.verticalScrollBar().maximum())

    def clear_log(self):
        self.tab_error.clear()
        self.tab_detail.clear()
