# -*- coding: utf-8 -*-
"""
后台连接测试工作线程，通过信号更新 UI，避免主线程阻塞。
"""
from PySide6.QtCore import QThread, Signal

try:
    from net_config_collector.core.collector import connect_to_device, build_id_to_device
    from net_config_collector.core.connector import (
        ConnectorError,
        UnreachableError,
        AuthError,
        RelayNotFoundError,
        RelayTcpForwardError,
    )
except ImportError:
    from ..core.collector import connect_to_device, build_id_to_device
    from ..core.connector import (
        ConnectorError,
        UnreachableError,
        AuthError,
        RelayNotFoundError,
        RelayTcpForwardError,
    )

try:
    from net_config_collector.config.constants import CONNECT_TEST_TIMEOUT
except ImportError:
    CONNECT_TEST_TIMEOUT = 10


class TestConnectionWorker(QThread):
    """对每台设备执行连接测试，在后台线程运行。"""
    # 单台结果: current_index, total, ip, hostname, vendor, protocol, status
    progress = Signal(int, int, str, str, str, str, str)
    # 全部完成: total, success_count, failed_count
    finished_signal = Signal(int, int, int)

    def __init__(self, devices: list, parent=None):
        super().__init__(parent)
        self.devices = devices
        self._stop_requested = False

    def request_stop(self):
        self._stop_requested = True

    def run(self):
        id_to_device = build_id_to_device(self.devices)
        total = len(self.devices)
        success_count = 0
        failed_count = 0

        for idx, dev in enumerate(self.devices):
            if self._stop_requested:
                break
            ip = dev.get("ip", "")
            hostname = dev.get("hostname", ip)
            vendor = dev.get("vendor", "")
            protocol = dev.get("protocol", "ssh")
            self.progress.emit(idx + 1, total, ip, hostname, vendor, protocol, "测试中...")

            conn = None
            relay_conn = None
            status = "连接成功"
            try:
                conn, relay_conn = connect_to_device(
                    dev, id_to_device, CONNECT_TEST_TIMEOUT, CONNECT_TEST_TIMEOUT
                )
                success_count += 1
            except UnreachableError:
                status = "地址不可达"
                failed_count += 1
            except AuthError:
                status = "用户名或密码错误"
                failed_count += 1
            except RelayNotFoundError as e:
                status = str(e)
                failed_count += 1
            except RelayTcpForwardError:
                status = "跳板机不支持 TCP 转发"
                failed_count += 1
            except ConnectorError as e:
                status = str(e).strip() or "连接失败"
                failed_count += 1
            except Exception as e:
                status = str(e).strip() or "连接失败"
                failed_count += 1
            finally:
                if conn:
                    try:
                        conn.disconnect()
                    except (OSError, EOFError):
                        pass
                if relay_conn:
                    try:
                        relay_conn.disconnect()
                    except (OSError, EOFError):
                        pass

            self.progress.emit(idx + 1, total, ip, hostname, vendor, protocol, status)

        self.finished_signal.emit(total, success_count, failed_count)
