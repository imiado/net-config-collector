# -*- coding: utf-8 -*-
"""
从表格文件读取设备列表和命令列表。
支持 .xlsx（Excel）和 .csv。
"""
import csv
import logging
from pathlib import Path
from typing import List, Tuple, Dict, Optional

logger = logging.getLogger(__name__)

try:
    from openpyxl import load_workbook
except ImportError:
    load_workbook = None

try:
    from net_config_collector.config.constants import SSH_PORT, TELNET_PORT
    from net_config_collector.config.types import DeviceRow
except ImportError:
    from ..config.constants import SSH_PORT, TELNET_PORT
    from ..config.types import DeviceRow


# 设备表列名（中英文）。顺序约定：id, 中转id, IP, 协议, 厂商, 用户名, 密码, enable密码
DEVICE_COLUMNS = {
    "id": ["id", "ID", "编号"],
    "relay_id": ["relay_id", "中转id", "中转ID", "跳板id"],
    "ip": ["ip", "IP", "地址", "ip地址"],
    "protocol": ["protocol", "Protocol", "协议", "协议类型"],
    "vendor": ["vendor", "Vendor", "厂商"],
    "username": ["username", "Username", "用户名", "用户"],
    "password": ["password", "Password", "密码"],
    "enable_password": ["enable_password", "enable", "enable密码", "特权密码"],
    "port": ["port", "Port", "端口"],
    "hostname": ["hostname", "Hostname", "主机名"],
}


def _normalize_header(name: str) -> str:
    if not name:
        return ""
    s = str(name).strip()
    return s.lower().replace(" ", "").replace("_", "")


def _find_column_index(headers: List[str], keys: List[str]) -> int:
    normalized = [_normalize_header(h) for h in headers]
    for key in keys:
        k = _normalize_header(key)
        for i, n in enumerate(normalized):
            if k in n or n in k:
                return i
    return -1


def _build_header_indices(headers: List[str]) -> Dict[str, int]:
    """根据表头预计算各列索引，避免每行重复查找。"""
    return {
        key: _find_column_index(headers, DEVICE_COLUMNS[key])
        for key in DEVICE_COLUMNS
    }


def _parse_row_to_device(row: List, row_index: int, header_indices: Dict[str, int]) -> Optional[DeviceRow]:
    """将一行解析为设备字典。row_index 为 1-based 行号（表头为第 1 行）。"""
    id_idx = header_indices["id"]
    relay_idx = header_indices["relay_id"]
    ip_idx = header_indices["ip"]
    proto_idx = header_indices["protocol"]
    vendor_idx = header_indices["vendor"]
    user_idx = header_indices["username"]
    pwd_idx = header_indices["password"]
    enable_idx = header_indices["enable_password"]
    port_idx = header_indices["port"]
    hostname_idx = header_indices["hostname"]

    def _cell(i: int, default=""):
        if i < 0 or i >= len(row):
            return default
        v = row[i]
        return str(v).strip() if v is not None else default

    # id：列值或从上往下的行号（表头后第一行=1）
    raw_id = _cell(id_idx)
    if raw_id:
        try:
            dev_id = int(float(raw_id))
        except (ValueError, TypeError):
            dev_id = row_index
    else:
        dev_id = row_index

    ip = _cell(ip_idx)
    if not ip:
        return None

    protocol = _cell(proto_idx) or "ssh"
    if protocol.lower() not in ("ssh", "telnet"):
        protocol = "ssh"

    port = _cell(port_idx)
    if not port:
        port = str(SSH_PORT) if protocol.lower() == "ssh" else str(TELNET_PORT)
    try:
        port = int(port)
    except (ValueError, TypeError):
        port = SSH_PORT if protocol.lower() == "ssh" else TELNET_PORT

    relay_id_raw = _cell(relay_idx)
    relay_id = None
    if relay_id_raw:
        try:
            n = int(float(relay_id_raw))
            if n != 0:
                relay_id = n
        except (ValueError, TypeError):
            pass

    return {
        "id": dev_id,
        "relay_id": relay_id,
        "ip": ip,
        "hostname": _cell(hostname_idx) or f"device-{dev_id}",
        "username": _cell(user_idx),
        "password": _cell(pwd_idx),
        "enable_password": _cell(enable_idx),
        "protocol": protocol.lower(),
        "port": port,
        "vendor": _cell(vendor_idx),
    }


