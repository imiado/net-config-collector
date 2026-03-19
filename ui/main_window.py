# -*- coding: utf-8 -*-
"""
主窗口：上方 文件配置(2) : 控制面板(1)；中间 采集进度(2) : 实时统计(1)；底部 执行日志(全宽)。
"""
import os
from typing import Optional

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QMessageBox,
    QPlainTextEdit,
    QDialog,
)
from PySide6.QtCore import Qt

from net_config_collector.ui.file_config import FileConfigPanel
from net_config_collector.ui.control_panel import ControlPanel
from net_config_collector.ui.stats_panel import StatsPanel
from net_config_collector.ui.progress_panel import ProgressPanel
from net_config_collector.ui.execution_log import ExecutionLogPanel
from net_config_collector.workers.collect_worker import CollectWorker
from net_config_collector.workers.test_worker import TestConnectionWorker
from net_config_collector.core.spreadsheet import load_devices_and_commands


def _stylesheet() -> str:
    """浅色主题：白/浅灰背景，标题浅蓝下划线，主按钮蓝色。"""
    return """
    QMainWindow { background: #f5f5f7; font-family: "Microsoft YaHei"; }
    QWidget { background: #f5f5f7; color: #1d1d1f; font-family: "Microsoft YaHei"; }
    QFrame#panelFrame {
        background: transparent;
        border: 1px solid #d2d2d7;
        border-radius: 8px;
    }
    QGroupBox#panelGroup {
        background: transparent;
        border: 1px solid #d2d2d7;
        border-radius: 8px;
        margin-top: 8px;
        font-weight: bold;
        font-size: 13px;
        color: #0071e3;
    }
    QGroupBox#panelGroup::title {
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 0 6px;
        background: #f5f5f7;
    }
    QLabel { color: #1d1d1f; }
    QLabel#panelTitle {
        font-weight: bold;
        font-size: 13px;
        color: #0071e3;
        border: none;
        padding-bottom: 4px;
    }
    QWidget#panelTitleWrap {
        background: transparent;
    }
    QLabel#panelTitleAbove {
        font-weight: bold;
        font-size: 13px;
        color: #0071e3;
        background: transparent;
        border: none;
        padding: 0;
    }
    QLabel#panelTitleInBorder {
        font-weight: bold;
        font-size: 13px;
        color: #0071e3;
        background: transparent;
        padding: 0 0 8px 0;
        border: none;
    }
    QLineEdit {
        background: #ffffff;
        border: 1px solid #d2d2d7;
        border-radius: 6px;
        padding: 6px 10px;
        color: #1d1d1f;
        selection-background-color: #0071e3;
        selection-color: #fff;
    }
    QLineEdit:focus { border-color: #0071e3; }
    QPushButton {
        background: #e8e8ed;
        border: none;
        border-radius: 6px;
        padding: 8px 14px;
        color: #1d1d1f;
    }
    QPushButton:hover { background: #d2d2d7; }
    QPushButton:pressed { background: #b8b8bd; }
    QPushButton:disabled { background: #e8e8ed; color: #86868b; }
    QPushButton#btnStart {
        background: #0071e3;
        color: #fff;
    }
    QPushButton#btnStart:hover { background: #0077ed; }
    QPushButton#btnStop {
        background: #86868b;
        color: #fff;
    }
    QPushButton#btnStop:hover { background: #6e6e73; }
    QPushButton#btnTest, QPushButton#btnReport {
        background: #0071e3;
        color: #fff;
    }
    QPushButton#btnTest:hover, QPushButton#btnReport:hover { background: #0077ed; }
    QTextEdit, QPlainTextEdit, QTextBrowser {
        background: #ffffff;
        border: 1px solid #d2d2d7;
        border-radius: 6px;
        padding: 8px;
        color: #1d1d1f;
        font-family: "Microsoft YaHei", "Microsoft YaHei UI";
        font-size: 12px;
    }
    QTableWidget {
        background: #ffffff;
        border: 1px solid #d2d2d7;
        border-radius: 6px;
        gridline-color: #d2d2d7;
        color: #1d1d1f;
    }
    QTableWidget::item { padding: 4px 8px; }
    QHeaderView::section {
        background: #e8e8ed;
        color: #0071e3;
        padding: 6px 8px;
        border: none;
    }
    QTabWidget::pane {
        border: 1px solid #d2d2d7;
        border-radius: 6px;
        background: #ffffff;
        top: -1px;
    }
    QTabBar::tab {
        background: #ffffff;
        color: #1d1d1f;
        padding: 8px 16px;
        margin-right: 2px;
        border: 1px solid #d2d2d7;
        border-bottom: none;
        border-top-left-radius: 6px;
        border-top-right-radius: 6px;
    }
    QTabBar::tab:selected {
        background: #0071e3;
        color: #fff;
        border-color: #0071e3;
    }
    QTabBar::tab:hover:!selected { background: #e8e8ed; }
    QSplitter::handle { background: transparent; width: 2px; height: 2px; }
    """


