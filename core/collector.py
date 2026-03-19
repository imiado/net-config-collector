# -*- coding: utf-8 -*-
"""
采集流程：按设备顺序连接、使用输入表格中的命令列表执行，保存到 IP+hostname 目录下，每命令一个 .txt。
"""
import csv
import logging
import re
import time
from pathlib import Path
from typing import List, Callable, Optional, Tuple

try:
    from net_config_collector.config.types import DeviceRow
except ImportError:
    from ..config.types import DeviceRow

from .connector import (
    DeviceConnector,
    ConnectorError,
    UnreachableError,
    AuthError,
    RelayNotFoundError,
    RelayTcpForwardError,
)

logger = logging.getLogger(__name__)

try:
    from paramiko.ssh_exception import ChannelException as ParamikoChannelException
except ImportError:
    ParamikoChannelException = type("ChannelException", (Exception,), {})

try:
    from net_config_collector.config.commands import DEFAULT_COMMANDS
    from net_config_collector.config.constants import (
        DEFAULT_CONNECT_TIMEOUT,
        DEFAULT_COMMAND_TIMEOUT,
        COMMAND_INTERVAL_SEC,
        SSH_PORT,
        TELNET_PORT,
        STATUS_DONE,
        STATUS_FAILED,
        STATUS_PARTIAL,
        STATUS_PENDING,
        PATH_COMPONENT_MAX_LEN,
    )
except ImportError:
    from ..config.commands import DEFAULT_COMMANDS
    from ..config.constants import (
        DEFAULT_CONNECT_TIMEOUT,
        DEFAULT_COMMAND_TIMEOUT,
        COMMAND_INTERVAL_SEC,
        SSH_PORT,
        TELNET_PORT,
        STATUS_DONE,
        STATUS_FAILED,
        STATUS_PARTIAL,
        STATUS_PENDING,
        PATH_COMPONENT_MAX_LEN,
    )

# 路径非法字符正则，模块级编译避免重复编译
_INVALID_PATH_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _sanitize_path_component(
    name: str,
    max_len: int = PATH_COMPONENT_MAX_LEN,
    file_default: str = "cmd",
) -> str:
    """将字符串转为合法路径成分（目录名或文件名），非法字符替换为下划线。"""
    s = _INVALID_PATH_CHARS.sub("_", (name or "").strip())
    s = s.strip(".") or file_default
    if len(s) > max_len:
        s = s[:max_len]
    return s or file_default


def _strip_command_echo(out: str, command: str) -> str:
    """若输出首行为设备回显的命令，则去掉该行，不在 txt 中保留。"""
    if not out or not command:
        return out
    lines = out.splitlines()
    if not lines:
        return out
    if lines[0].strip() == command.strip():
        rest = "\n".join(lines[1:])
        return rest + ("\n" if out.endswith("\n") else "")
    return out


# 设备表导出列顺序（与表格一致），最后一列为状态
_DEVICE_EXPORT_KEYS = [
    "id", "relay_id", "ip", "protocol", "vendor", "username", "password",
    "enable_password", "port", "hostname",
]


def _handle_command_failure(
    device_dir: Path,
    cmd: str,
    reason: str,
    t0: float,
    on_command_done: Optional[Callable[[str, str, str, float], None]],
    ip: str,
    hostname: str,
) -> None:
    """处理命令执行失败的通用逻辑：记录用时、写入错误文件。"""
    try:
        duration = time.time() - t0
        if on_command_done:
            on_command_done(ip, hostname, cmd, duration)
    except (TypeError, ValueError) as e:
        logger.debug("记录命令用时失败: %s", e)
    try:
        fname = _sanitize_path_component(cmd, file_default="cmd") + ".txt"
        (device_dir / fname).write_text(
            f"[执行失败] {reason}\n命令: {cmd}",
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, IOError) as e:
        logger.warning("写入命令失败记录失败: %s", e)


