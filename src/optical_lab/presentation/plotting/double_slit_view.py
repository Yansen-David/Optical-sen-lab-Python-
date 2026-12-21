"""把双缝实验转换成通用渲染图元。

装置位置来自 ``DoubleSlitRig`` 里的三个 Device（source / slit_plate / screen）。
物理尺寸（缝距、屏尺寸）是真实米制；显示尺寸（板/屏大小、缝距）做了
教学用夸张，所以标题会标注真实 λ/d/L，画面标注“非等比例”。
"""

from __future__ import annotations

import math

from optical_lab.application.double_slit_rig import DoubleSlitRig, default_double_slit_rig
from optical_lab.domain.interference import DoubleSlitGeometry, DoubleSlitPattern
from optical_lab.rendering import (
    Arrow,
    Label,
    Marker,
    Plane,
    Polyline,
    RenderScene,
    ScreenTexture,
    Segment,
)
from optical_lab.scene import World

PLATE_FACE = "#e2e8f0"
PLATE_EDGE = "#64748b"
SCREEN_EDGE = "#475569"
SOURCE = "#0f172a"
INCIDENT = "#e11d48"
FAN = "#f97316"
TEXT = "#334155"
SUPPORT = "#94a3b8"


def build_double_slit_scene(
    pattern: DoubleSlitPattern,
    world: World,
    rig: DoubleSlitRig | None = None,
    *,
    slit_display_separation: float = 1.0,
) -> RenderScene:
    """用装置位姿生成双缝示意场景。"""
    rig = rig or default_double_slit_rig(world)
    geometry = pattern.geometry

    source = rig.source.pose.position
    plate_center = rig.slit_plate.pose.position
    screen_center = rig.screen.pose.position
    plate_axis = rig.slit_plate.pose.axis()
    screen_axis = rig.screen.pose.axis()

    plate_corners = _rect_corners(
        plate_center,
        plate_axis,
        rig.slit_plate.spec.width,
        rig.slit_plate.spec.height,
    )
    screen_corners = _rect_corners(
        screen_center,
        screen_axis,
        rig.screen.spec.width,
        rig.screen.spec.height,
    )

    slit_a = _offset(plate_center, plate_axis, -slit_display_separation / 2.0)
    slit_b = _offset(plate_center, plate_axis, slit_display_separation / 2.0)
    screen_hit_a = _offset(screen_center, screen_axis, -0.55)
    screen_hit_b = _offset(screen_center, screen_axis, 0.55)

    u0, u1 = float(pattern.u_m[0] * 1e3), float(pattern.u_m[-1] * 1e3)
    v0, v1 = float(pattern.v_m[0] * 1e3), float(pattern.v_m[-1] * 1e3)
    screen_distance = _screen_distance(geometry)

    primitives = [
        Segment(_ground(source), (source[0], source[1] - 0.2, source[2]), SUPPORT, width=2.4),
        Segment(
            _ground(plate_center),
            (plate_center[0], plate_center[1] - rig.slit_plate.spec.height / 2.0, plate_center[2]),
            SUPPORT,
            width=2.4,
        ),
        Segment(
            _ground(screen_center),
            (screen_center[0], screen_center[1] - rig.screen.spec.height / 2.0, screen_center[2]),
            SUPPORT,
            width=2.4,
        ),
        Plane(
            plate_corners,
            PLATE_FACE,
            alpha=0.35,
            edge_color=PLATE_EDGE,
            edge_width=1.2,
            zorder=2,
        ),
        Polyline((*screen_corners, screen_corners[0]), SCREEN_EDGE, width=1.4, zorder=3),
        ScreenTexture(
            screen_corners,
            pattern.intensity,
            extent=(u0, u1, v0, v1),
            unit="mm",
            cmap="gray",
            alpha=1.0,
            zorder=3,
            label="光屏条纹",
        ),
        Marker(source, SOURCE, size=42, zorder=6),
        Marker(slit_a, "#0f172a", size=18, zorder=6),
        Marker(slit_b, "#0f172a", size=18, zorder=6),
        Arrow(source, slit_a, INCIDENT, width=1.6, head=12, zorder=4),
        Arrow(source, slit_b, INCIDENT, width=1.6, head=12, zorder=4),
        Arrow(slit_a, screen_hit_a, FAN, width=1.4, head=11, zorder=4),
        Arrow(slit_b, screen_hit_b, FAN, width=1.4, head=11, zorder=4),
    ]

    primitives.extend(
        [
            Label(_label_point(source, 0.7), rig.source.spec.label, TEXT, ha="right"),
            Label(
                _label_point(plate_center, rig.slit_plate.spec.height / 2.0 + 0.45),
                rig.slit_plate.spec.label,
                TEXT,
            ),
            Label(
                _label_point(screen_center, rig.screen.spec.height / 2.0 + 0.85),
                rig.screen.spec.label,
                TEXT,
            ),
            Label(
                (-world.table.half_width + 0.2, -0.2, world.table.half_depth - 0.4),
                "示意图 · 非等比例",
                "#94a3b8",
                fontsize=8,
                ha="left",
                va="bottom",
            ),
        ]
    )

    return RenderScene(
        primitives=tuple(primitives),
        title=(
            f"双缝干涉 · λ = {geometry.wavelength_m * 1e9:.0f} nm"
            f" · d = {geometry.slit_spacing_m * 1e3:.2f} mm"
            f" · L = {screen_distance:.2f} m"
        ),
        table=world.table,
    )


def _rect_corners(
    center: tuple[float, float, float],
    axis: tuple[float, float, float],
    width: float,
    height: float,
) -> tuple[tuple[float, float, float], ...]:
    half_w = width / 2.0
    half_h = height / 2.0
    left = _offset(center, axis, -half_w)
    right = _offset(center, axis, half_w)
    return (
        (left[0], left[1] - half_h, left[2]),
        (right[0], right[1] - half_h, right[2]),
        (right[0], right[1] + half_h, right[2]),
        (left[0], left[1] + half_h, left[2]),
    )


def _offset(
    point: tuple[float, float, float],
    axis: tuple[float, float, float],
    distance: float,
) -> tuple[float, float, float]:
    return (
        point[0] + axis[0] * distance,
        point[1] + axis[1] * distance,
        point[2] + axis[2] * distance,
    )


def _ground(point: tuple[float, float, float]) -> tuple[float, float, float]:
    return (point[0], 0.0, point[2])


def _label_point(
    point: tuple[float, float, float],
    dy: float,
) -> tuple[float, float, float]:
    return (point[0], point[1] + dy, point[2])


def _screen_distance(geometry: DoubleSlitGeometry) -> float:
    slit_mid = (
        (geometry.slit_a[0] + geometry.slit_b[0]) / 2.0,
        (geometry.slit_a[1] + geometry.slit_b[1]) / 2.0,
        (geometry.slit_a[2] + geometry.slit_b[2]) / 2.0,
    )
    return math.dist(geometry.screen_center, slit_mid)


__all__ = ["build_double_slit_scene"]
