# -*- coding: utf-8 -*-
"""
命令列表：仅保留默认命令，用于表格中未配置命令时的兜底。
实际采集使用的命令来自输入表格工作簿（设备表“命令”列或第二张命令表）。
"""

# 当表格中未配置任何命令时使用的默认命令列表（可在此增删）
DEFAULT_COMMANDS = [
    "display current-configuration",
    "display version",
    "display device",
    "display interface brief",
]
