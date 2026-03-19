# -*- coding: utf-8 -*-
"""程序入口。"""
import sys
from pathlib import Path

# 保证以脚本运行时也能正确解析包（项目根目录在 path 中）
_THIS_DIR = Path(__file__).resolve().parent
_ROOT = _THIS_DIR.parent
_root_str = str(_ROOT)
try:
    _in_path = any(
        Path(p).resolve() == _ROOT
        for p in sys.path
        if isinstance(p, (str, bytes)) and (p if isinstance(p, bytes) else p.strip())
    )
except Exception:
    _in_path = False
if not _in_path:
    sys.path.insert(0, _root_str)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QIcon

from net_config_collector.ui.main_window import MainWindow


def _icon_path():
    """程序图标路径：支持脚本运行与 PyInstaller 打包后运行。"""
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)
        return base / "net_config_collector" / "app_icon.ico"
    return Path(__file__).resolve().parent / "app_icon.ico"


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("网络设备配置采集")
    icon_path = _icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
