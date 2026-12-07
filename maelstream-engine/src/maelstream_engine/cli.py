"""CLI de MaelStream: ``maelstream --help`` (o ``python -m maelstream_engine --help``)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

import typer
from sqlalchemy import select

from maelstream_engine import __version__
from maelstream_engine.capture import service as capture
from maelstream_engine.core import doctor as doctor_checks
from maelstream_engine.core.bootstrap import bootstrap
from maelstream_engine.core.config import get_settings
from maelstream_engine.core.db import session_scope
from maelstream_engine.core.ffmpeg import FFmpegError
from maelstream_engine.core.paths import profile_media
from maelstream_engine.core.timeparse import format_time, parse_time
from maelstream_engine.editing import service as editing
from maelstream_engine.models import Stream
from maelstream_engine.models.enums import Layout
from maelstream_engine.profiles import service as profiles

app = typer.Typer(help="MaelStream: convierte tus streams en clips.", no_args_is_help=True)
profile_app = typer.Typer(help="Gestionar perfiles (creadores).", no_args_is_help=True)
stream_app = typer.Typer(help="Streams y VODs.", no_args_is_help=True)
app.add_typer(profile_app, name="profile")
app.add_typer(stream_app, name="stream")

ProfileOption = Annotated[
    int | None,
    typer.Option("--profile", "-p", help="Id del perfil (si solo hay uno, no hace falta)."),
]


@app.callback()
def _main() -> None:
    bootstrap()


def _fail(message: str) -> typer.Exit:
    typer.secho(f"Error: {message}", fg=typer.colors.RED, err=True)
    return typer.Exit(code=1)


def _progress_printer(label: str) -> Callable[[float], None]:
    """Imprime el avance de 10 en 10 %, en una sola línea."""
    last = {"step": -1}

    def report(fraction: float) -> None:
        step = int(fraction * 10)
        if step != last["step"]:
            last["step"] = step
            end = "\n" if fraction >= 1.0 else ""
            typer.echo(f"\r{label}: {step * 10:3d}%", nl=False)
            if end:
                typer.echo()

    return report


# --- General ---------------------------------------------------------------------------


@app.command()
def info() -> None:
    """Muestra la versión y dónde se guardan los datos."""
    s = get_settings()
    typer.echo(f"MaelStream engine {__version__} ({s.env})")
    typer.echo(f"Datos:          {s.data_dir}")
    typer.echo(f"Base de datos:  {s.db_path}")
    typer.echo(f"Media:          {s.media_root}")
    typer.echo(f"Modelos:        {s.models_dir}")
    typer.echo(f"Logs:           {s.logs_dir}")
    typer.echo(f"Whisper:        {s.whisper_model} (idioma: {s.whisper_language or 'automático'})")


@app.command()
def doctor() -> None:
    """Comprueba que el PC tiene todo lo necesario (FFmpeg, GPU, disco...)."""
    icons = {
        doctor_checks.Level.OK: typer.style("✓", fg=typer.colors.GREEN),
        doctor_checks.Level.WARN: typer.style("!", fg=typer.colors.YELLOW),
        doctor_checks.Level.FAIL: typer.style("✗", fg=typer.colors.RED),
    }
    checks = doctor_checks.run_checks()
    for check in checks:
        typer.echo(f" {icons[check.level]} {check.name:<32} {check.detail}")
        if check.hint and check.level is not doctor_checks.Level.OK:
            typer.echo(f"     → {check.hint}")
    failed = [c for c in checks if c.level is doctor_checks.Level.FAIL]
    warned = [c for c in checks if c.level is doctor_checks.Level.WARN]
    typer.echo()
    if failed:
        typer.secho(f"{len(failed)} problema(s) que impiden continuar.", fg=typer.colors.RED)
        raise typer.Exit(code=1)
    if warned:
        typer.secho(f"Todo funciona, con {len(warned)} aviso(s).", fg=typer.colors.YELLOW)
    else:
        typer.secho("Todo en orden.", fg=typer.colors.GREEN)


# --- Perfiles --------------------------------------------------------------------------


@profile_app.command("create")
def profile_create(name: str = typer.Argument(..., help="Nombre del perfil")) -> None:
    """Crea un perfil y sus carpetas."""
    try:
        with session_scope() as session:
            profile = profiles.create_profile(session, name)
            profile_id, profile_name = profile.id, profile.name
    except profiles.ProfileError as exc:
        raise _fail(str(exc)) from exc
    typer.secho(f"Perfil creado: #{profile_id} {profile_name}", fg=typer.colors.GREEN)
    typer.echo(f"Carpeta de media: {profile_media(profile_id).root}")


@profile_app.command("list")
def profile_list() -> None:
    """Lista los perfiles."""
    with session_scope() as session:
        rows = [(p.id, p.name, p.default_layout.value) for p in profiles.list_profiles(session)]
    if not rows:
        typer.echo("No hay perfiles. Crea uno con: maelstream profile create <nombre>")
        return
    for profile_id, name, layout in rows:
        typer.echo(f"#{profile_id:<4} {name:<30} layout={layout}")


# --- Streams ---------------------------------------------------------------------------


@stream_app.command("add")
def stream_add(
    source: str = typer.Argument(..., help="Enlace de un VOD o ruta de un archivo de video"),
    profile: ProfileOption = None,
) -> None:
    """Descarga un VOD (o registra un archivo local) para poder sacar clips de él."""
    try:
        with session_scope() as session:
            owner = profiles.resolve_profile(session, profile)
            stream = capture.ingest(
                session, owner, source, on_progress=_progress_printer("Descargando")
            )
            stream_id, title, duration = stream.id, stream.title, stream.duration_s
    except (profiles.ProfileError, capture.IngestError, capture.DownloadError) as exc:
        raise _fail(str(exc)) from exc
    typer.secho(f"Stream #{stream_id} listo: {title}", fg=typer.colors.GREEN)
    if duration:
        typer.echo(f"Duración: {format_time(duration)}")


@stream_app.command("list")
def stream_list(profile: ProfileOption = None) -> None:
    """Lista los streams del perfil."""
    try:
        with session_scope() as session:
            owner = profiles.resolve_profile(session, profile)
            rows = [
                (s.id, s.status.value, s.duration_s, s.title)
                for s in session.scalars(
                    select(Stream).where(Stream.profile_id == owner.id).order_by(Stream.id)
                )
            ]
    except profiles.ProfileError as exc:
        raise _fail(str(exc)) from exc
    if not rows:
        typer.echo("No hay streams. Añade uno con: maelstream stream add <enlace o archivo>")
        return
    for stream_id, status, duration, title in rows:
        length = format_time(duration) if duration else "?"
        typer.echo(f"#{stream_id:<4} {status:<11} {length:>8}  {title or '(sin título)'}")


# --- Clips -----------------------------------------------------------------------------


@app.command()
def clip(
    source: Annotated[
        str, typer.Argument(help="Id de un stream ya añadido, enlace de VOD o archivo de video")
    ],
    start: Annotated[str, typer.Option("--start", "-s", help="Inicio: 90, 1:30 o 1:02:03")],
    end: Annotated[str, typer.Option("--end", "-e", help="Final: 90, 1:30 o 1:02:03")],
    layout: Annotated[
        Layout | None,
        typer.Option("--layout", "-l", help="Diseño vertical (por defecto, el del perfil)"),
    ] = None,
    no_subs: Annotated[bool, typer.Option("--no-subs", help="Sin subtítulos")] = False,
    title: Annotated[str | None, typer.Option("--title", "-t", help="Título del clip")] = None,
    profile: ProfileOption = None,
) -> None:
    """Saca un clip vertical (9:16) con subtítulos de un tramo del stream."""
    try:
        start_s, end_s = parse_time(start), parse_time(end)
    except ValueError as exc:
        raise _fail(str(exc)) from exc

    try:
        with session_scope() as session:
            owner = profiles.resolve_profile(session, profile)
            if source.isdigit():
                stream = session.get(Stream, int(source))
                if stream is None or stream.profile_id != owner.id:
                    raise _fail(f"No existe el stream #{source} en el perfil #{owner.id}")
            else:
                stream = capture.ingest(
                    session, owner, source, on_progress=_progress_printer("Descargando")
                )
                session.commit()  # el stream queda guardado aunque el clip falle

            render_progress = _progress_printer("Renderizando")

            def stage_progress(stage: str, fraction: float) -> None:
                if stage == "transcribiendo" and fraction == 0.0:
                    typer.echo("Transcribiendo (la primera vez descarga el modelo de Whisper)...")
                elif stage == "renderizando":
                    render_progress(fraction)

            result = editing.create_clip(
                session,
                owner,
                stream,
                start_s,
                end_s,
                layout=layout,
                subtitles=not no_subs,
                title=title,
                on_progress=stage_progress,
            )
            clip_id, path, transcript = result.id, result.file_path, result.transcript
    except typer.Exit:
        raise
    except (
        profiles.ProfileError,
        capture.IngestError,
        capture.DownloadError,
        editing.ClipError,
        FFmpegError,
    ) as exc:
        raise _fail(str(exc)) from exc

    typer.secho(f"Clip #{clip_id} listo", fg=typer.colors.GREEN)
    typer.echo(f"Archivo: {path}")
    if transcript:
        typer.echo(f"Texto:   {transcript}")


if __name__ == "__main__":
    app()
