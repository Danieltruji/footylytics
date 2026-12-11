# ADR 0005: A simple, fitted xG model on StatsBomb open data

**Status:** Accepted, 2026-12-11

**Context:** Shots need an expected-goals value. The placeholder was hand-set. StatsBomb's open data is free with attribution and includes shot outcomes and StatsBomb's own xG for comparison.

**Decision:** Logistic regression on distance and angle to goal, fitted on non-penalty shots from 120 men's matches across competitions, split 80/20 by match (`scripts/train_xg.py`).

**Results (660 test shots from unseen matches):**

| Model | Log loss | Brier | AUC |
|---|---|---|---|
| Hand-set placeholder | 0.261 | 0.0746 | 0.764 |
| **Fitted (ours)** | **0.253** | **0.0705** | 0.764 |
| StatsBomb xG | 0.230 | 0.0633 | 0.799 |

**Consequences:**
- Calibrated, explainable probabilities, with coefficients that read directly as "further and narrower is worse".
- Below StatsBomb's richer model. Candidate features we can get from tracking: defenders in the shooting cone, goalkeeper position, pressure on the shooter.
- High-xG shots (>= 0.4) were optimistic on a small test sample (18 shots).
- Attribution is in the README.