def build_id_to_device(devices: List[DeviceRow]) -> dict:
    """从设备列表构建 id -> 设备 映射，用于跳板查找；同 id 取首次出现。"""
    result = {}
    for dev in devices:
        i = dev.get("id")
        if i is not None and i not in result:
            result[i] = dev
    return result


def connect_to_device(
    dev: DeviceRow,
    id_to_device: dict,
    timeout: int = DEFAULT_CONNECT_TIMEOUT,
    command_timeout: int = DEFAULT_COMMAND_TIMEOUT,
) -> Tuple[DeviceConnector, Optional[DeviceConnector]]:
    """
    建立到单台设备的连接（直连或经跳板）。
    返回 (主连接器, 跳板连接器或None)。失败时抛出 UnreachableError / AuthError / ConnectorError。
    """
    ip = dev.get("ip", "")
    hostname = dev.get("hostname", ip)
    protocol = dev.get("protocol", "ssh")
    port = dev.get("port", SSH_PORT if protocol == "ssh" else TELNET_PORT)
    relay_id = dev.get("relay_id")
    relay_connector = None
    sock = None

    if relay_id is not None and relay_id != dev.get("id") and protocol == "ssh":
        relay_dev = id_to_device.get(relay_id)
        if not relay_dev or not relay_dev.get("ip"):
            raise RelayNotFoundError(f"中转设备 id={relay_id} 未找到或无效")
        relay_connector = DeviceConnector(
            ip=relay_dev["ip"],
            port=relay_dev.get("port", SSH_PORT),
            username=relay_dev.get("username", ""),
            password=relay_dev.get("password", ""),
            protocol="ssh",
            timeout=timeout,
            command_timeout=command_timeout,
            enable_password=relay_dev.get("enable_password", "") or "",
        )
        relay_connector.connect()
        try:
            sock = relay_connector._client.get_transport().open_channel(
                "direct-tcpip", (str(ip), int(port)), ("", 0)
            )
        except ParamikoChannelException:
            relay_connector.disconnect()
            raise RelayTcpForwardError("跳板机不支持 TCP 转发")

    connector = DeviceConnector(
        ip=ip,
        port=port,
        username=dev.get("username", ""),
        password=dev.get("password", ""),
        protocol=protocol,
        timeout=timeout,
        command_timeout=command_timeout,
        enable_password=dev.get("enable_password", "") or "",
        sock=sock,
    )
    connector.connect()
    return (connector, relay_connector)


def _write_device_status_csv(base_dir: Path, devices: List[DeviceRow], device_results: List[tuple]) -> None:
    """将设备列表及状态写入父文件夹下的 设备列表_状态.csv；与输入表格顺序一致，未处理的设备状态为「未执行」。"""
    path = base_dir / "设备列表_状态.csv"
    headers = _DEVICE_EXPORT_KEYS + ["状态"]
    try:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for idx, dev in enumerate(devices):
                status = device_results[idx][1] if idx < len(device_results) else STATUS_PENDING
                row = [str(dev.get(k, "")) for k in _DEVICE_EXPORT_KEYS]
                row.append(status)
                writer.writerow(row)
    except Exception as e:
        logger.info("写入设备列表_状态.csv 失败: %s", e)


