"""Command line: `footy process`, `footy publish`, `footy info`."""
from __future__ import annotations

from pathlib import Path

import typer

app = typer.Typer(help="Footylytics: broadcast football video -> tactical data.", no_args_is_help=True)


@app.command()
def process(clip: Path, lineup: Path = typer.Option(None, help="Lineup JSON for names"),
            out: Path = typer.Option(Path("runs/latest"), help="Run folder to write")):
    """Run the full pipeline on a clip (detection -> identity -> analytics)."""
    typer.echo("The video pipeline lands in the Perception phase (days 1-4). See docs/roadmap.md.")
    raise typer.Exit(code=1)


@app.command()
def info(run: Path):
    """Summarise a run folder."""
    from footylytics.io.schema import read_manifest

    m = read_manifest(run)
    named = sum(1 for p in m.players if p.name)
    typer.echo(f"{m.name}: {m.home} vs {m.away}, {m.n_frames} frames @ {m.fps} fps, "
               f"{len(m.shots)} shots, {len(m.players)} players ({named} named), video={m.has_video}")


if __name__ == "__main__":
    app()
