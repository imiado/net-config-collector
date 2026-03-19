# -*- coding: utf-8 -*-
"""根据当前程序列定义生成「输入表格模板.xlsx」。运行：python create_template_xlsx.py"""
import sys
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
_ROOT = _THIS_DIR.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from openpyxl import Workbook
except ImportError:
    print("请先安装 openpyxl：pip install openpyxl")
    sys.exit(1)


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "设备表"

    headers = ["id", "中转id", "IP", "协议", "厂商", "用户名", "密码", "enable密码"]
    ws.append(headers)

    rows = [
        [1, "", "192.168.1.1", "ssh", "华为", "admin", "password", ""],
        [2, "", "192.168.1.2", "ssh", "思科", "admin", "password", "enable_pwd"],
        [3, 1, "10.0.0.1", "ssh", "思科", "cisco", "password", ""],
    ]
    for row in rows:
        ws.append(row)

    out = _THIS_DIR / "输入表格模板.xlsx"
    wb.save(out)
    print(f"已生成：{out}")


if __name__ == "__main__":
    main()
