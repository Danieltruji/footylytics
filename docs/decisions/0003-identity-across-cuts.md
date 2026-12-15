# Decision 3: Appearance embeddings for identity across camera cuts

*2026-12-08*

**Problem:**
- Broadcasts cut between the wide camera, close-ups and other angles.
- Motion-based trackers (ByteTrack) lose every id at a cut.
- Jersey numbers are often unreadable in wide shots.
- Pitch position is unavailable in close-ups.

**Decision:** Keep one gallery per real player, holding OSNet appearance embeddings. Match new
tracklets after each cut with Hungarian assignment on a cost made of:
- appearance distance (the main signal);
- jersey-number agreement;
- pitch-position plausibility (wide to wide, short gaps only).

Team is a hard gate. When the cost is too high, start a provisional id and merge it once a jersey read
or a strong embedding match arrives. Fine-tune OSNet on SoccerNet Re-ID.

**Why:** Each signal fails somewhere the others don't:
- jersey-only identity fails in wide shots;
- position-only fails across close-ups;
- SoccerNet's PRTReid baseline is stronger but heavier than this project's scope allows.

**Trade-offs:** Adds a training step and a gallery-quality heuristic. Measured by id switches per cut
(see [evaluation](../evaluation.md)).
