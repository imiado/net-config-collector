# -*- coding: utf-8 -*-
"""实时统计：使用 QGroupBox 实现标题在边框上。"""
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox


def _format_elapsed(seconds: float) -> str:
    """格式化为 HH:MM:SS。"""
    s = int(round(seconds))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class StatsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 使用 QGroupBox 实现标题在边框上的效果
        group = QGroupBox("实时统计")
        group.setObjectName("panelGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)
        group_layout.setContentsMargins(12, 16, 12, 12)

        self.label_total = QLabel("总设备数: 0")
        self.label_success = QLabel("成功: 0")
        self.label_failed = QLabel("失败: 0")
        self.label_partial = QLabel("部分成功: 0")
        self.label_time = QLabel("耗时: 00:00:00")

        for w in (self.label_total, self.label_success, self.label_failed, self.label_partial, self.label_time):
            w.setWordWrap(True)
            group_layout.addWidget(w)

        group_layout.addStretch()
        layout.addWidget(group)

    def update_stats(self, total: int, success: int, failed: int, partial: int, elapsed: float):
        self.label_total.setText(f"总设备数: {total}")
        self.label_success.setText(f"成功: {success}")
        self.label_failed.setText(f"失败: {failed}")
        self.label_partial.setText(f"部分成功: {partial}")
        self.label_time.setText(f"耗时: {_format_elapsed(elapsed)}")
