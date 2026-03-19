# -*- coding: utf-8 -*-
"""
SSH / Telnet 连接与命令执行，统一接口。
"""
import logging
import re
import time
import socket
import telnetlib
from typing import Optional, Callable

import paramiko

try:
    from net_config_collector.config.constants import (
        DEFAULT_CONNECT_TIMEOUT,
        DEFAULT_COMMAND_TIMEOUT,
        COMMAND_IDLE_SEC,
        COMMAND_SEND_DELAY_SEC,
        PROMPT_ENDINGS,
        MAX_PROMPT_LINE_LEN,
        SSH_PORT,
        TELNET_PORT,
        SSH_KEEPALIVE_INTERVAL,
    )
except ImportError:
    from ..config.constants import (
        DEFAULT_CONNECT_TIMEOUT,
        DEFAULT_COMMAND_TIMEOUT,
        COMMAND_IDLE_SEC,
        COMMAND_SEND_DELAY_SEC,
        PROMPT_ENDINGS,
        MAX_PROMPT_LINE_LEN,
        SSH_PORT,
        TELNET_PORT,
        SSH_KEEPALIVE_INTERVAL,
    )

logger = logging.getLogger(__name__)


def _output_ends_with_prompt(out: str) -> bool:
    """
    判断输出是否以提示符结尾。
    取末行（最后一个换行到结尾，或整段），仅当末行较短且以提示符字符结尾时返回 True。
    不强制要求末尾有换行，以便在设备先发提示符、后发换行时也能尽早结束。
    """
    if not out or not out.strip():
        return False
    # 末行：最后一个 \n 或 \r\n 之后到结尾；若无换行则取整段
    if "\n" in out:
        last_line = out.split("\n")[-1]
    else:
        last_line = out
    return _last_line_ends_with_prompt(last_line)


def _last_line_ends_with_prompt(last_line: str) -> bool:
    """仅根据末行字符串判断是否以提示符结尾，避免频繁 join 整段输出。"""
    last_line = (last_line or "").strip()
    if len(last_line) > MAX_PROMPT_LINE_LEN:
        return False
    return bool(last_line and last_line[-1] in PROMPT_ENDINGS)


class ConnectorError(Exception):
    """连接或执行错误基类。"""
    pass


class UnreachableError(ConnectorError):
    """地址不可达（超时、网络不通）。"""
    pass


class AuthError(ConnectorError):
    """用户名或密码错误。"""
    pass


class RelayNotFoundError(ConnectorError):
    """中转设备未找到或无效。"""
    pass


class RelayTcpForwardError(ConnectorError):
    """跳板机不支持 TCP 转发（direct-tcpip）。"""
    pass


