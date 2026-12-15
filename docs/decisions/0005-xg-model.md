# Decision 5: A simple, fitted xG model on StatsBomb open data

*2026-12-11*

**Problem:** Shots need an expected-goals value. The first version used hand-set coefficients.

**Decision:** Logistic regression on distance and angle to goal, fitted on non-penalty shots from 120
men's matches across competitions, split 80/20 by match (`scripts/train_xg.py`).

**Why:** StatsBomb's open data is free with attribution, includes shot outcomes, and includes
StatsBomb's own xG to compare against. A two-feature model is calibrated and explainable: its
coefficients read directly as "further and narrower is worse".

| 660 test shots from unseen matches | Log loss | Brier | AUC |
|---|---|---|---|
| Hand-set coefficients | 0.261 | 0.0746 | 0.764 |
| **Fitted** | **0.253** | **0.0705** | 0.764 |
| StatsBomb xG | 0.230 | 0.0633 | 0.799 |

**Trade-offs:**
- Below StatsBomb's richer model. Features available from tracking that could close the gap:
  defenders in the shooting cone, goalkeeper position, pressure on the shooter.
- High-xG shots (0.4 and above) were optimistic on a small test sample (18 shots).
