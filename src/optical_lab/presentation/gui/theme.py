"""Tkinter 界面主题：配色、字体与 ttk 样式。

只做"长什么样"，不含任何业务逻辑。
"""

from __future__ import annotations

import contextlib
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

COLORS = {
    "bg": "#eef2f7",
    "panel": "#ffffff",
    "ink": "#0f172a",
    "muted": "#64748b",
    "accent": "#2563eb",
    "accent_active": "#1d4ed8",
    "border": "#dbe3ec",
    "status_bg": "#e4ebf5",
    "incident": "#e11d48",
    "reflected": "#2563eb",
}

FONT_UI = "Microsoft YaHei UI"
FONT_MONO = "Consolas"

BG = COLORS["bg"]
PANEL = COLORS["panel"]
INK = COLORS["ink"]
MUTED = COLORS["muted"]
ACCENT = COLORS["accent"]
BORDER = COLORS["border"]


def apply_theme(root: tk.Misc) -> ttk.Style:
    """给整个应用套上统一配色与字体，返回 ttk.Style 方便调试。"""
    style = ttk.Style(root)
    with contextlib.suppress(tk.TclError):
        style.theme_use("clam")  # 某些平台没有 clam，退回默认主题

    for name in (
        "TkDefaultFont",
        "TkTextFont",
        "TkMenuFont",
        "TkHeadingFont",
        "TkCaptionFont",
        "TkSmallCaptionFont",
        "TkTooltipFont",
    ):
        with contextlib.suppress(tk.TclError):
            tkfont.nametofont(name).configure(family=FONT_UI, size=10)

    root.configure(bg=BG)

    style.configure(".", background=BG, foreground=INK, font=(FONT_UI, 10))
    style.configure("Header.TFrame", background=BG)
    style.configure("Body.TFrame", background=BG)

    style.configure(
        "Title.TLabel",
        background=BG,
        foreground=INK,
        font=(FONT_UI, 19, "bold"),
    )
    style.configure(
        "Subtitle.TLabel",
        background=BG,
        foreground=MUTED,
        font=(FONT_UI, 11),
    )
    style.configure(
        "Pill.TLabel",
        background="#dbeafe",
        foreground=ACCENT,
        font=(FONT_UI, 9, "bold"),
        padding=(10, 4),
    )
    style.configure(
        "Section.TLabel",
        background=PANEL,
        foreground=INK,
        font=(FONT_UI, 11, "bold"),
    )
    style.configure(
        "Muted.TLabel",
        background=PANEL,
        foreground=MUTED,
        font=(FONT_UI, 9),
    )
    style.configure(
        "Value.TLabel",
        background=PANEL,
        foreground=ACCENT,
        font=(FONT_MONO, 22, "bold"),
    )
    style.configure(
        "Measure.TLabel",
        background=PANEL,
        foreground=INK,
        font=(FONT_MONO, 9),
    )
    style.configure(
        "Status.TLabel",
        background=COLORS["status_bg"],
        foreground=MUTED,
        font=(FONT_UI, 9),
    )

    style.configure(
        "TScale",
        background=PANEL,
        troughcolor="#e2e8f0",
        sliderlength=18,
    )
    style.configure(
        "TSpinbox",
        fieldbackground="white",
        background="white",
        bordercolor=BORDER,
        padding=(6, 4),
        arrowsize=12,
    )

    style.configure(
        "Primary.TButton",
        background=ACCENT,
        foreground="white",
        borderwidth=0,
        padding=(12, 6),
        font=(FONT_UI, 10, "bold"),
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["accent_active"]), ("pressed", COLORS["accent_active"])],
        foreground=[("disabled", "#c7d2fe")],
    )
    style.configure(
        "Secondary.TButton",
        background="#e6edf7",
        foreground=INK,
        borderwidth=0,
        padding=(12, 6),
        font=(FONT_UI, 10),
    )
    style.map("Secondary.TButton", background=[("active", "#d5e0ef")])

    style.configure(
        "Mode.Toolbutton",
        background="#eef2f7",
        foreground=INK,
        borderwidth=0,
        padding=(10, 4),
        font=(FONT_UI, 9, "bold"),
    )
    style.map(
        "Mode.Toolbutton",
        background=[("selected", ACCENT), ("active", "#dbe4f0")],
        foreground=[("selected", "white")],
    )

    return style
