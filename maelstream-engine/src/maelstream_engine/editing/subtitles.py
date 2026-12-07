"""Subtítulos estilo TikTok: pocas palabras a la vez, en grande, con la palabra actual resaltada.

Se genera un archivo ASS (el formato de subtítulos con estilos) que FFmpeg quema en el video.
"""

from __future__ import annotations

from dataclasses import dataclass

from maelstream_engine.core.transcript import Transcript, Word


@dataclass(frozen=True)
class SubtitleStyle:
    font: str = "Arial"
    size: int = 84
    outline: int = 7
    margin_bottom: int = 420  # distancia al borde inferior (píxeles sobre 1920)
    uppercase: bool = True
    # Colores ASS: &HAABBGGRR (alfa, azul, verde, rojo). Se muestran en este orden:
    text_color: str = "&H00FFFFFF"  # blanco: palabras aún no dichas
    highlight_color: str = "&H0000E6FF"  # amarillo: palabra actual y ya dichas
    outline_color: str = "&H00000000"  # negro
    max_words: int = 3
    max_chunk_s: float = 2.6
    max_gap_s: float = 0.7  # una pausa mayor corta el grupo
    play_res: tuple[int, int] = (1080, 1920)


DEFAULT_STYLE = SubtitleStyle()


def _ass_time(seconds: float) -> str:
    cs = max(0, round(seconds * 100))
    h, rest = divmod(cs, 360_000)
    m, rest = divmod(rest, 6_000)
    s, cs = divmod(rest, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape(text: str) -> str:
    # Las llaves y la barra tienen significado especial en ASS
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def group_words(words: list[Word], style: SubtitleStyle = DEFAULT_STYLE) -> list[list[Word]]:
    """Agrupa palabras en bloques cortos que caben bien en pantalla."""
    chunks: list[list[Word]] = []
    current: list[Word] = []
    for word in words:
        if current:
            too_many = len(current) >= style.max_words
            long_gap = word.start - current[-1].end > style.max_gap_s
            too_long = word.end - current[0].start > style.max_chunk_s
            ends_sentence = current[-1].text.endswith((".", "?", "!"))
            if too_many or long_gap or too_long or ends_sentence:
                chunks.append(current)
                current = []
        current.append(word)
    if current:
        chunks.append(current)
    return chunks


def build_ass(transcript: Transcript, style: SubtitleStyle = DEFAULT_STYLE) -> str:
    """Contenido completo del archivo .ass para esta transcripción."""
    width, height = style.play_res
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style.font},{style.size},{style.highlight_color},{style.text_color},{style.outline_color},&H64000000,-1,0,0,0,100,100,0,0,1,{style.outline},0,2,60,60,{style.margin_bottom},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    chunks = group_words(transcript.words, style)
    for i, chunk in enumerate(chunks):
        start = chunk[0].start
        end = chunk[-1].end
        # No se quita el texto de golpe: se mantiene un instante o hasta el siguiente bloque
        next_start = chunks[i + 1][0].start if i + 1 < len(chunks) else end + 0.4
        end = min(end + 0.4, next_start)

        parts = []
        for j, word in enumerate(chunk):
            # Cada palabra se "rellena" desde que empieza hasta que empieza la siguiente
            until = chunk[j + 1].start if j + 1 < len(chunk) else word.end
            centis = max(1, round((until - word.start) * 100))
            text = _escape(word.text.upper() if style.uppercase else word.text)
            parts.append(f"{{\\kf{centis}}}{text}")
        lines.append(
            f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{' '.join(parts)}"
        )
    return header + "\n".join(lines) + ("\n" if lines else "")
