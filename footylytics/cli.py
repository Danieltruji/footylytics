"""The `footy` command line: process a clip, rework a run (identity, calibration, analytics), publish it."""
from __future__ import annotations

from pathlib import Path

import typer

app = typer.Typer(help="Footylytics: broadcast football video -> tactical data.", no_args_is_help=True)


@app.command()
def process(clip: Path = typer.Argument(..., help="Video file or folder of frames"),
            out: Path = typer.Option(None, help="Run folder (default runs/<clip name>)"),
            source: str = typer.Option("unknown", help="Credit line for the footage"),
            has_video: bool = typer.Option(False, help="Footage may be published with video (Decision 2)"),
            max_frames: int = typer.Option(None, help="Only process the first N frames"),
            stride: int = typer.Option(2, help="Process every Nth frame"),
            lineup: Path = typer.Option(None, help="Lineup JSON: names players from their jersey numbers"),
            render: bool = typer.Option(True, help="Also write a debug video with overlays")):
    """Run the full pipeline on a clip: shots, detection, tracking, teams, calibration, identity, analytics."""
    from footylytics.pipeline import process as run_pipeline

    name = clip.parent.name if clip.name == "img1" else (clip.stem if clip.suffix else clip.name)
    out = out or Path("runs") / name
    folder = run_pipeline(clip, out, name=name, source=source, has_video=has_video, max_frames=max_frames,
                          stride=stride, lineup=lineup, log=typer.echo)
    if render:
        from footylytics.render.burn_in import render as burn

        typer.echo(f"overlay video: {burn(clip, folder, folder / 'overlay.mp4', max_frames)}")
    info(folder)


@app.command()
def identify(run: Path, lineup: Path = typer.Option(None, help="Lineup JSON for names")):
    """Re-run identity resolution on an existing run (no detection needed)."""
    from footylytics.identity.resolve import resolve_run

    r = resolve_run(run, lineup)
    typer.echo(f"{run}: {r['fragments']} fragments -> {r['identities']} players, "
               f"{r['numbered']} numbered, {r['named']} named")


@app.command()
def recalibrate(clip: Path, run: Path,
                grade_only: bool = typer.Option(False, help="Only re-grade from the stored fit (no video read)")):
    """Refine and grade the calibration of an existing run against the painted lines."""
    import json

    from footylytics.calib.verify import recalibrate_run, regrade_run

    if grade_only:
        m = json.loads((run / "manifest.json").read_text())
        regrade_run(run, m["width"], m["height"], log=typer.echo)
    else:
        recalibrate_run(clip, run, log=typer.echo)


@app.command()
def reball(clip: Path, run: Path):
    """Mark which ball positions the detector really saw (older runs only stored the filled-in track)."""
    from footylytics.pipeline import mark_ball_seen

    mark_ball_seen(clip, run, log=typer.echo)


@app.command()
def kits(clip: Path, run: Path):
    """Measure each team's kit colour from the clip and name it (for the viewer's team names)."""
    from footylytics.teams.kits import add_kits

    k = add_kits(clip, run)
    typer.echo(", ".join(f"{side}: {v['name']} {tuple(v['rgb'])}" for side, v in k.items()))


@app.command()
def analyze(run: Path):
    """Recompute possession, events and per-moment analysis for an existing run."""
    from footylytics.analytics.run import analyze_run

    r = analyze_run(run)
    typer.echo(f"{run}: possession in {r['with_possession']}/{r['frames']} frames, events {r['events']}")


@app.command()
def publish(run: Path, clip: Path = typer.Option(None, help="Clip (video or frame folder), needed with --video"),
            video: bool = typer.Option(False, help="Include an mp4 (local preview; mp4s are gitignored, Decision 2)")):
    """Copy a run into the viewer (viewer/public/runs/<name>) and update the run index."""
    from footylytics.publish import publish as do_publish

    out = do_publish(run, clip, video)
    typer.echo(f"published {run} -> {out}" + (" (with video)" if video else " (data only)"))


@app.command()
def correct(run: Path, corrections: Path):
    """Apply an analyst corrections file, then redo identity and analysis."""
    import json
    import shutil

    from footylytics.analytics.run import analyze_run
    from footylytics.identity.resolve import resolve_run

    c = json.loads(corrections.read_text())
    if c.get("run") not in (None, run.name):
        raise typer.BadParameter(f"corrections are for run {c.get('run')!r}, not {run.name!r}")
    shutil.copy(corrections, run / "corrections.json")
    r = resolve_run(run)
    a = analyze_run(run)
    n = len(c.get("players", {})) + len(c.get("merges", {})) + len(c.get("referees", []))
    typer.echo(f"{run}: applied {n} corrections -> {r['identities']} players ({r['named']} named); "
               f"events {a['events']}")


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
