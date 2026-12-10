"""Score every processed held-out clip on everything, and print one markdown table.

Usage: uv run python eval/all.py [clips...]   (default: SNGS-021..030 that have a run)

Columns: player position error, IDF1, jersey coverage/precision, ball found and pixel
error, possession team accuracy, and shots found vs the clip's labelled action.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gsr  # noqa: E402
import identity  # noqa: E402
import possession  # noqa: E402

SEQ = Path("data/soccernet/gamestate-2024/valid")


def ball_pixels(run: Path, seq: Path) -> tuple[float, float]:
    d = json.loads((seq / "Labels-GameState.json").read_text())
    frame_of = {im["image_id"]: int(im["file_name"].split(".")[0]) - 1 for im in d["images"]}
    box = {frame_of[a["image_id"]]: a["bbox_image"] for a in d["annotations"] if a["category_id"] == 4}
    fr = json.loads((run / "frames.json").read_text())
    n = found = 0
    err = []
    for f in fr:
        if f["i"] not in box:
            continue
        n += 1
        if f["ball"] is None or not f["homography"]:
            continue
        found += 1
        q = np.linalg.solve(np.array(f["homography"]), np.array([*f["ball"], 1.0]))
        b = box[f["i"]]
        err.append(np.linalg.norm(q[:2] / q[2] - [b["x"] + b["w"] / 2, b["y"] + b["h"] / 2]))
    return found / max(n, 1), float(np.median(err)) if err else float("nan")


def row(clip: str) -> dict:
    run, seq = Path("runs") / clip, SEQ / clip
    g = gsr.evaluate(run, seq)
    i = identity.evaluate(run, seq)
    p = possession.evaluate(run, seq)
    bf, bpx = ball_pixels(run, seq)
    ev = json.loads((run / "events.json").read_text())
    shots = [e for e in ev if e["type"] == "shot"]
    return {"clip": clip, "action": p["clip_action"], "pos_med_m": g["position_error_median_m"],
            "idf1": i["IDF1"], "ids": i["predicted_ids"], "jersey_cov": i["jersey_coverage"],
            "jersey_prec": i["jersey_precision"], "ball_found": bf, "ball_px": bpx,
            "poss_team_acc": p["team_accuracy"], "poss_cov": p["coverage"],
            "shots": len(shots), "xg": round(sum(s["xg"] for s in shots), 2)}


def main(clips: list[str]) -> None:
    rows = [row(c) for c in clips if (Path("runs") / c / "analytics.json").exists()]
    cols = ["clip", "action", "pos_med_m", "idf1", "ids", "jersey_cov", "jersey_prec", "ball_found", "ball_px",
            "poss_team_acc", "poss_cov", "shots", "xg"]
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in rows:
        print("| " + " | ".join(f"{r[c]:.2f}" if isinstance(r[c], float) else str(r[c]) for c in cols) + " |")
    num = [c for c in cols if isinstance(rows[0][c], float)] if rows else []
    print("| **mean** | | " + " | ".join(f"{np.nanmean([r[c] for r in rows]):.2f}" if c in num else ""
                                         for c in cols[2:]) + " |")
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/all.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:] or [f"SNGS-{n:03d}" for n in range(21, 31)])
