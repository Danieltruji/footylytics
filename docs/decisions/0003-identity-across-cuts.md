# ADR 0003: Appearance embeddings for identity across camera cuts

**Status:** Accepted, 2026-12-08

**Context:**
- Broadcasts cut between the wide camera, close-ups and other angles.
- Motion-based trackers (ByteTrack) lose every ID at a cut.
- Jersey numbers are often unreadable in wide shots.
- Pitch position is unavailable in close-ups.

**Decision:** Keep one gallery per real player, holding OSNet appearance embeddings (separate wide and close views). Match new tracklets after each cut with Hungarian assignment on a cost made of:
- appearance distance (main signal)
- jersey-number agreement
- pitch-position plausibility (wide→wide, short gap only)

Team is a hard gate. When the cost is too high, start a provisional ID and merge it once a jersey read or a strong embedding match arrives. Fine-tune OSNet on SoccerNet Re-ID.

**Alternatives considered:**
- Jersey-only identity: fails in wide shots.
- Position-only: fails across close-ups.
- SoccerNet's PRTReid baseline: stronger, but heavier, and more than the timeline allows.

**Consequences:** Adds a training step (Colab) and a gallery-quality heuristic. Measured by ID switches per cut and Re-ID rank-1.
