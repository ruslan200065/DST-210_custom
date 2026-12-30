"""Shared vocabulary for the Studio UI and the stdio process. No USB access."""

import os
from pathlib import Path
from typing import Literal, get_args

Mode = Literal[
    "scope",
    "dmm",
    "insp",
    "tester",
    "menu",
    "logger",
    "power",
    "fault",
    "events",
    "fft",
    "can",
    "decode",
    "capstep",
    "rctest",
]
MODES = get_args(Mode)
Profile = Literal[
    "can",
    "lin",
    "uart",
    "modbus",
    "nmea",
    "midi",
    "sbus",
    "crsf",
    "ibus",
    "dmx",
    "nec",
    "sirc",
    "dht11",
    "dht22",
    "ws2812b",
    "onewire",
    "pwm",
]
PROFILES = get_args(Profile)
TIMES = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000)
WRITE = ("set_mode", "scope_action", "configure_scope")
TOOLS = WRITE + (
    "status",
    "read_scope",
    "read_meter",
    "graph",
    "decode_frame",
    "recent_messages",
    "device_screen",
    "scope_settings",
    "fetch_stopped",
    "board_start",
    "board_step",
    "board_status",
    "board_finish",
    "display_layout",
    "display_preview",
    "display_build",
    "display_undo",
    "panel_data",
    "input_analysis",
    "spectrum_peaks",
    "measure_window",
    "compare_frames",
    "display_auto",
)


def endpoint():
    root = os.getenv("RUSXRAY_RUNTIME") or os.getenv("LOCALAPPDATA") or Path.home() / ".local/share"
    return Path(root) / "RusXray" / "studio-mcp.pipe"


def configure(a):
    limits = dict(tb=15, r=9, dc=1, fall=1, man=1, level=255, norm=1, trail=3, a=299, b=299, cur=1)
    if a.keys() != limits.keys() or any(
        type(a[k]) is not int or not 0 <= a[k] <= n for k, n in limits.items()
    ):
        raise ValueError("Некорректные параметры осциллографа")
    return dict(op=5, **a)
