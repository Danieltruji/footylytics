"""Lineups: map (team, jersey number) to a real name.

Lineup JSON:
{
  "home": {"name": "Mexico", "players": [{"number": 1, "name": "G. Ochoa", "position": "GK"}, ...]},
  "away": {"name": "Chile",  "players": [...]}
}
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Lineup:
    home: str
    away: str
    numbers: dict[tuple[str, int], dict]   # (side, number) -> {"name", "position"}

    def name(self, side: str, number: int | None) -> str | None:
        if number is None:
            return None
        p = self.numbers.get((side, int(number)))
        return p["name"] if p else None

    def valid_numbers(self, side: str) -> set[int]:
        """Numbers on the team sheet: lets jersey OCR reject impossible reads."""
        return {n for s, n in self.numbers if s == side}


def load_lineup(path: str | Path) -> Lineup:
    d = json.loads(Path(path).read_text())
    numbers = {}
    for side in ("home", "away"):
        for p in d[side]["players"]:
            numbers[(side, int(p["number"]))] = {"name": p["name"], "position": p.get("position")}
    return Lineup(d["home"]["name"], d["away"]["name"], numbers)
