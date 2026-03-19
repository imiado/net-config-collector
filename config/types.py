# -*- coding: utf-8 -*-
"""类型定义：设备信息等，便于类型检查与 IDE 提示。"""
from typing import TypedDict, Optional


class DeviceRow(TypedDict, total=False):
    """设备表一行解析后的字典结构，键与表格列对应。"""
    id: int
    relay_id: Optional[int]
    ip: str
    hostname: str
    protocol: str
    vendor: str
    username: str
    password: str
    enable_password: str
    port: int
