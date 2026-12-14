"""Console banners for `python3 server.py`: the lookout soldier, the logo, and a cheeky line.

Colours are used only on a real terminal, and never when NO_COLOR is set. Consoles that cannot
print the block characters (an old Windows code page, say) get a plain ASCII version.
"""
from __future__ import annotations

import os
import random
import sys

QUIPS = [
    "Lính gác cổng {port} đã vào vị trí. Agent nào đi qua cũng phải xưng tên!",
    "Radar đã bật. Claude gọi skill nào, tao ghi sổ skill đó.",
    "Ống nhòm đã lau sạch. Claude chạy đâu cho thoát.",
    "Cà phê đã pha, hook đã gắn. Tư lệnh cứ việc Dứt.",
    "Báo cáo: doanh trại im ắng. Chờ prompt đầu tiên để nổ súng.",
    "Mật lệnh đã nhận. Từ giờ không có tool call nào là bí mật.",
    "Trinh sát đã leo lên nóc nhà. Nhìn thấy hết, kể cả bug.",
    "Hôm nay deploy thứ Sáu? Tao không thấy gì đâu… đùa đấy, tao thấy hết.",
]
BYES = [
    "Rút quân! Lính gác xin phép đi ngủ. Hẹn tư lệnh lần sau.",
    "Hạ cờ, đóng cổng, tắt radar. Over and out.",
    "Đã giải tán doanh trại. Claude được tự do… tạm thời.",
]

LOGO = [  # cc/flow in a 3-row block font
    "▄▀▀ ▄▀▀   ▄▀ █▀▀ █   ▄▀▄ █   █",
    "█   █    ▄▀  █▀  █   █ █ █ █ █",
    "▀▄▄ ▀▄▄ ▀    ▀   ▀▄▄ ▀▄▀ ▀▄▀▄▀",
]
# the lookout: helmet with a star, binoculars on, peeking over the sandbags
LOOKOUT = [
    "       ▄▄▄▄▄▄▄       ",
    "    ▄█▀▀▀▀★▀▀▀▀█▄    ",
    "   ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀   ",
    "    █ (◉)━━━(◉) █  · · ·",
    "    █     ▿     █    ",
    "     ▀▄▄▄▄▄▄▄▄▄▀     ",
    " ▄▄▄▄▄██▓▓▓▓▓██▄▄▄▄▄ ",
    "▐░▒░▒░▒░▒░▒░▒░▒░▒░▒░▌",
]
LOOKOUT_ASCII = [
    r"       _______       ",
    r"    _/___*___\_     ",
    r"   (_____________)   ",
    r"    |(o)===(o)|  . . .",
    r"    |    v    |      ",
    r"     \_______/       ",
    r"  ___/|#####|\___    ",
    r" [~~~~~~~~~~~~~~~]   ",
]
LOGO_ASCII = [
    r"  __ __     _/ _| |_____ __ __",
    r" / _/ _|  _/|  _| / _ \ V  V /",
    r" \__\__| /  |_| |_\___/\_/\_/",
]


def _out(s: str = "") -> None:
    """print() that never crashes the server on a console that cannot show some characters."""
    try:
        print(s)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(s.encode(enc, errors="replace").decode(enc, errors="replace"))


def _can(text: str) -> bool:
    enc = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        text.encode(enc)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def _colour_on() -> bool:
    if os.environ.get("NO_COLOR") or not getattr(sys.stdout, "isatty", lambda: False)():
        return False
    if os.name == "nt":
        os.system("")  # turns on ANSI escape handling in the Windows console
    return True


def _paint(on: bool):
    def c(code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if on else s
    return c


GRAD = ["38;5;154", "38;5;118", "38;5;51", "38;5;45", "38;5;213", "38;5;205"]  # lime → cyan → pink


def _gradient(line: str, on: bool) -> str:
    if not on:
        return line
    out, n = [], max(1, len(line))
    for i, ch in enumerate(line):
        out.append(f"\033[1;{GRAD[min(len(GRAD) - 1, i * len(GRAD) // n)]}m{ch}" if ch != " " else ch)
    return "".join(out) + "\033[0m"


ROW_COL = ["38;5;106", "38;5;106", "38;5;64", "38;5;223", "38;5;223", "38;5;223", "38;5;101", "38;5;180"]
CHAR_COL = {"★": "1;38;5;226", "*": "1;38;5;226", "◉": "1;38;5;51", "(": "38;5;51", ")": "38;5;51", "o": "1;38;5;51",
            "━": "38;5;51", "=": "38;5;51", "▿": "38;5;211", "v": "38;5;211", "·": "38;5;51", ".": "38;5;51", "▓": "38;5;64", "#": "38;5;64"}


def _soldier(row: str, i: int, on: bool) -> str:
    if not on:
        return row
    base = ROW_COL[min(i, len(ROW_COL) - 1)]
    return "".join(ch if ch == " " else f"\033[{CHAR_COL.get(ch, base)}m{ch}" for ch in row) + "\033[0m"


def startup(host: str, port: int, log_file, events: int = 0, run_enabled: bool = True) -> None:
    on = _colour_on()
    c = _paint(on)
    fancy = _can("".join(LOGO + LOOKOUT) + "▸─")
    logo, lookout = (LOGO, LOOKOUT) if fancy else (LOGO_ASCII, LOOKOUT_ASCII)
    quip = random.choice(QUIPS).format(port=port)
    url = f"http://{host}:{port}"
    arrow, bar = ("▸", "─") if fancy else (">", "-")
    width = max(len(r) for r in lookout)

    _out()
    for i, row in enumerate(lookout):
        right = ""
        if i == 0:
            right = c("2", "TRẠM SOI CLAUDE CODE  ·  cổng " + str(port))
        elif 2 <= i <= 4:
            right = _gradient(logo[i - 2], on)
        elif i == 6:
            right = c("1;38;5;205", "“" + quip + "”")
        _out(" " + _soldier(row.ljust(width), i, on) + "    " + right)
    _out()
    _out("  " + c("2", bar * 66))
    rows = [
        ("Mở giao diện", c("1;4;38;5;154", url)),
        ("Hook endpoint", f"POST {url}/hook"),
        ("Nhật ký", f"{log_file}" + (c("2", f"  (đã nạp lại {events:,} sự kiện cũ)") if events else "")),
        ("Ra chiến trường", c("38;5;154", "sẵn sàng") if run_enabled else c("38;5;208", "đang tắt (CCFLOW_ENABLE_RUN=0)")),
        ("Rút quân", "Ctrl + C"),
    ]
    for k, v in rows:
        _out(f"  {c('38;5;51', arrow)} {c('1', k.ljust(17))}{v}")
    _out("  " + c("2", bar * 66))
    _out("  " + c("2", "Chưa thấy gì trên giao diện? Chạy python3 tools/setup_hooks.py rồi mở session Claude Code mới."))
    _out()
    sys.stdout.flush()


def goodbye() -> None:
    c = _paint(_colour_on())
    _out("\n  " + c("1;38;5;205", random.choice(BYES)) + "\n")


def port_busy(host: str, port: int) -> None:
    c = _paint(_colour_on())
    _out()
    _out("  " + c("1;38;5;203", f"Báo động! Cổng {port} đã có đứa khác đóng quân rồi."))
    _out("  " + c("2", "Có thể cc/flow đang chạy ở một cửa sổ khác. Không thì đổi cổng:"))
    _out(f"    CCFLOW_PORT={port + 1} python3 server.py")
    _out(f"    python3 tools/setup_hooks.py --port {port + 1}")
    _out()
