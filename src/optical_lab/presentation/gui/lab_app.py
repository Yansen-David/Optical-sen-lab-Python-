"""统一实验台：一个窗口里切换反射 / 双缝 / 条纹分析。

实验切换走头部「☰ 菜单」图标弹出的右侧菜单抽屉；每个实验的参数面板
塞进头部「⛭ 实验数据」图标弹出的右侧数据抽屉，画布占满整个窗口。
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation.gui.double_slit_app import DoubleSlitApp
from optical_lab.presentation.gui.fringe_analysis_app import FringeAnalysisApp
from optical_lab.presentation.gui.reflection_app import ReflectionApp
from optical_lab.presentation.gui.shell import (
    LabWindow,
    configure_tcl_library,
    enable_dpi_awareness,
)
from optical_lab.presentation.gui.theme import (
    ACCENT,
    BORDER,
    FONT_UI,
    INK,
    PANEL,
)

_EXPERIMENTS = {
    "reflection": ("反射定律", ReflectionApp),
    "double-slit": ("双缝干涉", DoubleSlitApp),
    "fringe-analysis": ("条纹分析", FringeAnalysisApp),
}


class LabApp:
    """共享窗口 + 右侧菜单抽屉里的实验切换。"""

    def __init__(
        self,
        root: tk.Tk,
        config: AppConfig = DEFAULT_CONFIG,
        *,
        initial_key: str = "reflection",
    ) -> None:
        self.root = root
        self.config = config
        if initial_key not in _EXPERIMENTS:
            raise ValueError(f"未知实验：{initial_key}")

        self.shell = LabWindow(
            root,
            title="Optical Lab · 实验台",
            subtitle="光学实验台",
            pill="LAB · v0.4",
            config=config,
            height=800,
            has_menu=True,
        )
        self.status = self.shell.status
        self._active_key: str | None = None
        self._build_menu_drawer()
        self._build_panels()
        self._bind()
        self._show(initial_key)

    def _build_menu_drawer(self) -> None:
        """菜单抽屉：实验列表 + 占位的登录入口。"""
        content = self.shell.menu_drawer.content
        ttk.Label(content, text="切换实验", style="Muted.TLabel").pack(anchor="w", pady=(0, 6))
        self._menu_buttons: dict[str, tk.Label] = {}
        for key, (title, _app) in _EXPERIMENTS.items():
            row = tk.Label(
                content,
                text=f"  {title}",
                bg=PANEL,
                fg=INK,
                font=(FONT_UI, 11),
                anchor="w",
                cursor="hand2",
                padx=10,
                pady=9,
            )
            row.pack(fill="x", pady=2)
            row.bind("<Button-1>", lambda _event, k=key: self._select(k))
            row.bind(
                "<Enter>",
                lambda _event, r=row, k=key: r.configure(
                    bg=BORDER if self._active_key != k else ACCENT
                ),
            )
            row.bind(
                "<Leave>",
                lambda _event, r=row, k=key: r.configure(
                    bg=ACCENT if self._active_key == k else PANEL
                ),
            )
            self._menu_buttons[key] = row
        ttk.Label(content, text="登录（待开发）", style="Muted.TLabel").pack(
            anchor="w", pady=(24, 0)
        )

        body = self.shell.body
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.content = ttk.Frame(body, style="Body.TFrame")
        self.content.grid(row=0, column=0, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

    def _build_panels(self) -> None:
        self._frames: dict[str, ttk.Frame] = {}
        self._apps: dict[str, ReflectionApp | DoubleSlitApp | FringeAnalysisApp] = {}
        for key, (_title, app_type) in _EXPERIMENTS.items():
            frame = ttk.Frame(self.content, style="Body.TFrame")
            frame.grid(row=0, column=0, sticky="nsew")
            frame.grid_remove()
            self._frames[key] = frame
            self._apps[key] = app_type(
                self.root,
                self.config,
                shell=self.shell,
                container=frame,
                embedded=True,
            )

    def _bind(self) -> None:
        self.root.bind("<Control-s>", lambda _event: self.active.save_image())
        self.root.bind("<Home>", lambda _event: self.active.reset())
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.shell.add_menu(
            save_command=lambda: self.active.save_image(),
            reset_command=lambda: self.active.reset(),
            reset_view_command=lambda: self.active.reset_view(),
            about_command=self._about,
            close_command=self._close,
        )

    def _select(self, key: str) -> None:
        """菜单抽屉里点某个实验：切换并收回菜单。"""
        self._show(key)
        self.shell.menu_drawer.hide()

    def _show(self, key: str) -> None:
        if key not in self._apps:
            raise KeyError(key)
        for frame in self._frames.values():
            frame.grid_remove()
        self._frames[key].grid()
        # 数据抽屉里只留当前实验的参数面板。
        for k, app in self._apps.items():
            if k == key:
                app.control_frame.pack(fill="both", expand=True)
            else:
                app.control_frame.pack_forget()
        self._active_key = key
        self._highlight_menu(key)
        self.active._render()

    def _highlight_menu(self, key: str) -> None:
        for k, row in self._menu_buttons.items():
            if k == key:
                row.configure(bg=ACCENT, fg="#ffffff")
            else:
                row.configure(bg=PANEL, fg=INK)

    @property
    def active(self) -> ReflectionApp | DoubleSlitApp | FringeAnalysisApp:
        if self._active_key is None:
            raise RuntimeError("没有激活的实验")
        return self._apps[self._active_key]

    @property
    def active_key(self) -> str:
        if self._active_key is None:
            raise RuntimeError("没有激活的实验")
        return self._active_key

    def _about(self) -> None:
        messagebox.showinfo(
            "关于 Optical Lab",
            "Optical Lab v0.4\n统一实验台\n\n"
            "当前实验："
            f"{_EXPERIMENTS[self.active_key][0]}\n"
            "架构：presentation → application → domain\n"
            "器材位置：Pose + MoveDevice",
            parent=self.root,
        )

    def _close(self) -> None:
        self.root.destroy()


def run_lab_app(
    config: AppConfig = DEFAULT_CONFIG,
    *,
    initial_key: str = "reflection",
) -> None:
    configure_tcl_library()
    enable_dpi_awareness()
    root = tk.Tk()
    LabApp(root, config, initial_key=initial_key)
    root.mainloop()


__all__ = ["LabApp", "run_lab_app"]
