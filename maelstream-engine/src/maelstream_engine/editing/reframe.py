"""Pasar de horizontal (16:9) a vertical (9:16, 1080×1920) con distintos diseños.

Cada función devuelve un *filtergraph* de FFmpeg que lee ``[0:v]`` y termina en ``[vl]``.
"""

from __future__ import annotations

from dataclasses import dataclass

from maelstream_engine.models.enums import Layout

OUT_W = 1080
OUT_H = 1920


@dataclass(frozen=True)
class FacecamRegion:
    """Dónde está la cámara en el stream, como fracciones del ancho/alto (0.0–1.0).

    Por defecto: esquina inferior izquierda, lo más habitual. Cada creador la tiene en un
    sitio distinto; más adelante se podrá ajustar por perfil desde la interfaz.
    """

    x: float = 0.0
    y: float = 0.70
    w: float = 0.26
    h: float = 0.30

    def validate(self) -> None:
        for name, value in (("x", self.x), ("y", self.y), ("w", self.w), ("h", self.h)):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"facecam.{name} debe estar entre 0 y 1 (es {value})")
        if self.w <= 0 or self.h <= 0 or self.x + self.w > 1.0001 or self.y + self.h > 1.0001:
            raise ValueError("La región de la cámara se sale del video")


def center_crop() -> str:
    """Recorta el centro del video (zona de acción) y lo estira a pantalla completa."""
    return f"[0:v]crop=w='min(iw,ih*9/16)':h=ih,scale={OUT_W}:{OUT_H}:flags=lanczos,setsar=1[vl]"


def blur_background() -> str:
    """Video completo en el centro y, de fondo, el mismo video ampliado y desenfocado."""
    return (
        f"[0:v]split=2[bgsrc][fgsrc];"
        f"[bgsrc]scale={OUT_W}:{OUT_H}:force_original_aspect_ratio=increase,"
        f"crop={OUT_W}:{OUT_H},boxblur=luma_radius=40:luma_power=3[bg];"
        f"[fgsrc]scale={OUT_W}:-2:flags=lanczos[fg];"
        f"[bg][fg]overlay=x=(W-w)/2:y=(H-h)/2,setsar=1[vl]"
    )


def facecam_top(cam: FacecamRegion, *, cam_height: int = 760) -> str:
    """Cámara arriba (recortada de su esquina) y el juego abajo."""
    cam.validate()
    game_height = OUT_H - cam_height
    return (
        f"[0:v]split=2[camsrc][gamesrc];"
        f"[camsrc]crop=w=iw*{cam.w}:h=ih*{cam.h}:x=iw*{cam.x}:y=ih*{cam.y},"
        f"scale={OUT_W}:{cam_height}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={OUT_W}:{cam_height}[cam];"
        f"[gamesrc]crop=w='min(iw,ih*{OUT_W}/{game_height})':h=ih,"
        f"scale={OUT_W}:{game_height}:flags=lanczos[game];"
        f"[cam][game]vstack=inputs=2,setsar=1[vl]"
    )


def build_layout_filter(layout: Layout, cam: FacecamRegion | None = None) -> str:
    if layout is Layout.CENTER_CROP:
        return center_crop()
    if layout is Layout.BLUR_BACKGROUND:
        return blur_background()
    if layout is Layout.FACECAM_TOP:
        return facecam_top(cam or FacecamRegion())
    raise ValueError(f"Layout desconocido: {layout}")
