"""双缝干涉实验台：参数 + 装置位置 + 2D/3D 预览。

所有位置修改都通过 ``MoveDevice`` 更新 ``DoubleSlitRig``；Tk 变量只是
输入框的显示，不是位置的事实来源。
"""

from __future__ import annotations

import contextlib
import math
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from optical_lab.application.double_slit_rig import (
    default_double_slit_rig,
)
from optical_lab.application.move_device import MoveDevice, move_device
from optical_lab.application.presets import DOUBLE_SLIT_PRESETS, preset_by_title
from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation.gui.shell import (
    LabWindow,
    configure_tcl_library,
    enable_dpi_awareness,
)
from optical_lab.presentation.gui.theme import BG
from optical_lab.presentation.plotting.fringe import (
    draw_double_slit,
    draw_double_slit_3d,
    save_double_slit,
    save_double_slit_3d,
)
from optical_lab.presentation.plotting.style import apply_style
from optical_lab.scene import DEFAULT_WORLD

_DEVICES = (
    ("source", "光源"),
    ("slits", "双缝板"),
    ("screen", "光屏"),
)


class DoubleSlitApp:
    def __init__(
        self,
        root: tk.Tk,
        config: AppConfig = DEFAULT_CONFIG,
        *,
        shell: LabWindow | None = None,
        container: tk.Misc | None = None,
        controls: tk.Misc | None = None,
        embedded: bool = False,
    ) -> None:
        self.root = root
        self.config = config
        self.world = DEFAULT_WORLD
        self.embedded = embedded
        self.rig = default_double_slit_rig(self.world)
        self.pattern = self.rig.pattern(self.world)

        self.mode = tk.IntVar(value=0)  # 0=2D, 1=3D
        self.wavelength_nm = tk.DoubleVar(value=self.rig.wavelength_m * 1e9)
        self.slit_spacing_mm = tk.DoubleVar(value=self.rig.slit_plate.spec.slit_spacing_m * 1e3)
        self.preset_title = tk.StringVar(value="标准双缝")
        self.pos_vars: dict[str, tuple[tk.StringVar, tk.StringVar]] = {}
        self.measure_l = tk.StringVar(value="—")
        self.measure_fringe = tk.StringVar(value="—")
        self.measure_screen = tk.StringVar(value="—")

        self._drag_id: str | None = None
        self._render_job: str | None = None

        apply_style(config)
        if shell is None:
            shell = LabWindow(
                root,
                title="Optical Lab · 双缝干涉",
                subtitle="双缝干涉实验台",
                pill="DOUBLE SLIT · v0.2",
                config=config,
            )
        self.shell = shell
        self.container = container or shell.body
        self.status = shell.status
        self.controls = controls if controls is not None else shell.data_drawer.content
        self._build()
        self._sync_vars()
        self._render()

    # ------------------------------------------------------------------
    # 布局
    # ------------------------------------------------------------------
    def _build(self) -> None:
        body = self.container
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        # 参数卡片全部挂到「实验数据」抽屉内容区，画布占满窗口。
        self.control_frame = tk.Frame(self.controls, bg=BG)
        self.control_frame.pack(fill="both", expand=True)
        self._build_parameter_card(self.control_frame)
        self._build_position_card(self.control_frame)
        self._build_measure_card(self.control_frame)
        self._build_actions(self.control_frame)
        self._build_canvas(body)

        if self.embedded:
            return
        self.root.bind("<Control-s>", lambda _event: self.save_image())
        self.root.bind("<Home>", lambda _event: self.reset())
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.shell.add_menu(
            save_command=self.save_image,
            reset_command=self.reset,
            reset_view_command=self.reset_view,
            about_command=self._about,
            close_command=self._close,
        )

    def _build_parameter_card(self, parent: ttk.Frame) -> None:
        card = self.shell.card(parent, "双缝参数", "波长 / 缝距，修改后立即重算")
        self._spin_row(card, "波长 (nm)", self.wavelength_nm, 380, 780, 5, self._commit_params)
        self._spin_row(
            card, "缝距 (mm)", self.slit_spacing_mm, 0.05, 2.0, 0.05, self._commit_params
        )

        row = tk.Frame(card, bg="#ffffff")
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="预设", style="Muted.TLabel").pack(side="left")
        self.preset_box = ttk.Combobox(
            row,
            textvariable=self.preset_title,
            values=[preset.title for preset in DOUBLE_SLIT_PRESETS.values()],
            state="readonly",
            width=11,
        )
        self.preset_box.pack(side="right")
        self.preset_box.bind("<<ComboboxSelected>>", self._load_preset)

    def _build_position_card(self, parent: ttk.Frame) -> None:
        card = self.shell.card(
            parent,
            "装置位置",
            "可直接拖动 2D 图中的装置；也可输入 x / z",
        )
        head = tk.Frame(card, bg="#ffffff")
        head.pack(fill="x", pady=(0, 2))
        ttk.Label(head, text="器材", style="Muted.TLabel").pack(side="left")
        ttk.Label(head, text="z", style="Muted.TLabel", width=7).pack(side="right", padx=(0, 4))
        ttk.Label(head, text="x", style="Muted.TLabel", width=7).pack(side="right")

        for device_id, label in _DEVICES:
            row = tk.Frame(card, bg="#ffffff")
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, style="Muted.TLabel").pack(side="left")
            x_var = tk.StringVar()
            z_var = tk.StringVar()
            z_entry = ttk.Entry(row, textvariable=z_var, width=7, justify="right")
            z_entry.pack(side="right", padx=(0, 4))
            x_entry = ttk.Entry(row, textvariable=x_var, width=7, justify="right")
            x_entry.pack(side="right")
            for entry in (x_entry, z_entry):
                entry.bind("<Return>", lambda _event, key=device_id: self._commit_position(key))
                entry.bind("<FocusOut>", lambda _event, key=device_id: self._commit_position(key))
            self.pos_vars[device_id] = (x_var, z_var)

    def _build_measure_card(self, parent: ttk.Frame) -> None:
        card = self.shell.card(parent, "测量结果")
        for label, variable in (
            ("缝屏距离 L", self.measure_l),
            ("条纹间距", self.measure_fringe),
            ("光屏尺寸", self.measure_screen),
        ):
            row = tk.Frame(card, bg="#ffffff")
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=label, style="Muted.TLabel").pack(side="left")
            ttk.Label(row, textvariable=variable, style="Measure.TLabel").pack(side="right")

    def _build_actions(self, parent: ttk.Frame) -> None:
        actions = tk.Frame(parent, bg="#eef2f7")
        actions.pack(fill="x", pady=(2, 0))
        ttk.Button(actions, text="重置", style="Secondary.TButton", command=self.reset).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(actions, text="保存图片", style="Primary.TButton", command=self.save_image).pack(
            side="left", fill="x", expand=True
        )

    def _build_canvas(self, body: ttk.Frame) -> None:
        shell = tk.Frame(body, bg="#dbe3ec", padx=1, pady=1)
        shell.grid(row=0, column=0, sticky="nsew")
        card = tk.Frame(shell, bg="#ffffff")
        card.pack(fill="both", expand=True)

        head = tk.Frame(card, bg="#ffffff", padx=18, pady=12)
        head.pack(fill="x")
        ttk.Label(head, text="光路预览", style="Section.TLabel").pack(side="left")
        right = tk.Frame(head, bg="#ffffff")
        right.pack(side="right")
        for label, value in (("2D", 0), ("3D", 1)):
            ttk.Radiobutton(
                right,
                text=label,
                value=value,
                variable=self.mode,
                command=self._on_mode_change,
                style="Mode.Toolbutton",
            ).pack(side="left")

        tk.Frame(card, bg="#dbe3ec", height=1).pack(fill="x")
        self.fig = Figure(figsize=(7.2, 4.6), dpi=100, facecolor="#ffffff", layout="constrained")
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=card)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg="#ffffff", highlightthickness=0)
        widget.pack(fill="both", expand=True, padx=10, pady=(8, 10))

        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("button_release_event", self._on_release)

    def _spin_row(self, parent, label, variable, low, high, increment, command) -> None:
        row = tk.Frame(parent, bg="#ffffff")
        row.pack(fill="x", pady=(2, 0))
        ttk.Label(row, text=label, style="Muted.TLabel").pack(side="left")
        spin = ttk.Spinbox(
            row,
            from_=low,
            to=high,
            increment=increment,
            textvariable=variable,
            width=8,
            justify="right",
            command=command,
        )
        spin.pack(side="right")
        spin.bind("<Return>", lambda _event: command())
        spin.bind("<FocusOut>", lambda _event: command())

    # ------------------------------------------------------------------
    # 状态同步
    # ------------------------------------------------------------------
    def _sync_vars(self) -> None:
        for device_id, (x_var, z_var) in self.pos_vars.items():
            device = self.rig.devices[device_id]
            x_var.set(f"{device.pose.position[0]:.2f}")
            z_var.set(f"{device.pose.position[2]:.2f}")
        self.wavelength_nm.set(round(self.rig.wavelength_m * 1e9, 2))
        self.slit_spacing_mm.set(round(self.rig.slit_plate.spec.slit_spacing_m * 1e3, 3))

        geometry = self.pattern.geometry
        slit_mid = (
            (geometry.slit_a[0] + geometry.slit_b[0]) / 2.0,
            (geometry.slit_a[1] + geometry.slit_b[1]) / 2.0,
            (geometry.slit_a[2] + geometry.slit_b[2]) / 2.0,
        )
        distance = math.dist(geometry.screen_center, slit_mid)
        fringe = geometry.wavelength_m * distance / geometry.slit_spacing_m
        self.measure_l.set(f"{distance:.2f} m")
        self.measure_fringe.set(f"{fringe * 1e3:.3f} mm")
        self.measure_screen.set(
            f"{geometry.screen_width_m * 1e3:.0f} × {geometry.screen_height_m * 1e3:.0f} mm"
        )

    # ------------------------------------------------------------------
    # 参数 / 位置
    # ------------------------------------------------------------------
    def _load_preset(self, _event=None) -> None:
        try:
            preset = preset_by_title(self.preset_title.get())
            self.rig = preset.build(self.world)
            self.pattern = self.rig.pattern(self.world)
        except (KeyError, ValueError) as exc:
            self.status.set(f"预设错误：{exc}")
            return
        self._sync_vars()
        self._render(reset_view=True)

    def _commit_params(self) -> None:
        try:
            rig = self.rig.with_wavelength(float(self.wavelength_nm.get()))
            rig = rig.with_slit_spacing(float(self.slit_spacing_mm.get()))
            pattern = rig.pattern(self.world)
        except (tk.TclError, ValueError) as exc:
            self.status.set(f"参数错误：{exc}")
            self._sync_vars()
            return
        self.rig = rig
        self.pattern = pattern
        self._sync_vars()
        self._render()

    def _commit_position(self, device_id: str) -> None:
        x_var, z_var = self.pos_vars[device_id]
        try:
            x = float(x_var.get())
            z = float(z_var.get())
            self._apply_move(device_id, x, z)
        except (tk.TclError, ValueError, KeyError) as exc:
            self.status.set(f"位置错误：{exc}")
            self._sync_vars()

    def _apply_move(self, device_id: str, x: float, z: float) -> bool:
        try:
            devices = move_device(
                self.rig.devices,
                MoveDevice(device_id=device_id, x=x, z=z),
                self.world,
            )
            self.rig = self.rig.with_devices(devices)
            self.pattern = self.rig.pattern(self.world)
        except (ValueError, KeyError) as exc:
            self.status.set(f"位置错误：{exc}")
            return False

        self._sync_vars()
        self._render()
        return True

    # ------------------------------------------------------------------
    # 鼠标拖动（仅 2D）
    # ------------------------------------------------------------------
    def _on_press(self, event) -> None:
        if self.mode.get() != 0 or event.button != 1 or event.x is None:
            return
        best = None
        best_distance = 28.0
        for device_id, device in self.rig.devices.items():
            px, py = self.ax.transData.transform((device.pose.position[0], device.pose.position[1]))
            distance = math.hypot(event.x - px, event.y - py)
            if distance < best_distance:
                best_distance = distance
                best = device_id
        self._drag_id = best

    def _on_motion(self, event) -> None:
        if self._drag_id is None or event.xdata is None or self.mode.get() != 0:
            return
        x = round(float(event.xdata), 2)
        device = self.rig.devices[self._drag_id]
        self._apply_move(self._drag_id, x, device.pose.position[2])

    def _on_release(self, _event) -> None:
        self._drag_id = None

    # ------------------------------------------------------------------
    # 渲染
    # ------------------------------------------------------------------
    def _on_mode_change(self) -> None:
        self._drag_id = None
        self.fig.clear()
        if self.mode.get():
            self.ax = self.fig.add_subplot(111, projection="3d")
            self.status.set("3D 视图 · 位置请用左侧数字输入（2D 可拖动）")
        else:
            self.ax = self.fig.add_subplot(111)
        self.canvas.draw_idle()
        self._render(reset_view=True)

    def _render(self, *, reset_view: bool = False) -> None:
        if self.mode.get():
            draw_double_slit_3d(
                self.ax,
                self.pattern,
                self.config,
                world=self.world,
                rig=self.rig,
                reset_view=reset_view,
            )
        else:
            draw_double_slit(
                self.ax,
                self.pattern,
                self.config,
                world=self.world,
                rig=self.rig,
            )
        self.canvas.draw_idle()
        self.status.set(
            f"就绪  ·  L = {self.measure_l.get()}"
            f"  ·  条纹间距 {self.measure_fringe.get()}"
            f"  ·  {'3D' if self.mode.get() else '2D'}"
        )

    # ------------------------------------------------------------------
    # 命令
    # ------------------------------------------------------------------
    def reset(self) -> None:
        self._drag_id = None
        self.rig = default_double_slit_rig(self.world)
        self.pattern = self.rig.pattern(self.world)
        self.preset_title.set("标准双缝")
        if self.mode.get():
            self.mode.set(0)
            self.fig.clear()
            self.ax = self.fig.add_subplot(111)
        self._sync_vars()
        self._render(reset_view=True)

    def reset_view(self) -> None:
        self._render(reset_view=True)

    def save_image(self) -> None:
        is_3d = bool(self.mode.get())
        initial = "double_slit_3d.png" if is_3d else "double_slit_2d.png"
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="保存双缝光路图",
            defaultextension=".png",
            initialfile=initial,
            filetypes=[
                ("PNG 图片", "*.png"),
                ("PDF 文档", "*.pdf"),
                ("SVG 矢量图", "*.svg"),
            ],
        )
        if not path:
            return
        try:
            saver = save_double_slit_3d if is_3d else save_double_slit
            saver(
                self.pattern,
                path,
                self.config,
                world=self.world,
                rig=self.rig,
            )
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc), parent=self.root)
            return
        self.status.set(f"已保存：{Path(path).name}")

    def _about(self) -> None:
        messagebox.showinfo(
            "关于 Optical Lab",
            "Optical Lab v0.2\n双缝干涉实验台（2D / 3D）\n\n"
            "装置位置：Pose + MoveDevice\n"
            "物理引擎：application.double_slit_rig\n"
            "渲染：rendering（matplotlib）",
            parent=self.root,
        )

    def _close(self) -> None:
        if self._render_job is not None:
            with contextlib.suppress(tk.TclError):
                self.root.after_cancel(self._render_job)
        self.root.destroy()


def run_double_slit_app(config: AppConfig = DEFAULT_CONFIG) -> None:
    configure_tcl_library()
    enable_dpi_awareness()
    root = tk.Tk()
    DoubleSlitApp(root, config)
    root.mainloop()


__all__ = ["DoubleSlitApp", "run_double_slit_app"]