class DeviceConnector:
    """
    设备连接器：支持 SSH / Telnet，可选 enable 密码、经跳板（sock）连接。
    """

    def __init__(
        self,
        ip: str,
        port: int,
        username: str,
        password: str,
        protocol: str = "ssh",
        timeout: int = None,
        command_timeout: int = None,
        enable_password: str = "",
        sock=None,
    ):
        self.ip = ip
        self.port = port
        self.username = username
        self.password = password
        self.enable_password = (enable_password or "").strip()
        self.protocol = protocol.lower()
        self.timeout = timeout if timeout is not None else DEFAULT_CONNECT_TIMEOUT
        self.command_timeout = command_timeout if command_timeout is not None else DEFAULT_COMMAND_TIMEOUT
        self._client = None
        self._tn = None
        self._sock = sock  # 经跳板时的 socket/channel
        self._shell = None  # SSH enable 时使用 shell 通道

    def connect(self) -> None:
        if self.protocol == "ssh":
            self._connect_ssh()
        else:
            self._connect_telnet()

    def _connect_ssh(self) -> None:
        self._client = paramiko.SSHClient()
        self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            if self._sock is not None:
                self._client.connect(
                    hostname=self.ip,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    sock=self._sock,
                    timeout=self.timeout,
                    allow_agent=False,
                    look_for_keys=False,
                )
            else:
                self._client.connect(
                    hostname=self.ip,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    timeout=self.timeout,
                    allow_agent=False,
                    look_for_keys=False,
                )
        except paramiko.AuthenticationException as e:
            raise AuthError("用户名或密码错误") from e
        except (socket.timeout, socket.error, OSError) as e:
            raise UnreachableError("地址不可达") from e
        except paramiko.SSHException as e:
            raise UnreachableError("地址不可达") from e

        # 避免设备/中间网络空闲回收连接，导致执行命令时报 "SSH session not active"
        try:
            transport = self._client.get_transport()
            if transport is not None:
                # 使用配置的 keepalive 间隔，默认 15 秒
                # 某些设备的空闲超时较短（如 1-2 分钟），需要更频繁的心跳
                transport.set_keepalive(SSH_KEEPALIVE_INTERVAL)
        except (OSError, AttributeError) as e:
            logger.debug("SSH keepalive 设置失败: %s", e)

        if self.enable_password:
            self._do_ssh_enable()

    def _connect_telnet(self) -> None:
        try:
            self._tn = telnetlib.Telnet(self.ip, self.port, timeout=self.timeout)
        except (socket.timeout, socket.error, OSError) as e:
            raise UnreachableError("地址不可达") from e

        # 常见登录提示：多种设备可能用 login:/Login:/Username:/User:/username:
        try:
            idx, _, _ = self._tn.expect(
                [b"login:", b"Login:", b"Username:", b"User:", b"username:"],
                timeout=self.timeout,
            )
            if idx < 0:
                self.disconnect()
                raise UnreachableError("未收到登录提示，连接超时或设备异常")
        except (socket.timeout, EOFError) as e:
            self.disconnect()
            raise UnreachableError("地址不可达") from e
        self._tn.write((self.username + "\n").encode("utf-8", errors="replace"))

        # 密码提示：Password: 或 password:
        try:
            idx, _, _ = self._tn.expect([b"Password:", b"password:"], timeout=self.timeout)
            if idx < 0:
                self.disconnect()
                raise UnreachableError("未收到密码提示，连接超时或设备异常")
        except (socket.timeout, EOFError) as e:
            self.disconnect()
            raise UnreachableError("地址不可达") from e
        self._tn.write((self.password + "\n").encode("utf-8", errors="replace"))

        # 判断认证是否失败：检查是否出现明确的认证失败提示
        time.sleep(0.5)
        try:
            tail = self._tn.read_very_eager().decode("utf-8", errors="replace")
            # 更精确匹配认证失败提示（通常出现在登录后的前几行）
            auth_fail_patterns = [
                r"login\s*incorrect",
                r"authentication\s*fail",
                r"access\s*denied",
                r"invalid\s*(username|password)",
                r"bad\s*password",
                r"login\s*failed",
            ]
            for pattern in auth_fail_patterns:
                if re.search(pattern, tail, re.I):
                    self.disconnect()
                    raise AuthError("用户名或密码错误")
        except (OSError, EOFError):
            pass

        if self.enable_password:
            self._do_telnet_enable()

    def _do_ssh_enable(self) -> None:
        """SSH 登录后进入 enable（特权）模式。"""
        self._shell = self._client.invoke_shell(width=256, height=1000)
        self._shell.settimeout(self.command_timeout)
        time.sleep(0.3)
        self._shell.recv(4096)
        self._shell.send("enable\n")
        time.sleep(0.5)
        buf = self._shell.recv(4096).decode("utf-8", errors="replace")
        if "assword" in buf or "assword:" in buf or "Password" in buf:
            self._shell.send(self.enable_password + "\n")
        time.sleep(0.3)
        self._shell.recv(4096)

    def _do_telnet_enable(self) -> None:
        """Telnet 登录后进入 enable 模式。"""
        self._tn.write(b"enable\n")
        time.sleep(0.5)
        data = self._tn.read_very_eager().decode("utf-8", errors="replace")
        if "assword" in data or "Password" in data:
            self._tn.write((self.enable_password + "\n").encode("utf-8", errors="replace"))
        time.sleep(0.3)
        self._tn.read_very_eager()

    def execute_command(
        self,
        command: str,
        on_output: Optional[Callable[[str], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> str:
        """
        执行单条命令，返回输出内容。
        stop_check: 可调用对象，返回 True 时立即中止执行（用于响应“停止采集”）。
        """
        if self.protocol == "ssh":
            return self._exec_ssh(command, on_output, stop_check)
        return self._exec_telnet(command, on_output, stop_check)

    def _exec_ssh(
        self,
        command: str,
        on_output: Optional[Callable[[str], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> str:
        if self._shell is not None:
            return self._exec_ssh_shell(command, on_output, stop_check)
        
        # 检查连接是否活跃
        transport = self._client.get_transport()
        if transport is None or not transport.is_active():
            raise ConnectionError("SSH session not active")
        
        channel = transport.open_session()
        channel.settimeout(2)
        channel.set_combine_stderr(True)
        channel.get_pty()
        channel.exec_command(command)

        buf = []
        deadline = time.time() + self.command_timeout
        while time.time() < deadline:
            if stop_check and stop_check():
                break
            try:
                data = channel.recv(4096).decode("utf-8", errors="replace")
                if not data:
                    break
                buf.append(data)
                if on_output:
                    on_output(data)
            except socket.timeout:
                continue
            except paramiko.SSHException as e:
                logger.debug("SSH 执行命令异常: %s", e)
                raise ConnectionError(f"SSH session not active") from e
        channel.close()
        return "".join(buf)

    def _exec_ssh_shell(
        self,
        command: str,
        on_output: Optional[Callable[[str], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> str:
        """通过已 enable 的 shell 通道执行命令。优先检测"输出末尾出现提示符"即结束，否则用空闲超时兜底。"""
        # 检查连接是否活跃
        transport = self._client.get_transport()
        if transport is None or not transport.is_active():
            raise ConnectionError("SSH session not active")
        
        self._shell.send(command + "\n")
        time.sleep(COMMAND_SEND_DELAY_SEC)
        out = []
        last_line = ""
        deadline = time.time() + self.command_timeout
        last_empty = time.time()
        idle_sec = getattr(self, "_command_idle_sec", COMMAND_IDLE_SEC)
        self._shell.settimeout(0.3)  # 短超时便于频繁检查提示符与 stop_check
        while time.time() < deadline:
            if stop_check and stop_check():
                break
            try:
                data = self._shell.recv(4096).decode("utf-8", errors="replace")
                if not data:
                    if time.time() - last_empty > idle_sec:
                        break
                    last_empty = time.time()
                    time.sleep(0.03)
                    continue
                last_empty = time.time()
                out.append(data)
                if on_output:
                    on_output(data)
                # 只根据末行判断提示符，避免大输出时频繁 join
                last_line = (last_line + data).split("\n")[-1]
                if _last_line_ends_with_prompt(last_line):
                    break
            except socket.timeout:
                if time.time() - last_empty > idle_sec:
                    break
                last_empty = time.time()
                continue
            except paramiko.SSHException as e:
                logger.debug("SSH shell 执行命令异常: %s", e)
                raise ConnectionError("SSH session not active") from e
        return "".join(out)

    def _exec_telnet(
        self,
        command: str,
        on_output: Optional[Callable[[str], None]] = None,
        stop_check: Optional[Callable[[], bool]] = None,
    ) -> str:
        """Telnet 执行命令。优先检测“输出末尾出现提示符”即结束，否则用空闲超时兜底。"""
        self._tn.write((command + "\n").encode("utf-8", errors="replace"))
        time.sleep(COMMAND_SEND_DELAY_SEC)
        out = []
        last_line = ""
        deadline = time.time() + self.command_timeout
        last_empty = time.time()  # 用当前时间初始化，避免首次无数据时误判为“空闲超时”立即退出
        idle_sec = getattr(self, "_command_idle_sec", COMMAND_IDLE_SEC)
        while time.time() < deadline:
            if stop_check and stop_check():
                break
            try:
                data = self._tn.read_very_eager().decode("utf-8", errors="replace")
                if not data:
                    if time.time() - last_empty > idle_sec:
                        break
                    last_empty = time.time()
                    time.sleep(0.03)
                    continue
                last_empty = time.time()
                out.append(data)
                if on_output:
                    on_output(data)
                last_line = (last_line + data).split("\n")[-1]
                if _last_line_ends_with_prompt(last_line):
                    break
            except (socket.timeout, EOFError, OSError):
                break
            except Exception as e:
                logger.debug("Telnet 命令执行异常: %s", e)
                break
        return "".join(out)

    def disconnect(self) -> None:
        self._shell = None
        if self._client:
            try:
                self._client.close()
            except (OSError, EOFError):
                pass
            self._client = None
        if self._tn:
            try:
                self._tn.close()
            except (OSError, EOFError):
                pass
            self._tn = None
        self._sock = None
