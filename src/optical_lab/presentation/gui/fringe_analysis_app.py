"""条纹图像分析页：打开图片 → 提取剖面 → 推理条纹间距。

只做"界面"：图片读取、显示、结果展示都调
``optical_lab.analysis.inference`` 的公开函数；本模块不写任何
信号处理逻辑。真实照片大多没有 mm/px 标定，结果只报像素，
用户填了标定（每像素多少毫米）后才换算成毫米。
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from PIL import Image, UnidentifiedImageError

from optical_lab.analysis.inference import ProfileAnalysis, analyze_image, find_checkpoint
from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation.gui.shell import (
    LabWindow,
    configure_tcl_library,
    enable_dpi_awareness,
)
from optical_lab.presentation.gui.theme import ACCENT, BORDER, MUTED, PANEL
from optical_lab.presentation.plotting.style import apply_style

configure_tcl_library()

_IMAGE_FILETYPES = [
    ("图片", "*.png *.jpg *.jpeg *.tif *.tiff *.bmp"),
    ("所有文件", "*.*"),
]
_MAX_SIDE = 2400  # 太大的图先缩一下，画布够用就行
_BAND_RATIO = 0.35  # 与 inference.prepare_image_profile 默认一致
_METHOD_CN = {"cnn": "CNN", "autocorrelation": "自相关基线", "peaks": "峰位法", "none": "未检出"}


class FringeAnalysisApp:
    """条纹图像分析页面（嵌入 LabApp 或独立窗口）。"""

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
        self.embedded = embedded

        self.image_path: Path | None = None
        self.gray: np.ndarray | None = None
        self.profile: np.ndarray | None = None
        self.result: ProfileAnalysis | None = None

        self.dx_text = tk.StringVar(value="")
        self.path_line = tk.StringVar(value="未打开图片")
        self.result_line = tk.StringVar(value="尚未分析")
        self.detail_line = tk.StringVar(value="打开一张条纹照片后会自动分析")
        self.note_line = tk.StringVar(value="")

        apply_style(config)
        if shell is None:
            shell = LabWindow(
                root,
                title="Optical Lab · 条纹分析",
                subtitle="条纹图像分析",
                pill="ANALYSIS · v0.1",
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
        self.control_frame = tk.Frame(self.controls, bg=PANEL)
        self.control_frame.pack(fill="both", expand=True)

        self._build_image_card(self.control_frame)
        self._build_calib_card(self.control_frame)
        self._build_result_card(self.control_frame)
        self._build_actions(self.control_frame)
        self._build_canvas(body)

    def _build_image_card(self, parent: ttk.Frame) -> None:
        card = self._card(parent, "条纹图片", "支持 png / jpg / tif / bmp")
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="打开图片…", style="Primary.TButton", command=self._open_image).pack(
            side="left"
        )
        ttk.Button(row, text="重新分析", style="Secondary.TButton", command=self._analyze).pack(
            side="left", padx=(8, 0)
        )
        ttk.Label(card, textvariable=self.path_line, style="Muted.TLabel", wraplength=240).pack(
            anchor="w", pady=(6, 0)
        )

    def _build_calib_card(self, parent: ttk.Frame) -> None:
        card = self._card(
            parent,
            "标定（可选）",
            "每像素多少毫米；照片带标尺时才填",
        )
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        ttk.Entry(row, textvariable=self.dx_text, width=8, style="TSpinbox").pack(side="left")
        ttk.Label(row, text=" mm / 像素", style="Muted.TLabel").pack(side="left", padx=(6, 0))
        ttk.Button(row, text="套用", style="Secondary.TButton", command=self._analyze).pack(
            side="right"
        )

    def _build_result_card(self, parent: ttk.Frame) -> None:
        card = self._card(parent, "测量结果", "")
        ttk.Label(card, textvariable=self.result_line, style="Value.TLabel").pack(anchor="w")
        ttk.Label(card, textvariable=self.detail_line, style="Muted.TLabel", wraplength=300).pack(
            anchor="w", pady=(4, 0)
        )
        ttk.Label(card, textvariable=self.note_line, style="Muted.TLabel", wraplength=300).pack(
            anchor="w", pady=(2, 0)
        )

    def _build_actions(self, parent: ttk.Frame) -> None:
        card = self._card(parent, "输出", "保存当前分析图 / 清空重来")
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="保存图片…", style="Secondary.TButton", command=self.save_image).pack(
            side="left"
        )
        ttk.Button(row, text="清空", style="Secondary.TButton", command=self.reset).pack(
            side="left", padx=(8, 0)
        )

    def _build_canvas(self, parent: ttk.Frame) -> None:
        # body 里只有画布一列，卡片已全部搬进右侧数据抽屉。
        shell = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        shell.grid(row=0, column=0, sticky="nsew")
        card = tk.Frame(shell, bg=PANEL, padx=14, pady=10)
        card.pack(fill="both", expand=True)
        ttk.Label(card, text="原图 + 剖面", style="Section.TLabel").pack(anchor="w")
        ttk.Label(
            card,
            text="黄色虚线框是取平均的中央横带，红点是检出的亮纹峰",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(1, 6))
        self.fig = Figure(figsize=(7.4, 5.2), dpi=100, facecolor=PANEL, layout="constrained")
        self.ax_img = self.fig.add_subplot(2, 1, 1)
        self.ax_prof = self.fig.add_subplot(2, 1, 2)
        self.canvas = FigureCanvasTkAgg(self.fig, master=card)
        widget = self.canvas.get_tk_widget()
        widget.configure(bg=PANEL, highlightthickness=0)
        widget.pack(fill="both", expand=True, padx=10, pady=(8, 10))

    @staticmethod
    def _card(parent: tk.Misc, title: str, hint: str = "") -> tk.Frame:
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

    # ------------------------------------------------------------------
    # 数据流
    # ------------------------------------------------------------------
    def _parse_dx_m(self) -> float | None:
        text = self.dx_text.get().strip()
        if not text:
            return None
        try:
            value = float(text)
        except ValueError:
            raise ValueError(f"标定必须是数字，收到 {text!r}") from None
        if value <= 0:
            raise ValueError("标定必须大于 0")
        return value / 1000.0  # mm/px → m/px

    def _open_image(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title="打开条纹图片",
            filetypes=_IMAGE_FILETYPES,
        )
        if not path:
            return
        try:
            with Image.open(path) as image:
                image.load()
                if max(image.size) > _MAX_SIDE:
                    image.thumbnail((_MAX_SIDE, _MAX_SIDE), Image.Resampling.LANCZOS)
                self.gray = np.asarray(image.convert("L"), dtype=float) / 255.0
        except (OSError, UnidentifiedImageError) as exc:
            messagebox.showerror("打不开图片", f"{exc}", parent=self.root)
            return
        self.image_path = Path(path)
        self.path_line.set(self.image_path.name)
        self.status.set(f"已打开：{self.image_path.name}")
        self._analyze()

    def _analyze(self) -> None:
        if self.gray is None:
            messagebox.showinfo("没有图片", "请先打开一张条纹照片。", parent=self.root)
            return
        try:
            dx_m = self._parse_dx_m()
        except ValueError as exc:
            messagebox.showerror("标定错误", str(exc), parent=self.root)
            return
        try:
            model_path = find_checkpoint()
            self.profile, self.result = analyze_image(
                self.gray,
                dx_m=dx_m,
                model_path=model_path,
            )
        except Exception as exc:  # noqa: BLE001 - 推理失败原因很多，都要弹给用户
            messagebox.showerror("分析失败", f"{exc}", parent=self.root)
            self.status.set("分析失败")
            return
        self._update_labels()
        self._render()
        self.status.set(f"分析完成 · 方法 {_METHOD_CN.get(self.result.method, self.result.method)}")

    def _update_labels(self) -> None:
        assert self.result is not None
        result = self.result
        method_cn = _METHOD_CN.get(result.method, result.method)
        if not result.valid:
            self.result_line.set("未检出条纹（无法测量）")
            self.detail_line.set(f"方法 {method_cn}  ·  检测到 {result.n_peaks} 个峰")
        elif result.spacing_m is not None:
            self.result_line.set(f"Δy = {result.spacing_m * 1000:.4f} mm")
            self.detail_line.set(
                f"{result.spacing_px:.2f} px  ·  方法 {method_cn}  ·  检测到 {result.n_peaks} 个峰"
            )
        else:
            self.result_line.set(f"Δy = {result.spacing_px:.2f} px")
            self.detail_line.set(
                f"无 mm/px 标定  ·  方法 {method_cn}  ·  检测到 {result.n_peaks} 个峰"
            )
        self.note_line.set(result.note or "—")

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def _render(self) -> None:
        self.fig.clear()
        self.ax_img = self.fig.add_subplot(2, 1, 1)
        self.ax_prof = self.fig.add_subplot(2, 1, 2)
        if self.gray is None:
            for axis, text in (
                (self.ax_img, "请先打开一张条纹照片"),
                (self.ax_prof, "打开图片后这里显示剖面与峰位置"),
            ):
                axis.set_facecolor("#f4f7fb")
                axis.text(
                    0.5, 0.5, text, ha="center", va="center", color=MUTED, transform=axis.transAxes
                )
                axis.set_xticks([])
                axis.set_yticks([])
            self.canvas.draw_idle()
            return

        height, width = self.gray.shape
        self.ax_img.imshow(self.gray, cmap="gray", aspect="auto")
        band = max(1, int(round(height * _BAND_RATIO)))
        top = (height - band) // 2
        self.ax_img.add_patch(
            Rectangle(
                (0, top),
                width,
                band,
                fill=False,
                edgecolor="#f59e0b",
                linewidth=1.4,
                zorder=3,
            )
        )
        self.ax_img.set_title("原图（黄框 = 取平均的中央横带）")
        self.ax_img.set_xlabel("像素")

        if self.profile is not None:
            x = np.arange(self.profile.size)
            self.ax_prof.plot(x, self.profile, color="#0f172a", lw=1.0, label="剖面")
            if self.result is not None and self.result.n_peaks >= 2:
                peaks = np.asarray(self.result.peak_positions)
                self.ax_prof.plot(
                    peaks,
                    self.profile[peaks],
                    "o",
                    color="#e11d48",
                    ms=4,
                    zorder=3,
                    label="亮纹峰",
                )
                self._draw_spacing_arrow(peaks, self.result.spacing_px)
            if self.result is not None and not self.result.valid:
                self.ax_prof.text(
                    0.5,
                    0.5,
                    "没有周期性条纹，无法测量",
                    ha="center",
                    va="center",
                    color=MUTED,
                    fontsize=11,
                    transform=self.ax_prof.transAxes,
                )
            self.ax_prof.legend(loc="upper right", framealpha=0.9, fontsize=8)
        self.ax_prof.set_title("1D 剖面与峰位置")
        self.ax_prof.set_xlabel("像素")
        self.ax_prof.set_ylabel("灰度（归一化）")
        self.canvas.draw_idle()

    def _draw_spacing_arrow(self, peaks: np.ndarray, spacing_px: float) -> None:
        if self.profile is None or not np.isfinite(spacing_px) or spacing_px <= 0:
            return
        x0 = float(peaks[0])
        x1 = min(x0 + spacing_px, float(self.profile.size - 1))
        if x1 - x0 < 1.0:
            return
        y0 = float(np.nanmax(self.profile)) * 1.06
        span = float(np.nanmax(self.profile) - np.nanmin(self.profile))
        self.ax_prof.annotate(
            "",
            xy=(x1, y0),
            xytext=(x0, y0),
            arrowprops=dict(arrowstyle="<->", color=ACCENT, lw=1.6),
        )
        self.ax_prof.text(
            (x0 + x1) / 2,
            y0 + span * 0.06,
            f"Δ ≈ {x1 - x0:.2f} px",
            ha="center",
            va="bottom",
            color=ACCENT,
            fontsize=9,
            fontweight="bold",
        )
        # 给标注留出顶部空间，否则 "Δ ≈ ..." 会压在子图标题上。
        low, high = self.ax_prof.get_ylim()
        self.ax_prof.set_ylim(low, max(high, y0 + span * 0.22))

    # ------------------------------------------------------------------
    # 命令
    # ------------------------------------------------------------------
    def save_image(self) -> None:
        if self.gray is None:
            messagebox.showinfo("没有图片", "先打开图片再保存。", parent=self.root)
            return
        path = filedialog.asksaveasfilename(
            parent=self.root,
            title="保存分析图",
            defaultextension=".png",
            initialfile="fringe_analysis.png",
            filetypes=[
                ("PNG 图片", "*.png"),
                ("PDF 文档", "*.pdf"),
                ("SVG 矢量图", "*.svg"),
            ],
        )
        if not path:
            return
        try:
            self.fig.savefig(path, dpi=self.config.dpi, facecolor=PANEL)
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc), parent=self.root)
            return
        self.status.set(f"已保存：{Path(path).name}")

    def reset(self) -> None:
        self.image_path = None
        self.gray = None
        self.profile = None
        self.result = None
        self.path_line.set("未打开图片")
        self.result_line.set("尚未分析")
        self.detail_line.set("打开一张条纹照片后会自动分析")
        self.note_line.set("")
        self.dx_text.set("")
        self._render()
        self.status.set("就绪")

    def reset_view(self) -> None:
        self._render()

    def _about(self) -> None:
        messagebox.showinfo(
            "关于 Optical Lab",
            "Optical Lab · 条纹分析\n\n"
            "输入：条纹照片（灰度剖面）\n"
            "输出：亮纹间距（CNN / 自相关基线）\n\n"
            "推理：optical_lab.analysis.inference\n"
            "训练：1D 膨胀卷积热力图回归（第 5 步）",
            parent=self.root,
        )

    def _close(self) -> None:
        self.root.destroy()


def run_fringe_analysis_app(config: AppConfig = DEFAULT_CONFIG) -> None:
    """启动条纹分析桌面应用（阻塞直到窗口关闭）。"""
    configure_tcl_library()
    enable_dpi_awareness()
    root = tk.Tk()
    FringeAnalysisApp(root, config)
    root.mainloop()


__all__ = ["FringeAnalysisApp", "run_fringe_analysis_app"]