class LogViewer(QDialog):
    """查看报告弹窗，使用 QPlainTextEdit 展示纯文本日志。"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("查看报告")
        self.setMinimumSize(500, 400)
        layout = QVBoxLayout(self)
        self.edit = QPlainTextEdit()
        self.edit.setReadOnly(True)
        layout.addWidget(self.edit)
        self.setStyleSheet(_stylesheet())

    def set_log_content(self, text: str):
        self.edit.setPlainText(text)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("网络设备配置采集系统 V1.0")
        self.setMinimumSize(1000, 700)
        self.setStyleSheet(_stylesheet())

        self._worker: Optional[CollectWorker] = None
        self._test_worker: Optional[TestConnectionWorker] = None
        self._log_buffer: list = []
        self._last_stats: tuple = (0, 0, 0, 0, 0.0)  # total, success, failed, partial, elapsed

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # 上方：文件配置(2) : 控制面板(1)
        top_split = QSplitter(Qt.Horizontal)
        file_config = FileConfigPanel()
        control = ControlPanel()
        top_split.addWidget(file_config)
        top_split.addWidget(control)
        top_split.setSizes([2 * 400, 1 * 400])
        main_layout.addWidget(top_split)

        # 中间：采集进度(2) : 实时统计(1)，与上方 文件配置:控制面板 宽度对齐
        mid_split = QSplitter(Qt.Horizontal)
        progress_widget = QWidget()
        progress_layout = QVBoxLayout(progress_widget)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        self.progress_panel = ProgressPanel()
        progress_layout.addWidget(self.progress_panel)

        stats_widget = QWidget()
        stats_layout = QVBoxLayout(stats_widget)
        stats_layout.setContentsMargins(0, 0, 0, 0)
        self.stats_panel = StatsPanel()
        stats_layout.addWidget(self.stats_panel)

        mid_split.addWidget(progress_widget)
        mid_split.addWidget(stats_widget)
        mid_split.setSizes([2 * 350, 1 * 350])
        main_layout.addWidget(mid_split)

        # 底部：执行日志（全宽，两标签：错误日志、详细日志）
        self.exec_log_panel = ExecutionLogPanel()
        main_layout.addWidget(self.exec_log_panel)

        self.file_config = file_config
        self.control = control

        control.btn_start.clicked.connect(self._on_start)
        control.btn_stop.clicked.connect(self._on_stop)
        control.btn_test.clicked.connect(self._on_test)
        control.btn_report.clicked.connect(self._on_view_report)

        self._resize_to_screen()

    def _resize_to_screen(self):
        """根据当前屏幕可用区域设置窗口大小并居中。"""
        screen = QApplication.primaryScreen()
        if not screen:
            self.resize(1200, 800)
            return
        geo = screen.availableGeometry()
        w = max(1000, min(int(geo.width() * 0.9), geo.width()))
        h = max(700, min(int(geo.height() * 0.9), geo.height()))
        self.resize(w, h)
        frame = self.frameGeometry()
        frame.moveCenter(geo.center())
        self.move(frame.topLeft())

    def _on_start(self):
        dev_file = self.file_config.get_device_file()
        out_dir = self.file_config.get_output_dir()
        if not dev_file or not os.path.isfile(dev_file):
            QMessageBox.warning(self, "提示", "请先选择有效的设备表格文件。")
            return
        if not out_dir:
            QMessageBox.warning(self, "提示", "请选择输出目录。")
            return
        if not os.path.isdir(out_dir):
            QMessageBox.warning(self, "提示", "输出目录不存在或不是有效目录，请重新选择。")
            return
        if not os.access(out_dir, os.W_OK):
            QMessageBox.warning(self, "提示", "输出目录无写入权限，请选择可写的目录。")
            return
        try:
            devices, commands = load_devices_and_commands(dev_file)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"解析表格失败：{e}")
            return
        if not devices:
            QMessageBox.warning(self, "提示", "表格中未解析到任何设备，请检查列名（IP、主机名、用户名、密码、协议等）。")
            return

        self.control.btn_start.setEnabled(False)
        self.control.btn_stop.setEnabled(True)
        self.control.btn_test.setEnabled(False)
        self.control.btn_report.setEnabled(False)
        self.stats_panel.update_stats(len(devices), 0, 0, 0, 0.0)
        self.exec_log_panel.clear_log()
        self.progress_panel.clear_progress()
        self._log_buffer.clear()

        self._worker = CollectWorker(devices, out_dir, commands=commands or [], parent=self)
        self._worker.progress.connect(self._on_progress)
        self._worker.execution_log.connect(self._on_execution)
        self._worker.command_done.connect(self._on_command_done)
        self._worker.error_log.connect(self._on_error)
        self._worker.stats.connect(self._on_stats)
        self._worker.finished_signal.connect(self._on_finished)
        self._worker.error_occurred.connect(self._on_error_occurred)
        self._worker.start()

    def _on_stop(self):
        if self._worker and self._worker.isRunning():
            self._worker.request_stop()

    def _on_progress(self, cur: int, total: int, ip: str, hostname: str, vendor: str, protocol: str, status: str):
        if self.progress_panel:
            self.progress_panel.set_progress(cur, total, ip, hostname, vendor, protocol, status)

    def _on_execution(self, ip: str, hostname: str, cmd: str):
        self._log_buffer.append(f"[{ip}] {hostname} 执行: {cmd}")
        if self.exec_log_panel:
            self.exec_log_panel.append_detail(ip, hostname, cmd)

    def _on_command_done(self, ip: str, hostname: str, cmd: str, duration_sec: float):
        if self._log_buffer:
            self._log_buffer.pop()
        self._log_buffer.append(f"[{ip}] {hostname} 执行: {cmd} （{duration_sec:.2f}s）")
        if self.exec_log_panel:
            self.exec_log_panel.replace_last_detail_with_duration(ip, hostname, cmd, duration_sec)

    def _on_error(self, target: str, reason: str):
        self._log_buffer.append(f"[{target}] {reason}")
        if self.exec_log_panel:
            self.exec_log_panel.append_error(target, reason)

    def _on_stats(self, total: int, success: int, failed: int, partial: int, elapsed: float):
        self._last_stats = (total, success, failed, partial, elapsed)
        if self.stats_panel:
            self.stats_panel.update_stats(total, success, failed, partial, elapsed)

    def _on_error_occurred(self, message: str):
        QMessageBox.warning(self, "采集异常", f"采集过程中发生错误：\n{message}")

    def _on_finished(self, normal: bool):
        self.control.btn_start.setEnabled(True)
        self.control.btn_stop.setEnabled(False)
        self.control.btn_test.setEnabled(True)
        self.control.btn_report.setEnabled(True)
        total, success, failed, partial, _ = self._last_stats
        summary = f"共 {total} 台，成功 {success} 台，失败 {failed} 台，部分成功 {partial} 台。"
        if normal:
            QMessageBox.information(self, "完成", f"采集已完成。\n{summary}")
        else:
            QMessageBox.information(self, "已停止", f"采集已停止。\n{summary}")

    def _on_test(self):
        dev_file = self.file_config.get_device_file()
        if not dev_file or not os.path.isfile(dev_file):
            QMessageBox.warning(self, "提示", "请先选择设备表格文件。")
            return
        try:
            devices, _ = load_devices_and_commands(dev_file)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"解析表格失败：{e}")
            return
        if not devices:
            QMessageBox.warning(self, "提示", "未解析到任何设备。")
            return
        if self._test_worker and self._test_worker.isRunning():
            QMessageBox.warning(self, "提示", "连接测试正在进行中，请稍候。")
            return

        self.progress_panel.clear_progress()
        self.control.btn_test.setEnabled(False)
        self._test_worker = TestConnectionWorker(devices, parent=self)
        self._test_worker.progress.connect(self._on_progress)
        self._test_worker.finished_signal.connect(self._on_test_finished)
        self._test_worker.start()

    def _on_test_finished(self, total: int, success_count: int, failed_count: int):
        self.control.btn_test.setEnabled(True)
        self._test_worker = None
        QMessageBox.information(
            self,
            "连接测试",
            f"测试完成，共 {total} 台：成功 {success_count} 台，失败 {failed_count} 台。结果已显示在采集进度中。",
        )

    def _on_view_report(self):
        dlg = LogViewer(self)
        dlg.set_log_content("\n".join(self._log_buffer) if self._log_buffer else "（暂无执行日志）")
        dlg.exec()
