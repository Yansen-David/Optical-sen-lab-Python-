"""把反射实验场景转换成通用渲染图元。

这一层是"实验语义 -> 图元"的适配器：
- 物理在 domain；
- 世界坐标在 application；
- 这里只决定镜面、光线、标注画成什么图元。
"""

from __future__ import annotations

import math

from optical_lab.domain.reflection import ReflectionScene, ReflectionScene3D
from optical_lab.rendering import Arrow, Label, Marker, Plane, Polyline, RenderScene, Segment
from optical_lab.scene import World

MIRROR_FACE = "#e2e8f0"
MIRROR_EDGE = "#475569"
SUPPORT = "#94a3b8"
NORMAL = "#94a3b8"
INCIDENT = "#e11d48"
REFLECTED = "#2563eb"
TEXT = "#334155"


def build_reflection_scene_2d(scene: ReflectionScene, world: World) -> RenderScene:
    theta = scene.result.setup.incident_deg
    beam = scene.normal.start[1]
    primitives = [
        Segment(
            _p3(scene.mirror.start),
            _p3(scene.mirror.end),
            MIRROR_EDGE,
            width=4.0,
            zorder=3,
        ),
        Segment((0.0, 0.0, 0.0), (0.0, scene.mirror.start[1], 0.0), SUPPORT, width=2.0, zorder=2),
        Segment(
            _p3(scene.normal.start),
            _p3(scene.normal.end),
            NORMAL,
            width=1.3,
            linestyle=(0, (5, 4)),
            zorder=2,
        ),
        Arrow(_p3(scene.incident_ray.start), _p3(scene.incident_ray.end), INCIDENT),
        Arrow(_p3(scene.reflected_ray.start), _p3(scene.reflected_ray.end), REFLECTED),
        Marker(_p3(scene.normal.start), "#0f172a", size=18, zorder=6),
    ]

    if theta >= 0.5:
        radius = min(1.0, max(0.65, beam * 0.14))
        primitives.append(
            Polyline(
                _arc_2d(beam, radius, 180.0 - theta, 180.0),
                REFLECTED,
                width=1.3,
                zorder=4,
            )
        )
        primitives.append(
            Polyline(
                _arc_2d(beam, radius, 180.0, 180.0 + theta),
                INCIDENT,
                width=1.3,
                zorder=4,
            )
        )

        if theta < 25.0:
            in_pos, out_pos = (-1.25, beam - 0.45), (-1.25, beam + 0.45)
            in_ha = out_ha = "right"
        else:
            in_angle = math.radians(180.0 + theta / 2.0)
            out_angle = math.radians(180.0 - theta / 2.0)
            in_pos = (
                (radius + 0.55) * math.cos(in_angle),
                beam + (radius + 0.55) * math.sin(in_angle),
            )
            out_pos = (
                (radius + 0.35) * math.cos(out_angle),
                beam + (radius + 0.35) * math.sin(out_angle),
            )
            in_ha = out_ha = "center"

        primitives.extend(
            [
                Label(
                    (in_pos[0], in_pos[1], 0.0),
                    r"$\theta_i$",
                    INCIDENT,
                    fontsize=10,
                    ha=in_ha,
                    background=True,
                ),
                Label(
                    (out_pos[0], out_pos[1], 0.0),
                    r"$\theta_r$",
                    REFLECTED,
                    fontsize=10,
                    ha=out_ha,
                    background=True,
                ),
            ]
        )

    incident_mid = _midpoint_2d(scene.incident_ray.start, scene.incident_ray.end)
    reflected_mid = _midpoint_2d(scene.reflected_ray.start, scene.reflected_ray.end)
    primitives.extend(
        [
            Label(
                (incident_mid[0] - 0.25, incident_mid[1] - 0.35, 0.0),
                "入射光线",
                INCIDENT,
                fontsize=10,
                ha="right",
                background=True,
            ),
            Label(
                (reflected_mid[0] - 0.25, reflected_mid[1] + 0.35, 0.0),
                "反射光线",
                REFLECTED,
                fontsize=10,
                ha="right",
                background=True,
            ),
            Label(
                (scene.normal.end[0] + 0.2, scene.normal.end[1] + 0.3, 0.0),
                "法线",
                NORMAL,
                fontsize=9,
                ha="left",
                va="bottom",
            ),
            Label(
                (0.2, scene.mirror.end[1] - 0.3, 0.0),
                "镜面",
                MIRROR_EDGE,
                fontsize=9,
                ha="left",
            ),
        ]
    )

    return RenderScene(
        primitives=tuple(primitives),
        title=(f"反射定律   入射角 {theta:.1f}°   反射角 {scene.result.reflected_deg:.1f}°"),
        table=world.table,
    )


