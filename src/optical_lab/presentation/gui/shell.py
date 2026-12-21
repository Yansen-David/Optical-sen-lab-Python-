"""共享的 Tkinter 窗口壳：标题、主体、状态栏、菜单。

实验自己的页面只往 ``body`` 里放侧栏和画布，不重复写窗口骨架。
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation.gui.theme import (
    ACCENT,
    BG,
    BORDER,
    COLORS,
    FONT_UI,
    INK,
    MUTED,
    PANEL,
    apply_theme,
)


def configure_tcl_library() -> None:
    """Windows 的 venv 里 tkinter 有时找不到 Tcl 库，这里兜底。"""
    if sys.platform != "win32":
        return
    tcl_root = Path(sys.base_prefix) / "tcl"
    for env_name, folder in (("TCL_LIBRARY", "tcl8.6"), ("TK_LIBRARY", "tk8.6")):
        candidate = tcl_root / folder
        if candidate.is_dir():
            os.environ.setdefault(env_name, str(candidate))


def enable_dpi_awareness() -> None:
    """让 Windows 高 DPI 下的文字不发虚。"""
    if sys.platform != "win32":
        return
    with contextlib.suppress(Exception):  # noqa: BLE001 - 老系统没有这个 API
        ctypes.windll.shcore.SetProcessDpiAwareness(1)


class Drawer:
    """从窗口右侧滑出的抽屉面板：点图标弹出，再点同一个图标收回。

    面板用 ``place(relx=1.0)`` 钉在右边缘，靠 ``x`` 偏移做 8 帧滑入/滑出
    动画；内容区 ``content`` 由各页面往里 pack 控件。
    """

    _STEP_MS = 12
    _FRAMES = 8

    def __init__(
        self,
        root: tk.Tk,
        *,
        width: int = 330,
        title: str = "",
        on_close=None,
        top: int = 0,
        bottom: int = 0,
    ) -> None:
        self.root = root
        self.width = width
        self.open = False
        self.on_close = on_close
        self.top = top
        self.bottom = bottom
        self._anim: str | None = None
        self._offset = float(width)

        self.frame = tk.Frame(
            root,
            bg=PANEL,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.frame.place(
            relx=1.0,
            y=top,
            width=width,
            height=max(120, root.winfo_height() - top - bottom),
            anchor="ne",
            x=width,
        )

        head = tk.Frame(self.frame, bg=PANEL)
        head.pack(fill="x", padx=18, pady=(16, 10))
        ttk.Label(head, text=title, style="Section.TLabel").pack(side="left")
        close = tk.Label(head, text="✕", bg=PANEL, fg=MUTED, font=(FONT_UI, 12), cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda _event: self.hide())
        tk.Frame(self.frame, bg=BORDER, height=1).pack(fill="x")

        self._scroll = tk.Canvas(self.frame, bg=PANEL, highlightthickness=0, bd=0)
        self._bar = ttk.Scrollbar(self.frame, orient="vertical", command=self._scroll.yview)
        self._bar.pack(side="right", fill="y")
        self._scroll.pack(side="left", fill="both", expand=True)
        self._scroll.configure(yscrollcommand=self._bar.set, yscrollincrement=40)

        self.content = tk.Frame(self._scroll, bg=PANEL)
        self._window = self._scroll.create_window(18, 14, window=self.content, anchor="nw")
        self.content.bind("<Configure>", self._on_content_configure)
        self._scroll.bind("<Configure>", self._on_canvas_configure)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")

    def _on_content_configure(self, _event=None) -> None:
        bbox = self._scroll.bbox("all")
        if bbox:
            self._scroll.configure(scrollregion=(0, 0, bbox[2] + 18, bbox[3] + 18))

    def _on_canvas_configure(self, event) -> None:
        self._scroll.itemconfigure(self._window, width=max(120, event.width - 36))

    def _on_mousewheel(self, event) -> None:
        """指针在抽屉上时用滚轮滚动内容（抽屉收起时忽略）。"""
        if not self.open:
            return
        x, y = self.root.winfo_pointerxy()
        fx = self.frame.winfo_rootx()
        fy = self.frame.winfo_rooty()
        if fx <= x <= fx + self.frame.winfo_width() and fy <= y <= fy + self.frame.winfo_height():
            self._scroll.yview_scroll(int(-event.delta / 120), "units")

    def toggle(self) -> None:
        """点同一个图标时：开着就收回，关着就弹出。"""
        self.hide() if self.open else self.show()

    def fit(self, window_height: int) -> None:
        """窗口缩放时重算抽屉高度（头栏与状态栏之间）。"""
        self.frame.place_configure(height=max(120, window_height - self.top - self.bottom))

    def show(self) -> None:
        self.frame.lift()
        self.open = True
        self._slide(0.0)

    def hide(self) -> None:
        self.open = False
        if self.on_close is not None:
            self.on_close()
        self._slide(float(self.width))

    def _slide(self, target: float) -> None:
        if self._anim is not None:
            self.root.after_cancel(self._anim)
            self._anim = None
        start = self._offset
        distance = target - start

        def step(index: int) -> None:
            if index >= self._FRAMES:
                self._offset = target
                self.frame.place_configure(x=target)
                self._anim = None
                return
            self._offset = start + distance * (index + 1) / self._FRAMES
            self.frame.place_configure(x=self._offset)
            self._anim = self.root.after(self._STEP_MS, lambda: step(index + 1))

        step(0)


class LabWindow:
    def __init__(
        self,
        root: tk.Tk,
        *,
        title: str,
        subtitle: str,
        pill: str,
        config: AppConfig = DEFAULT_CONFIG,
        height: int = 760,
        has_menu: bool = False,
    ) -> None:
        self.root = root
        self.config = config
        self.window_height = height
        self.has_menu = has_menu
        self.status = tk.StringVar(value="就绪")

        apply_theme(root)
        self.root.title(title)
        self._center_window()
        self.root.configure(bg=BG)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        self._build_header(subtitle, pill)
        self.body = ttk.Frame(self.root, style="Body.TFrame", padding=(24, 6, 24, 8))
        self.body.grid(row=1, column=0, sticky="nsew")
        self._build_statusbar(title)
        self.root.update_idletasks()
        header_height = self.header.winfo_height()
        status_height = self.statusbar.winfo_height() or 28

        # 两个右侧抽屉：只覆盖头栏与状态栏之间的正文区，
        # 这样抽屉开着时头部图标仍可见、可再次点击收回。
        self.menu_drawer = Drawer(
            root,
            width=300,
            title="菜单",
            on_close=lambda: self._set_icon_active(self.menu_button, False),
            top=header_height,
            bottom=status_height,
        )
        self.data_drawer = Drawer(
            root,
            width=400,
            title="实验数据",
            on_close=lambda: self._set_icon_active(self.data_button, False),
            top=header_height,
            bottom=status_height,
        )
        self.root.bind("<Configure>", self._on_root_resize, add="+")

    def _center_window(self) -> None:
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(1180, screen_w - 60)
        height = min(self.window_height, screen_h - 80)
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2 - 20)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(min(1000, screen_w - 20), min(660, screen_h - 60))

    def _build_header(self, subtitle: str, pill: str) -> None:
        header = ttk.Frame(self.root, style="Header.TFrame", padding=(24, 12, 24, 8))
        header.grid(row=0, column=0, sticky="ew")
        self.header = header
        ttk.Label(header, text="Optical Lab", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text=subtitle, style="Subtitle.TLabel").pack(
            side="left", padx=(12, 0), pady=(8, 0)
        )
        ttk.Label(header, text=pill, style="Pill.TLabel").pack(side="right")

        self.data_button = self._header_icon(header, "⛭ 实验数据", self.toggle_data)
        if self.has_menu:
            self.menu_button = self._header_icon(header, "☰ 菜单", self.toggle_menu)
        else:
            self.menu_button = None

        accent = tk.Frame(self.root, bg=ACCENT, height=3)
        accent.grid(row=0, column=0, sticky="sew")

    @staticmethod
    def _header_icon(parent: tk.Misc, text: str, command) -> tk.Label:
        label = tk.Label(
            parent,
            text=text,
            bg=BG,
            fg=INK,
            font=(FONT_UI, 10),
            cursor="hand2",
            padx=10,
            pady=4,
        )
        label.pack(side="right", pady=(4, 0))
        label.bind("<Button-1>", lambda _event: command())
        label.bind("<Enter>", lambda _event: label.configure(fg=ACCENT))
        label.bind(
            "<Leave>", lambda _event: label.configure(fg=INK if not label._active else ACCENT)
        )
        label._active = False  # type: ignore[attr-defined]
        return label

    @staticmethod
    def _set_icon_active(label: tk.Label | None, active: bool) -> None:
        if label is None:
            return
        label._active = active  # type: ignore[attr-defined]
        label.configure(fg=ACCENT if active else INK)

    def _on_root_resize(self, event: tk.Event) -> None:
        if getattr(event, "widget", None) is not self.root:
            return
        for drawer in (self.menu_drawer, self.data_drawer):
            drawer.fit(event.height)

    def toggle_menu(self) -> None:
        """点「菜单」图标：开着收回；关着时收起数据抽屉并弹出菜单。"""
        if self.menu_drawer.open:
            self.menu_drawer.hide()
            return
        self.data_drawer.hide()
        self.menu_drawer.show()
        self._set_icon_active(self.menu_button, True)

    def toggle_data(self) -> None:
        """点「实验数据」图标：开着收回；关着时收起菜单抽屉并弹出参数面板。"""
        if self.data_drawer.open:
            self.data_drawer.hide()
            return
        self.menu_drawer.hide()
        self.data_drawer.show()
        self._set_icon_active(self.data_button, True)

    def _build_statusbar(self, title: str) -> None:
        bar = tk.Frame(self.root, bg=COLORS["status_bg"], height=28)
        bar.grid(row=2, column=0, sticky="ew")
        bar.pack_propagate(False)
        self.statusbar = bar
        tk.Label(bar, text="●", bg=COLORS["status_bg"], fg=ACCENT, font=(FONT_UI, 8)).pack(
            side="left", padx=(16, 6)
        )
        ttk.Label(bar, textvariable=self.status, style="Status.TLabel").pack(side="left")
        ttk.Label(bar, text=title, style="Status.TLabel").pack(side="right", padx=20)

    def add_menu(
        self,
        *,
        save_command,
        reset_command,
        reset_view_command,
        about_command,
        close_command,
    ) -> None:
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="保存图片…", accelerator="Ctrl+S", command=save_command)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=close_command)
        menubar.add_cascade(label="文件", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=False)
        view_menu.add_command(label="重置", accelerator="Home", command=reset_command)
        view_menu.add_command(label="重置视角", command=reset_view_command)
        menubar.add_cascade(label="视图", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="关于 Optical Lab", command=about_command)
        menubar.add_cascade(label="帮助", menu=help_menu)
        self.root.config(menu=menubar)

    @staticmethod
    def card(parent: tk.Misc, title: str, hint: str = "") -> tk.Frame:
        shell = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        shell.pack(fill="x", pady=(0, 6))
        card = tk.Frame(shell, bg=PANEL, padx=14, pady=10)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text=title, style="Section.TLabel").pack(anchor="w")
        if hint:
            ttk.Label(card, text=hint, style="Muted.TLabel", wraplength=280).pack(
                anchor="w", pady=(1, 6)
            )
        else:
            tk.Frame(card, height=6, bg=PANEL).pack()
        return card

    def set_status(self, text: str) -> None:
        self.status.set(text)


__all__ = [
    "LabWindow",
    "configure_tcl_library",
    "enable_dpi_awareness",
]
