"""Raw POSIX ANSI terminal driver with non-blocking input and flicker-free output."""

from __future__ import annotations

import os
import select
import shutil
import signal
import sys
import termios
import tty
from typing import Optional


class Terminal:
    """Manages raw mode, alternate screen buffer, cursor visibility, and key reading."""

    def __init__(self) -> None:
        self._fd = sys.stdin.fileno()
        self._out_fd = sys.stdout.fileno()
        self._old_attrs: Optional[list] = None
        self._active = False
        self._resized = False
        self._prev_winch = None
        self.width, self.height = self._query_size()

    def _query_size(self) -> tuple[int, int]:
        size = shutil.get_terminal_size(fallback=(100, 30))
        return max(40, size.columns), max(16, size.lines)

    def _on_winch(self, _signum: int, _frame) -> None:
        self._resized = True
        self.width, self.height = self._query_size()

    def consume_resize(self) -> bool:
        if self._resized:
            self._resized = False
            self.width, self.height = self._query_size()
            return True
        return False

    def __enter__(self) -> "Terminal":
        if os.isatty(self._fd):
            self._old_attrs = termios.tcgetattr(self._fd)
            tty.setcbreak(self._fd)
            # Disable echo and canonical mode cleanly
            attrs = termios.tcgetattr(self._fd)
            attrs[3] &= ~(termios.ECHO | termios.ICANON)
            attrs[6][termios.VMIN] = 0
            attrs[6][termios.VTIME] = 0
            termios.tcsetattr(self._fd, termios.TCSANOW, attrs)
        self._prev_winch = signal.getsignal(signal.SIGWINCH)
        signal.signal(signal.SIGWINCH, self._on_winch)
        self.width, self.height = self._query_size()
        # Enter alternate screen, hide cursor, clear screen, disable line wrap, enable SGR mouse/touch
        self.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[?1000h\x1b[?1006h\x1b[2J\x1b[H")
        self._active = True
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._active:
            # Disable mouse/touch, reset attributes, re-enable line wrap, show cursor, leave alternate screen
            self.write("\x1b[?1006l\x1b[?1000l\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
            self._active = False
        if self._old_attrs is not None:
            try:
                termios.tcsetattr(self._fd, termios.TCSADRAIN, self._old_attrs)
            except termios.error:
                pass
            self._old_attrs = None
        if self._prev_winch is not None:
            signal.signal(signal.SIGWINCH, self._prev_winch)
            self._prev_winch = None

    def write(self, data: str) -> None:
        raw = data.encode("utf-8", errors="replace")
        view = memoryview(raw)
        total = 0
        length = len(raw)
        while total < length:
            try:
                written = os.write(self._out_fd, view[total:])
                if written <= 0:
                    break
                total += written
            except BlockingIOError:
                select.select([], [self._out_fd], [], 0.01)

    def poll_keys(self) -> list[str]:
        """Return all currently buffered keystrokes as normalized key names."""
        if not os.isatty(self._fd):
            return []
        buf = bytearray()
        while True:
            rlist, _, _ = select.select([self._fd], [], [], 0)
            if not rlist:
                break
            try:
                chunk = os.read(self._fd, 128)
            except BlockingIOError:
                break
            if not chunk:
                break
            buf.extend(chunk)
            if len(buf) >= 512:
                break

        if not buf:
            return []

        return self.decode_input(bytes(buf))

    @staticmethod
    def decode_input(buf: bytes) -> list[str]:
        """Decode raw ANSI/SGR stdin bytes into normalized key names."""
        keys: list[str] = []
        i = 0
        n = len(buf)
        while i < n:
            b = buf[i]
            if b == 0x1B:  # ESC or escape sequence
                if i + 2 < n and buf[i + 1] == ord("["):
                    code = buf[i + 2]
                    if code == ord("A"):
                        keys.append("UP")
                        i += 3
                        continue
                    if code == ord("B"):
                        keys.append("DOWN")
                        i += 3
                        continue
                    if code == ord("C"):
                        keys.append("RIGHT")
                        i += 3
                        continue
                    if code == ord("D"):
                        keys.append("LEFT")
                        i += 3
                        continue
                    if code == ord("<"):
                        # SGR mouse/touch event: ESC [ < btn ; col ; row M/m
                        j = i + 3
                        while j < n and buf[j] not in (ord("M"), ord("m")):
                            j += 1
                        if j < n:
                            seq = buf[i + 3 : j].decode("ascii", errors="ignore")
                            is_press = buf[j] == ord("M")
                            parts = seq.split(";")
                            if is_press and len(parts) == 3 and parts[0].isdigit():
                                btn = int(parts[0])
                                # Left click / touch tap (btn 0) -> TAP
                                if btn == 0:
                                    keys.append("TAP")
                                elif btn == 2:
                                    keys.append("TAP_RIGHT")
                            i = j + 1
                            continue
                    # Skip other CSI sequences (e.g. \x1b[1~)
                    j = i + 2
                    while j < n and not (0x40 <= buf[j] <= 0x7E):
                        j += 1
                    i = min(n, j + 1)
                    continue
                keys.append("ESC")
                i += 1
            elif b in (0x0A, 0x0D):
                keys.append("ENTER")
                i += 1
            elif b == 0x20:
                keys.append("SPACE")
                i += 1
            elif b in (0x7F, 0x08):
                keys.append("BACKSPACE")
                i += 1
            elif b == 0x03:  # Ctrl-C
                keys.append("CTRL_C")
                i += 1
            elif b == 0x09:
                keys.append("TAB")
                i += 1
            elif 32 <= b <= 126:
                keys.append(chr(b).lower())
                i += 1
            else:
                i += 1
        return keys