def _run_simulation(
    devices: List[DeviceRow],
    output_dir: str,
    total: int,
    start_time: float,
    on_progress: Optional[Callable[[int, int, str, str, str, str, str], None]],
    on_execution: Optional[Callable[[str, str, str], None]],
    on_command_done: Optional[Callable[[str, str, str, float], None]],
    on_stats: Optional[Callable[[int, int, int, int, float], None]],
    stop_flag: Optional[Callable[[], bool]],
    commands: Optional[List[str]] = None,
) -> None:
    """模拟采集：不连接设备，仅为每台设备按表格中的命令列表生成占位输出文件，用于测试。"""
    def should_stop():
        return stop_flag is not None and stop_flag()

    commands_list = commands if (commands is not None and len(commands) > 0) else DEFAULT_COMMANDS.copy()

    base_dir = Path(output_dir) / f"采集结果_{time.strftime('%Y%m%d_%H%M%S')}"
    base_dir.mkdir(parents=True, exist_ok=True)
    execution_log_lines: List[str] = []
    device_results: List[tuple] = []

    for idx, dev in enumerate(devices):
        if should_stop():
            break
        ip = dev.get("ip", "")
        hostname = dev.get("hostname", ip)
        vendor = dev.get("vendor", "")
        protocol = dev.get("protocol", "ssh")
        if on_progress:
            on_progress(idx + 1, total, ip, hostname, vendor, protocol, "模拟采集中...")
        folder_name = _sanitize_path_component(f"{ip}_{hostname}", file_default="device")
        device_dir = base_dir / folder_name
        device_dir.mkdir(parents=True, exist_ok=True)
        for cmd in commands_list:
            if should_stop():
                break
            if on_execution:
                on_execution(ip, hostname, cmd)
            fname = _sanitize_path_component(cmd, file_default="cmd") + ".txt"
            content = f"[模拟输出 - 未连接设备]\n厂商: {vendor or '未指定'}\n命令: {cmd}\n"
            (device_dir / fname).write_text(content, encoding="utf-8", errors="replace")
            execution_log_lines.append(f"[{ip}] {hostname} 执行: {cmd} （0.00s）")
            if on_command_done:
                on_command_done(ip, hostname, cmd, 0.0)
        device_results.append((dev, STATUS_DONE))
        if on_progress:
            on_progress(idx + 1, total, ip, hostname, vendor, protocol, "完成（模拟）")
        if on_stats:
            on_stats(total, idx + 1, 0, 0, time.time() - start_time)

    try:
        (base_dir / "执行日志.txt").write_text(
            "\n".join(execution_log_lines),
            encoding="utf-8",
            errors="replace",
        )
    except Exception as e:
        logger.info("模拟模式写入执行日志.txt 失败: %s", e)
    _write_device_status_csv(base_dir, devices, device_results)


