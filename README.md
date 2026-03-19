# 网络设备配置采集

基于 Python 3+ 与 Qt 6 的桌面程序，从表格导入设备与命令，通过 SSH/Telnet 登录设备执行命令并保存输出。

## 安装

```bash
cd net_config_collector
pip install -r requirements.txt
```

## 运行

在**项目根目录**（即包含 `net_config_collector` 文件夹的目录）下执行：

```bash
python -m net_config_collector.main
```

或进入 `net_config_collector` 目录后：

```bash
python main.py
```

## 表格格式

- **设备表**（Excel 第一张表或 CSV）：列名支持中英文，例如：
  - IP / 地址
  - 主机名 / Hostname
  - 用户名 / Username
  - 密码 / Password
  - 协议：ssh 或 telnet（默认 ssh）
  - 端口（可选，默认 ssh 22 / telnet 23）

- **命令**：
  - 方式一：在设备表同一行中增加列名包含「命令」的列（如 命令1、命令2），每列一条命令；
  - 方式二：Excel 第二张表名为命令表，第一列逐行写命令。
  - 若未配置任何命令，程序将使用 `config/commands.py` 中的默认命令列表。

示例 CSV 见 `sample_devices.csv`。

## 输出

- 每台设备一个文件夹，命名：`IP_主机名`。
- 每条命令的输出保存为同目录下的 `.txt` 文件，文件名为命令名（非法字符会替换为下划线）。

## 错误日志

仅区分两类原因：
- **地址不可达**：连接超时、网络不通等；
- **用户名或密码错误**：认证失败。

## 打包为单文件 exe

程序使用 `net_config_collector/app_icon.ico` 作为窗口与 exe 图标。

在**项目根目录**下执行：

```bash
pip install -r net_config_collector/requirements.txt
pip install pyinstaller
pyinstaller --clean net_config_collector.spec
```

或直接双击运行 **build_exe.bat**（Windows）。

生成的可执行文件：`dist/网络设备配置采集系统.exe`（单文件，可直接运行）。
