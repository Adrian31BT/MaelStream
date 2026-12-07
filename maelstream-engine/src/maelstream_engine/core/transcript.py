"""Tipos de una transcripción. Compartidos entre ``detection`` (que la genera) y ``editing``
(que la usa para los subtítulos). Los tiempos son segundos desde el inicio del fragmento."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Word:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class Transcript:
    words: list[Word] = field(default_factory=list)
    language: str | None = None

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    def __bool__(self) -> bool:
        return bool(self.words)
