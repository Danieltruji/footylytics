# Decision 7: Possession by proximity, with a fly-by veto

*2026-12-14*

**Problem:** Passes and lost balls are changes of possession, so possession must say who actually
played the ball. Giving it to the nearest player within 2 m counts a ball rolling past a player as his
touch: on Metrica's hand-logged matches that produced about 100 false passes per match (precision 81%
on the match not used for tuning). A touch, by definition, changes the ball's direction or pace
(Vidal-Codina et al., 2022).

**Options compared** (tuned on Metrica game 1, tested on game 2, with simulated broadcast noise):

| Option | Passes recall / precision (game 2) | On the broadcast clips |
|---|---|---|
| Nearest player within 2 m | 85.9% / 80.9% | Baseline |
| Possession only on a confirmed touch (turn > 45°, speed change > 6 m/s, within 1 m) | 82.5% / 89.5% | Dropped real touches: calibration can put a player 1–2 m from the ball, and missed detections around contact read as "no touch" (checked frame by frame) |
| **Nearest within 2 m, minus clear fly-bys** | **91.6% / 88.0%** | No regressions on the five Bundesliga clips |

**Decision:** Keep the 2 m proximity rule and veto possession where the ball demonstrably ran past the
player: at least 8 sightings from 0.3 s before to 0.3 s after, all within 0.5 m RMS of one straight
line at more than 3 m/s (`footylytics/analytics/touches.py`). Without enough evidence there is no veto.

**Why:** It is the only option that improved both recall and precision, and it fails safe: when the
ball is not seen well enough to judge, it falls back to the proximity rule rather than guessing.

**Trade-offs:** The veto depends on seeing the ball, so it improves as ball detection improves. The
strict touch rule stays available (`POSSESSION = "touch"`) for clean tracking data.
