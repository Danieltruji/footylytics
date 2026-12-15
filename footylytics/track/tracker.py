"""Frame-to-frame tracking of people (ByteTrack) and ball smoothing.

ByteTrack keeps ids within a camera shot. Identities across cuts are the job of
footylytics.identity (Decision 3); here a cut simply starts fresh tracks.
"""
from __future__ import annotations

import numpy as np


class PeopleTracker:
    def __init__(self, fps: float, memory_s: float = 2.0):
        """fps: rate of the frames actually processed (video fps / stride)."""
        import supervision as sv

        self._sv, self.fps, self.memory_s = sv, fps, memory_s
        self.reset()

    def reset(self) -> None:
        # lost_track_buffer is scaled by ByteTrack against 30 fps, so give it the real processing rate
        self.bt = self._sv.ByteTrack(frame_rate=max(int(round(self.fps)), 1),
                                     lost_track_buffer=int(round(30 * self.memory_s)),
                                     minimum_matching_threshold=0.8)

    def update(self, boxes: np.ndarray, conf: np.ndarray, cls: np.ndarray):
        """Returns (boxes, track_ids, cls) for tracked people this frame."""
        det = self._sv.Detections(xyxy=boxes.astype(np.float32), confidence=conf.astype(np.float32),
                                  class_id=cls.astype(int))
        out = self.bt.update_with_detections(det)
        return out.xyxy, out.tracker_id.astype(int), out.class_id.astype(int)


def interpolate_ball(ball_xy: list, max_gap: int) -> list:
    """Fill gaps of up to `max_gap` frames in a list of (x, y) | None by linear interpolation."""
    out = list(ball_xy)
    known = [i for i, b in enumerate(out) if b is not None]
    for a, b in zip(known, known[1:], strict=False):
        gap = b - a
        if 1 < gap <= max_gap + 1:
            pa, pb = np.asarray(out[a], float), np.asarray(out[b], float)
            for k in range(1, gap):
                out[a + k] = (pa + (pb - pa) * k / gap).tolist()
    return out


def foot_point(boxes: np.ndarray) -> np.ndarray:
    """Bottom-centre of each box: where the player touches the pitch. (N, 2) pixels."""
    b = np.atleast_2d(boxes)
    return np.column_stack([(b[:, 0] + b[:, 2]) / 2, b[:, 3]])
