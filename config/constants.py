# -*- coding: utf-8 -*-
"""全局常量：超时、端口等，便于统一维护与调参。"""

# 连接超时（秒）
DEFAULT_CONNECT_TIMEOUT = 15
# 单条命令执行超时（秒）：超时后强制结束本条命令并执行下一条。若经常看到接近此值的用时，说明提示符/空闲未触发，可检查设备输出或适当增大
DEFAULT_COMMAND_TIMEOUT = 120
# 命令结束判定：优先检测“输出末尾是否重新出现提示符”，检测到即结束；未检测到提示符时用本空闲超时兜底
# 设备无新数据持续本秒数且仍未看到提示符时，才视为本条命令结束（避免长输出被误截断）
COMMAND_IDLE_SEC = 2.5
# 提示符结尾字符：输出末行以其中之一结尾且长度不超过 MAX_PROMPT_LINE_LEN 时，视为命令结束
PROMPT_ENDINGS = ("#", ">", "]", "$", "%")
# 末行超过此长度不当作提示符，避免长配置行（如含 # 的注释）被误判为提示符；主机名较长的设备可适当增大
MAX_PROMPT_LINE_LEN = 120
# 发送命令后等待设备开始响应的秒数（可适当调小以加快首包）
COMMAND_SEND_DELAY_SEC = 0.08
# 每条命令执行完后、下条命令前的间隔（秒），便于设备回显完成
COMMAND_INTERVAL_SEC = 0.1
# 连接测试超时（秒）
CONNECT_TEST_TIMEOUT = 10
# SSH keepalive 间隔（秒）：用于保持连接活跃，防止设备空闲超时断开
# 如果设备频繁断开，可以尝试减小此值（如 10 或 5）
SSH_KEEPALIVE_INTERVAL = 15

# 路径成分（目录名/文件名）最大长度
PATH_COMPONENT_MAX_LEN = 200
# 执行日志（错误/详细）最大行数（块数）
EXECUTION_LOG_MAX_BLOCKS = 5000

# 默认端口
SSH_PORT = 22
TELNET_PORT = 23

# 设备采集状态（用于执行日志与设备列表_状态.csv）
STATUS_DONE = "已完成"
STATUS_FAILED = "连接失败"
STATUS_PARTIAL = "部分完成"
STATUS_PENDING = "未执行"