def run_collection(
    devices: List[DeviceRow],
    output_dir: str,
    *,
    commands: Optional[List[str]] = None,
    on_progress: Optional[Callable[[int, int, str, str, str, str, str], None]] = None,
    on_execution: Optional[Callable[[str, str, str], None]] = None,
    on_command_done: Optional[Callable[[str, str, str, float], None]] = None,
    on_error: Optional[Callable[[str, str], None]] = None,
    on_stats: Optional[Callable[[int, int, int, int, float], None]] = None,
    stop_flag: Optional[Callable[[], bool]] = None,
    simulation: bool = False,
) -> None:
    """
    执行采集。每台设备使用输入表格工作簿中的命令列表（设备表“命令”列或第二张命令表）；若表格未配置命令则使用 DEFAULT_COMMANDS。
    commands: 来自 load_devices_and_commands 的第二个返回值，为 None 或空时使用默认命令。
    on_progress: (current_index, total, ip, hostname, vendor, protocol, status)
    on_execution: (ip, hostname, command) 命令开始执行时调用
    on_command_done: (ip, hostname, command, duration_sec) 命令执行完毕时调用，用于记录用时
    on_error: (ip_or_host, reason)  reason 为「地址不可达」或「用户名或密码错误」
    on_stats: (total, success, failed, partial_success, elapsed_seconds)
    stop_flag: 可调用对象，返回 True 时停止采集。
    simulation: 为 True 时不实际连接设备，仅生成模拟输出文件。
    """
    total = len(devices)
    success_count = 0
    failed_count = 0
    partial_count = 0
    start_time = time.time()

    def should_stop():
        return stop_flag is not None and stop_flag()

    if simulation:
        _run_simulation(
            devices=devices,
            output_dir=output_dir,
            total=total,
            start_time=start_time,
            on_progress=on_progress,
            on_execution=on_execution,
            on_command_done=on_command_done,
            on_stats=on_stats,
            stop_flag=stop_flag,
            commands=commands,
        )
        if on_stats:
            on_stats(total, total, 0, 0, time.time() - start_time)
        return

    id_to_device = build_id_to_device(devices)

    # 本批次所有设备文件夹统一放入一个带时间戳的父文件夹
    base_dir = Path(output_dir) / f"采集结果_{time.strftime('%Y%m%d_%H%M%S')}"
    base_dir.mkdir(parents=True, exist_ok=True)
    execution_log_lines: List[str] = []
    device_results: List[tuple] = []  # (dev, status_str)

    for idx, dev in enumerate(devices):
        if should_stop():
            break

        ip = dev.get("ip", "")
        hostname = dev.get("hostname", ip)
        vendor = dev.get("vendor", "")
        protocol = dev.get("protocol", "ssh")
        port = dev.get("port", SSH_PORT if protocol == "ssh" else TELNET_PORT)
        relay_id = dev.get("relay_id")  # 有值时：先连表中 id=relay_id 的那台设备，再经其连本行目标（仅 SSH）

        def report_status(status: str):
            if on_progress:
                on_progress(idx + 1, total, ip, hostname, vendor, protocol, status)

        report_status("连接中...")
        connector = None
        relay_connector = None
        try:
            connector, relay_connector = connect_to_device(
                dev, id_to_device, DEFAULT_CONNECT_TIMEOUT, DEFAULT_COMMAND_TIMEOUT
            )
        except UnreachableError:
            failed_count += 1
            if on_error:
                on_error(ip or hostname, "地址不可达")
            execution_log_lines.append(f"[{ip or hostname}] 地址不可达")
            device_results.append((dev, STATUS_FAILED))
            report_status("失败: 地址不可达")
            continue
        except AuthError:
            failed_count += 1
            if on_error:
                on_error(ip or hostname, "用户名或密码错误")
            execution_log_lines.append(f"[{ip or hostname}] 用户名或密码错误")
            device_results.append((dev, STATUS_FAILED))
            report_status("失败: 用户名或密码错误")
            continue
        except RelayNotFoundError as e:
            failed_count += 1
            msg = str(e)
            if on_error:
                on_error(ip or hostname, msg)
            execution_log_lines.append(f"[{ip or hostname}] {msg}")
            report_status(f"失败: {msg}")
            device_results.append((dev, STATUS_FAILED))
            continue
        except RelayTcpForwardError:
            failed_count += 1
            if on_error:
                on_error(ip or hostname, "跳板机不支持 TCP 转发（direct-tcpip）")
            execution_log_lines.append(f"[{ip or hostname}] 跳板机不支持 TCP 转发")
            report_status("失败: 跳板机不支持 TCP 转发")
            device_results.append((dev, STATUS_FAILED))
            continue
        except ConnectorError as e:
            failed_count += 1
            msg = str(e)
            if on_error:
                on_error(ip or hostname, msg)
            execution_log_lines.append(f"[{ip or hostname}] {msg}")
            report_status(f"失败: {msg}")
            device_results.append((dev, STATUS_FAILED))
            continue
        except Exception:
            raise

        report_status("采集中...")
        try:
            commands_list = commands if (commands is not None and len(commands) > 0) else DEFAULT_COMMANDS.copy()
            folder_name = _sanitize_path_component(f"{ip}_{hostname}", file_default="device")
            device_dir = base_dir / folder_name
            device_dir.mkdir(parents=True, exist_ok=True)

            cmd_ok = 0
            for cmd in commands_list:
                if should_stop():
                    break
                t0 = time.time()
                try:
                    if on_execution:
                        on_execution(ip, hostname, cmd)
                    out = connector.execute_command(cmd, stop_check=stop_flag)
                    out = _strip_command_echo(out, cmd)
                    fname = _sanitize_path_component(cmd, file_default="cmd") + ".txt"
                    out_path = device_dir / fname
                    out_path.write_text(out, encoding="utf-8", errors="replace")
                    cmd_ok += 1
                    duration = time.time() - t0
                    if on_command_done:
                        on_command_done(ip, hostname, cmd, duration)
                    execution_log_lines.append(f"[{ip}] {hostname} 执行: {cmd} （{duration:.2f}s）")
                except ConnectionError as e:
                    # SSH 连接断开
                    reason = str(e).strip() or "SSH 连接断开"
                    if on_error:
                        on_error(ip or hostname, f"命令执行失败: {cmd}（{reason}）")
                    execution_log_lines.append(f"[{ip or hostname}] 命令执行失败: {cmd}（{reason}）")
                    _handle_command_failure(device_dir, cmd, reason, t0, on_command_done, ip, hostname)
                    # SSH 会话失活时，直接结束该设备采集
                    report_status("失败: SSH 会话失活")
                    break
                except (OSError, IOError) as e:
                    # 网络或文件IO错误
                    reason = f"IO错误: {str(e).strip() or '连接中断'}"
                    if on_error:
                        on_error(ip or hostname, f"命令执行失败: {cmd}（{reason}）")
                    execution_log_lines.append(f"[{ip or hostname}] 命令执行失败: {cmd}（{reason}）")
                    _handle_command_failure(device_dir, cmd, reason, t0, on_command_done, ip, hostname)
                    # SSH 会话失活时，直接结束该设备采集
                    if "session not active" in reason.lower():
                        report_status("失败: SSH 会话失活")
                        break
                except TimeoutError as e:
                    reason = f"超时: {str(e).strip() or '命令执行超时'}"
                    if on_error:
                        on_error(ip or hostname, f"命令执行失败: {cmd}（{reason}）")
                    execution_log_lines.append(f"[{ip or hostname}] 命令执行失败: {cmd}（{reason}）")
                    _handle_command_failure(device_dir, cmd, reason, t0, on_command_done, ip, hostname)
                except Exception as e:
                    # 其他未预期的错误
                    reason = str(e).strip() or "未知错误"
                    logger.warning("命令执行未预期异常: %s", e, exc_info=True)
                    if on_error:
                        on_error(ip or hostname, f"命令执行失败: {cmd}（{reason}）")
                    execution_log_lines.append(f"[{ip or hostname}] 命令执行失败: {cmd}（{reason}）")
                    _handle_command_failure(device_dir, cmd, reason, t0, on_command_done, ip, hostname)
                    # SSH 会话失活时，直接结束该设备采集
                    if "session not active" in reason.lower():
                        report_status("失败: SSH 会话失活")
                        break
                if should_stop():
                    break
                # 每条命令执行完后稍作间隔，避免下条命令在设备尚未回显完成时发送
                time.sleep(COMMAND_INTERVAL_SEC)

            if cmd_ok == len(commands_list):
                success_count += 1
                device_results.append((dev, STATUS_DONE))
            elif cmd_ok > 0:
                partial_count += 1
                device_results.append((dev, STATUS_PARTIAL))
            else:
                partial_count += 1
                device_results.append((dev, STATUS_PARTIAL))
            report_status("完成")
        except Exception as e:
            if on_error:
                on_error(ip or hostname, f"采集中异常: {e}")
            execution_log_lines.append(f"[{ip or hostname}] 采集中异常: {e}")
            device_results.append((dev, STATUS_PARTIAL))
            report_status("失败")
            partial_count += 1
        finally:
            if connector:
                try:
                    connector.disconnect()
                except Exception:
                    pass
            if relay_connector:
                try:
                    relay_connector.disconnect()
                except Exception:
                    pass

        if on_stats:
            on_stats(total, success_count, failed_count, partial_count, time.time() - start_time)

    # 父文件夹中输出：执行日志、设备列表（含状态列）
    try:
        (base_dir / "执行日志.txt").write_text(
            "\n".join(execution_log_lines),
            encoding="utf-8",
            errors="replace",
        )
    except Exception as e:
        logger.info("写入执行日志.txt 失败: %s", e)
    _write_device_status_csv(base_dir, devices, device_results)

    if on_stats:
        on_stats(total, success_count, failed_count, partial_count, time.time() - start_time)