def _load_xlsx(path: Path) -> Tuple[List[DeviceRow], List[str]]:
    """从 xlsx 读取：第一张表为设备，第二张表为命令（若有）；否则从设备表找命令列。"""
    if not load_workbook:
        raise RuntimeError("需要安装 openpyxl 以支持 Excel 文件")
    wb = load_workbook(path, read_only=True, data_only=True)
    devices = []
    commands = []

    # 设备表：第一张表
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        wb.close()
        return devices, commands

    headers = [str(c).strip() if c is not None else "" for c in rows[0]]
    header_indices = _build_header_indices(headers)
    # 找“命令”列（多列 命令1, 命令2, ... 或 命令）
    cmd_col_indices = []
    for i, h in enumerate(headers):
        nh = _normalize_header(h)
        if "命令" in h or "command" in nh or (nh and "cmd" in nh):
            cmd_col_indices.append(i)

    for ri, row in enumerate(rows[1:], 1):
        row = list(row) if row else []
        dev = _parse_row_to_device(row, ri, header_indices)
        if dev:
            # 同一行上的命令
            for ci in cmd_col_indices:
                if ci < len(row) and row[ci]:
                    cmd = str(row[ci]).strip()
                    if cmd and cmd not in commands:
                        commands.append(cmd)
            devices.append(dev)

    # 第二张表：专门放命令
    if len(wb.worksheets) >= 2:
        ws_cmd = wb.worksheets[1]
        for row in ws_cmd.iter_rows(min_row=1, values_only=True):
            if row and row[0]:
                cmd = str(row[0]).strip()
                if cmd and cmd not in commands:
                    commands.append(cmd)

    wb.close()
    return devices, commands


def _load_csv(path: Path) -> Tuple[List[DeviceRow], List[str]]:
    """从 CSV 读取设备与命令。"""
    devices = []
    commands = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return devices, commands

    headers = [h.strip() for h in rows[0]]
    header_indices = _build_header_indices(headers)
    cmd_col_indices = []
    for i, h in enumerate(headers):
        nh = _normalize_header(h)
        if "命令" in h or "command" in nh or (nh and "cmd" in nh):
            cmd_col_indices.append(i)

    for ri, row in enumerate(rows[1:], 1):
        dev = _parse_row_to_device(row, ri, header_indices)
        if dev:
            for ci in cmd_col_indices:
                if ci < len(row) and row[ci]:
                    cmd = str(row[ci]).strip()
                    if cmd and cmd not in commands:
                        commands.append(cmd)
            devices.append(dev)

    return devices, commands


def load_devices_and_commands(file_path: str) -> Tuple[List[DeviceRow], List[str]]:
    """
    从表格文件加载设备列表和命令列表。
    仅支持 .xlsx 与 .csv；其它后缀返回空列表。解析异常时记录日志并抛出，由调用方统一捕获并提示。
    返回 (devices, commands)。
    devices 中每项: ip, hostname, username, password, protocol, port
    """
    path = Path(file_path)
    if not path.exists():
        return [], []

    suffix = path.suffix.lower()
    if suffix not in (".xlsx", ".csv"):
        logger.debug("不支持的文件后缀: %s，仅支持 .xlsx / .csv", suffix)
        return [], []

    try:
        if suffix == ".xlsx":
            return _load_xlsx(path)
        return _load_csv(path)
    except Exception:
        logger.exception("解析表格失败: %s", path)
        raise
