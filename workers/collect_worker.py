# -*- coding: utf-8 -*-
"""
后台采集工作线程，通过信号更新 UI。
"""
from PySide6.QtCore import QThread, Signal


class CollectWorker(QThread):
    # 采集进度: current, total, ip, hostname, vendor, protocol, status
    progress = Signal(int, int, str, str, str, str, str)
    # 执行日志: ip, hostname, command
    execution_log = Signal(str, str, str)
    # 单条命令执行完毕: ip, hostname, command, duration_sec（用于详细日志显示用时）
    command_done = Signal(str, str, str, float)
    # 错误日志: target (ip/hostname), reason
    error_log = Signal(str, str)
    # 实时统计: total, success, failed, partial_success, elapsed_seconds
    stats = Signal(int, int, int, int, float)
    # 结束
    finished_signal = Signal(bool)  # True=正常结束, False=被停止
    # 线程内发生异常时上报错误信息，便于 UI 展示
    error_occurred = Signal(str)

    def __init__(self, devices: list, output_dir: str, commands: list = None, simulation: bool = False, parent=None):
        super().__init__(parent)
        self.devices = devices
        self.output_dir = output_dir
        self.commands = commands if commands is not None else []
        self.simulation = simulation
        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def run(self):
        try:
            from net_config_collector.core.collector import run_collection
        except ImportError:
            from ..core.collector import run_collection

        def on_progress(cur, total, ip, hostname, vendor, protocol, status):
            self.progress.emit(cur, total, ip, hostname, vendor, protocol, status)

        def on_execution(ip, hostname, cmd):
            self.execution_log.emit(ip, hostname, cmd)

        def on_command_done(ip, hostname, cmd, duration_sec):
            self.command_done.emit(ip, hostname, cmd, duration_sec)

        def on_error(target, reason):
            self.error_log.emit(target, reason)

        def on_stats(total, success, failed, partial, elapsed):
            self.stats.emit(total, success, failed, partial, elapsed)

        def stop_flag():
            return self._stop_requested

        try:
            run_collection(
                self.devices,
                self.output_dir,
                commands=self.commands,
                on_progress=on_progress,
                on_execution=on_execution,
                on_command_done=on_command_done,
                on_error=on_error,
                on_stats=on_stats,
                stop_flag=stop_flag,
                simulation=self.simulation,
            )
            self.finished_signal.emit(not self._stop_requested)
        except Exception as e:
            self.error_occurred.emit(str(e))
            self.finished_signal.emit(False)
