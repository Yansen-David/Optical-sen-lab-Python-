"""反射定律实验台：一个可以直接运行的桌面应用。

界面只是外壳，所有物理与几何都来自
``optical_lab.application.reflection_engine.compute_reflection``。
"""

from __future__ import annotations

import contextlib
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from optical_lab.application.reflection_engine import (
    compute_reflection,
    compute_reflection_3d,
)
from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation.gui.shell import (
    LabWindow,
    configure_tcl_library,
    enable_dpi_awareness,
)
from optical_lab.presentation.gui.theme import (
    BG,
    BORDER,
    PANEL,
)
from optical_lab.presentation.plotting.ray import draw_reflection, save_reflection
from optical_lab.presentation.plotting.ray3d import draw_reflection_3d, save_reflection_3d
from optical_lab.presentation.plotting.style import apply_style
from optical_lab.scene import DEFAULT_WORLD

configure_tcl_library()


class ReflectionApp:
    """反射定律的桌面界面（Tkinter）。

    可以把 ``root`` 传进来（测试/嵌入），也可以直接用 :func:`run_reflection_app`
    创建一个独立窗口。
    """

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

        self.angle = tk.DoubleVar(value=45.0)
        self.azimuth = tk.DoubleVar(value=0.0)
        self.ray_length = tk.DoubleVar(value=config.ray_length)
        self.mirror_half_width = tk.DoubleVar(value=config.mirror_half_width)
        self.is_3d = tk.IntVar(value=1)

        self.angle_text = tk.StringVar(value="45.0°")
        self.azimuth_text = tk.StringVar(value="0°")
        self.ray_text = tk.StringVar(value=f"{config.ray_length:.1f}")
        self.mirror_text = tk.StringVar(value=f"{config.mirror_half_width:.1f}")
        self.meas_incident = tk.StringVar(value="—")
        self.meas_reflected = tk.StringVar(value="—")
        self.meas_in_dir = tk.StringVar(value="—")
        self.meas_out_dir = tk.StringVar(value="—")

        self.current_scene = None
        self._render_job: str | None = None
        self._last_angle = 45.0

        apply_style(config)
        if shell is None:
            shell = LabWindow(
                root,
                title="Optical Lab · 反射定律",
                subtitle="反射定律实验台",
                pill="REFLECTION · v0.1",
                config=config,
            )
        self.shell = shell
        self.container = container or shell.body
        self.status = shell.status
        self.controls = controls if controls is not None else shell.data_drawer.content
        self._build()
        self._render()

    # ------------------------------------------------------------------
    # 布局
    # ------------------------------------------------------------------
    def _build(self) -> None:
        self._build_body()
        if self.embedded:
            return
        self.shell.add_menu(
            save_command=self.save_image,
            reset_command=self.reset,
            reset_view_command=self.reset_view,
            about_command=self._about,
            close_command=self._close,
        )

        self.root.bind("<Control-s>", lambda _event: self.save_image())
        self.root.bind("<Home>", lambda _event: self.reset())
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _build_body(self) -> None:
        body = self.container
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        # 参数卡片全部挂到「实验数据」抽屉内容区，画布占满窗口。
        self.control_frame = tk.Frame(self.controls, bg=BG)
        self.control_frame.pack(fill="both", expand=True)
        self._build_angle_card(self.control_frame)
        self._build_view_card(self.control_frame)
        self._build_measure_card(self.control_frame)
        self._build_actions(self.control_frame)
        self._build_canvas(body)

    def _build_angle_card(self, parent: ttk.Frame) -> None:
        card = self._card(parent, "入射角", "拖动滑块，或输入 0 – 89 的数值")

        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x")
        ttk.Label(row, textvariable=self.angle_text, style="Value.TLabel").pack(side="left")
        ttk.Label(row, text="θi", style="Muted.TLabel").pack(side="left", padx=(6, 0), pady=(12, 0))

        self.spin = ttk.Spinbox(
            row,
            from_=0,
            to=89,
            increment=0.5,
            textvariable=self.angle,
            width=7,
            justify="right",
            command=self._commit_angle,
        )
        self.spin.pack(side="right", pady=(2, 0))
        self.spin.bind("<Return>", lambda _event: self._commit_angle())
        self.spin.bind("<FocusOut>", lambda _event: self._commit_angle())

        ttk.Scale(
            card,
            from_=0,
            to=89,
            variable=self.angle,
            command=self._on_angle_change,
            style="TScale",
        ).pack(fill="x", pady=(6, 2))

        ticks = tk.Frame(card, bg=PANEL)
        ticks.pack(fill="x")
        ttk.Label(ticks, text="0°", style="Muted.TLabel").pack(side="left")
        ttk.Label(ticks, text="89°", style="Muted.TLabel").pack(side="right")

    def _build_view_card(self, parent: ttk.Frame) -> None:
        card = self._card(parent, "视图", "只影响画布尺寸，不影响物理结果")
        self._slider_row(card, "光线长度", self.ray_length, self.ray_text, 2.0, 10.0)
        self._slider_row(card, "镜面半高", self.mirror_half_width, self.mirror_text, 3.0, 7.0)

    def _build_measure_card(self, parent: ttk.Frame) -> None:
        card = self._card(parent, "测量结果")
        rows = (
            ("入射角", self.meas_incident),
            ("反射角", self.meas_reflected),
            ("入射方向", self.meas_in_dir),
            ("反射方向", self.meas_out_dir),
        )
        for label, variable in rows:
            row = tk.Frame(card, bg=PANEL)
            row.pack(fill="x", pady=1)
            ttk.Label(row, text=label, style="Muted.TLabel").pack(side="left")
            ttk.Label(row, textvariable=variable, style="Measure.TLabel").pack(side="right")

    def _build_actions(self, parent: ttk.Frame) -> None:
        actions = tk.Frame(parent, bg=BG)
        actions.pack(fill="x", pady=(2, 0))
        ttk.Button(actions, text="重置", style="Secondary.TButton", command=self.reset).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(actions, text="保存图片", style="Primary.TButton", command=self.save_image).pack(
            side="left", fill="x", expand=True
        )

    def _build_canvas(self, body: ttk.Frame) -> None:
        shell = tk.Frame(body, bg=BORDER, padx=1, pady=1)
        shell.grid(row=0, column=0, sticky="nsew")

        card = tk.Frame(shell, bg=PANEL)
        card.pack(fill="both", expand=True)

        head = tk.Frame(card, bg=PANEL, padx=18, pady=12)
        head.pack(fill="x")
        ttk.Label(head, text="光路预览", style="Section.TLabel").pack(side="left")

        head_right = tk.Frame(head, bg=PANEL)
        head_right.pack(side="right")
        for label, value in (("2D", 0), ("3D", 1)):
            ttk.Radiobutton(
                head_right,
                text=label,
                value=value,
                variable=self.is_3d,
                command=self._on_mode_change,
                style="Mode.Toolbutton",
            ).pack(side="left")

        tk.Frame(card, bg=BORDER, height=1).pack(fill="x")

        controls = tk.Frame(card, bg=PANEL, padx=18, pady=6)
        controls.pack(fill="x")
        ttk.Label(controls, text="方位角", style="Muted.TLabel").pack(side="left")
        self.azimuth_scale = ttk.Scale(
            controls,
            from_=0,
            to=360,
            variable=self.azimuth,
            command=self._on_azimuth_change,
            style="TScale",
        )
        self.azimuth_scale.pack(side="left", fill="x", expand=True, padx=(8, 8))
        ttk.Label(
            controls,
            textvariable=self.azimuth_text,
            style="Measure.TLabel",
            width=6,
            anchor="e",
        ).pack(side="left")

        self.fig = Figure(figsize=(7.2, 4.6), dpi=100, facecolor=PANEL, layout="constrained")
        self.ax = self.fig.add_subplot(111, projection="3d")
        self.canvas = FigureCanvasTkAgg(self.fig, master=card)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=PANEL, highlightthickness=0)
        widget.pack(fill="both", expand=True, padx=10, pady=(8, 10))

    # ------------------------------------------------------------------
    # 组件辅助
    # ------------------------------------------------------------------
    @staticmethod
    def _card(parent: tk.Misc, title: str, hint: str = "") -> tk.Frame:
        shell = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        shell.pack(fill="x", pady=(0, 6))

        card = tk.Frame(shell, bg=PANEL, padx=14, pady=10)
        card.pack(fill="both", expand=True)

        ttk.Label(card, text=title, style="Section.TLabel").pack(anchor="w")
        if hint:
            ttk.Label(card, text=hint, style="Muted.TLabel").pack(anchor="w", pady=(1, 6))
        else:
            tk.Frame(card, height=6, bg=PANEL).pack()
        return card

    def _slider_row(
        self,
        parent: tk.Frame,
        label: str,
        variable: tk.DoubleVar,
        text_variable: tk.StringVar,
        low: float,
        high: float,
    ) -> None:
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text=label, style="Muted.TLabel").pack(side="left")
        ttk.Label(row, textvariable=text_variable, style="Measure.TLabel").pack(side="right")
        ttk.Scale(
            parent,
            from_=low,
            to=high,
            variable=variable,
            command=self._on_layout_change,
            style="TScale",
        ).pack(fill="x", pady=(1, 0))

    # ------------------------------------------------------------------
    # 交互
    # ------------------------------------------------------------------
    def _current_config(self) -> AppConfig:
        return replace(
            self.config,
            ray_length=float(self.ray_length.get()),
            mirror_half_width=float(self.mirror_half_width.get()),
        )

    def _on_angle_change(self, _value: str | None = None) -> None:
        self._request_render()

    def _on_layout_change(self, _value: str | None = None) -> None:
        self._request_render()

    def _on_azimuth_change(self, _value: str | None = None) -> None:
        self._request_render()

    def _on_mode_change(self) -> None:
        if self._render_job is not None:
            with contextlib.suppress(tk.TclError):
                self.root.after_cancel(self._render_job)
            self._render_job = None

        self.fig.clear()
        if self.is_3d.get():
            self.ax = self.fig.add_subplot(111, projection="3d")
            self.azimuth_scale.state(["!disabled"])
        else:
            self.ax = self.fig.add_subplot(111)
            self.azimuth_scale.state(["disabled"])
        self.canvas.draw_idle()
        self._render(reset_view=True)

    def _commit_angle(self) -> None:
        try:
            value = float(self.angle.get())
        except (tk.TclError, ValueError):
            self.angle.set(self._last_angle)
            self.status.set("角度必须是 0 – 89 之间的数字")
            return
        self.set_angle(value)

    def set_angle(self, value: float) -> None:
        """设置角度并立即重绘（供测试或外部代码调用）。"""
        self.angle.set(max(0.0, min(89.0, round(float(value), 1))))
        self._render()

    def set_azimuth(self, value: float) -> None:
        """设置方位角并立即重绘（供测试或外部代码调用）。"""
        self.azimuth.set(float(value) % 360.0)
        self._render()

    def set_mode(self, is_3d: bool) -> None:
        """切换 2D / 3D 视图。"""
        if bool(is_3d) == bool(self.is_3d.get()):
            self._render(reset_view=True)
            return
        self.is_3d.set(1 if is_3d else 0)
        self._on_mode_change()

    def reset(self) -> None:
        self.angle.set(45.0)
        self.ray_length.set(self.config.ray_length)
        self.mirror_half_width.set(self.config.mirror_half_width)
        self.azimuth.set(0.0)
        if not self.is_3d.get():
            self.is_3d.set(1)
            self._on_mode_change()
        else:
            self._render(reset_view=True)

    def reset_view(self) -> None:
        self._render(reset_view=True)

    def _request_render(self) -> None:
        if self._render_job is not None:
            self.root.after_cancel(self._render_job)
        self._render_job = self.root.after(25, self._render)

    def _render(self, *, reset_view: bool = False) -> None:
        self._render_job = None
        try:
            angle = round(float(self.angle.get()), 1)
            azimuth = round(float(self.azimuth.get()) % 360.0, 1)
            config = self._current_config()
            if self.is_3d.get():
                scene = compute_reflection_3d(angle, azimuth, config, self.world)
            else:
                scene = compute_reflection(angle, config, self.world)
        except (tk.TclError, TypeError, ValueError) as exc:
            self.status.set(f"参数错误：{exc}")
            return

        self.current_scene = scene
        self._last_angle = angle
        self.angle.set(angle)
        self.azimuth.set(azimuth)

        if self.is_3d.get():
            draw_reflection_3d(self.ax, scene, config, world=self.world, reset_view=reset_view)
        else:
            draw_reflection(self.ax, scene, config, world=self.world)
        self.canvas.draw_idle()

        result = scene.result
        self.angle_text.set(f"{angle:.1f}°")
        self.azimuth_text.set(f"{azimuth:.0f}°")
        self.ray_text.set(f"{config.ray_length:.1f}")
        self.mirror_text.set(f"{config.mirror_half_width:.1f}")
        self.meas_incident.set(f"{result.setup.incident_deg:.1f}°")
        self.meas_reflected.set(f"{result.reflected_deg:.1f}°")
        self.meas_in_dir.set(_format_vector(result.incident_direction))
        self.meas_out_dir.set(_format_vector(result.reflected_direction))

        status = (
            f"就绪  ·  入射角 {result.setup.incident_deg:.1f}°"
            f"  ·  反射角 {result.reflected_deg:.1f}°"
        )
        if self.is_3d.get():
            status += f"  ·  方位角 {azimuth:.0f}°"
        self.status.set(status)

    # ------------------------------------------------------------------
    # 命令
    # ------------------------------------------------------------------
    def save_image(self) -> None:
        if self.current_scene is None:
            return
        angle = self.current_scene.result.setup.incident_deg
        is_3d = self.is_3d.get()
        azimuth = float(self.azimuth.get()) % 360.0
        initial = (
            f"reflection3d_{angle:.1f}deg_az{azimuth:.0f}.png"
            if is_3d
            else f"reflection_{angle:.1f}deg.png"
        )
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="保存光路图",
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
            saver = save_reflection_3d if is_3d else save_reflection
            saver(
                self.current_scene,
                path,
                self._current_config(),
                world=self.world,
            )
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc), parent=self.root)
            return
        self.status.set(f"已保存：{Path(path).name}")

    def _about(self) -> None:
        messagebox.showinfo(
            "关于 Optical Lab",
            "Optical Lab v0.1\n反射定律实验台（2D / 3D）\n\n"
            "计算引擎：optical_lab.application.reflection_engine\n"
            "渲染：matplotlib",
            parent=self.root,
        )

    def _close(self) -> None:
        if self._render_job is not None:
            with contextlib.suppress(tk.TclError):
                self.root.after_cancel(self._render_job)
            self._render_job = None
        self.root.destroy()


def _format_vector(vector: tuple[float, ...]) -> str:
    return "(" + ", ".join(f"{value:.3f}" for value in vector) + ")"


def run_reflection_app(config: AppConfig = DEFAULT_CONFIG) -> None:
    """启动反射定律桌面应用（阻塞直到窗口关闭）。"""
    configure_tcl_library()
    enable_dpi_awareness()
    root = tk.Tk()
    ReflectionApp(root, config)
    root.mainloop()


__all__ = ["ReflectionApp", "run_reflection_app"]