def build_reflection_scene_3d(scene: ReflectionScene3D, world: World) -> RenderScene:
    theta = scene.result.setup.incident_deg
    half_depth = abs(scene.mirror_corners[0][2])
    bottom = min(point[1] for point in scene.mirror_corners)
    top = max(point[1] for point in scene.mirror_corners)

    primitives = [
        Plane(
            scene.mirror_corners,
            MIRROR_FACE,
            alpha=0.55,
            edge_color=MIRROR_EDGE,
            edge_width=1.8,
            zorder=2,
        )
    ]

    for z_offset in (-half_depth * 0.65, half_depth * 0.65):
        primitives.append(
            Polyline(
                ((0.0, 0.0, z_offset), (0.0, bottom, z_offset)),
                SUPPORT,
                width=2.0,
                zorder=2,
            )
        )

    primitives.extend(
        [
            Segment(
                scene.normal.start,
                scene.normal.end,
                NORMAL,
                width=1.3,
                linestyle=(0, (5, 4)),
                zorder=4,
            ),
            Arrow(scene.incident_ray.start, scene.incident_ray.end, INCIDENT),
            Arrow(scene.reflected_ray.start, scene.reflected_ray.end, REFLECTED),
            Marker(scene.normal.start, "#0f172a", size=18, zorder=6),
        ]
    )

    if theta >= 0.5:
        origin = scene.normal.start
        radius = min(1.0, max(0.6, origin[1] * 0.14))
        primitives.append(
            Polyline(
                _arc_3d(origin, scene.normal.end, scene.incident_ray.start, radius),
                INCIDENT,
                width=1.4,
                zorder=5,
            )
        )
        primitives.append(
            Polyline(
                _arc_3d(origin, scene.normal.end, scene.reflected_ray.end, radius),
                REFLECTED,
                width=1.4,
                zorder=5,
            )
        )

    incident_mid = _scale_3d(scene.incident_ray.start, 0.62)
    reflected_mid = _scale_3d(scene.reflected_ray.end, 0.72)
    primitives.extend(
        [
            Label(
                (incident_mid[0] - 0.3, incident_mid[1] + 0.2, incident_mid[2] + 0.2),
                "入射光线",
                INCIDENT,
                fontsize=10,
                background=True,
            ),
            Label(
                (reflected_mid[0] - 0.3, reflected_mid[1] + 0.2, reflected_mid[2] + 0.2),
                "反射光线",
                REFLECTED,
                fontsize=10,
                background=True,
            ),
            Label(
                (
                    scene.normal.end[0] + 0.15,
                    scene.normal.end[1] + 0.15,
                    scene.normal.end[2] + 0.3,
                ),
                "法线",
                NORMAL,
                fontsize=9,
                background=True,
            ),
            Label(
                (0.2, top - 0.3, half_depth * 0.55),
                "镜面",
                MIRROR_EDGE,
                fontsize=9,
                background=True,
            ),
        ]
    )

    return RenderScene(
        primitives=tuple(primitives),
        title=(
            f"反射定律（3D）   入射角 {theta:.1f}°   方位角 {scene.result.setup.azimuth_deg:.0f}°"
        ),
        table=world.table,
    )


def _p3(point: tuple[float, float]) -> tuple[float, float, float]:
    return (point[0], point[1], 0.0)


def _midpoint_2d(
    start: tuple[float, float],
    end: tuple[float, float],
) -> tuple[float, float]:
    return ((start[0] + end[0]) / 2.0, (start[1] + end[1]) / 2.0)


def _scale_3d(point: tuple[float, float, float], factor: float) -> tuple[float, float, float]:
    return (point[0] * factor, point[1] * factor, point[2] * factor)


def _arc_2d(
    beam: float,
    radius: float,
    start_deg: float,
    end_deg: float,
    steps: int = 40,
) -> tuple[tuple[float, float, float], ...]:
    angles = [
        math.radians(start_deg + (end_deg - start_deg) * index / (steps - 1))
        for index in range(steps)
    ]
    return tuple(
        (
            radius * math.cos(angle),
            beam + radius * math.sin(angle),
            0.0,
        )
        for angle in angles
    )


def _arc_3d(
    origin: tuple[float, float, float],
    normal_end: tuple[float, float, float],
    ray_point: tuple[float, float, float],
    radius: float,
    steps: int = 40,
) -> tuple[tuple[float, float, float], ...]:
    import numpy as np

    origin_array = np.array(origin, dtype=float)
    normal = np.array(normal_end, dtype=float) - origin_array
    ray = np.array(ray_point, dtype=float) - origin_array
    normal /= np.linalg.norm(normal)
    ray /= np.linalg.norm(ray)
    angle = math.acos(float(np.clip(np.dot(normal, ray), -1.0, 1.0)))
    perpendicular = ray - np.dot(ray, normal) * normal
    length = np.linalg.norm(perpendicular)
    if length < 1e-12:
        return (origin, origin)
    perpendicular /= length
    t = np.linspace(0.0, angle, steps)
    points = radius * (np.cos(t)[:, None] * normal + np.sin(t)[:, None] * perpendicular)
    points += origin_array
    return tuple((float(x), float(y), float(z)) for x, y, z in points)


__all__ = ["build_reflection_scene_2d", "build_reflection_scene_3d"]
