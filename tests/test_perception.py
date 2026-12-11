import numpy as np
import pytest

from footylytics.calib.pitch import landmarks
from footylytics.ingest.shots import label_shots
from footylytics.teams.classifier import assign_goalkeepers, vote
from footylytics.track.tracker import foot_point, interpolate_ball


def test_landmarks_are_symmetric_and_in_bounds():
    L = landmarks()
    assert L.shape == (32, 2)
    assert np.abs(L[:, 0]).max() == pytest.approx(52.5) and np.abs(L[:, 1]).max() == pytest.approx(34)
    assert L[8] == pytest.approx([-41.5, 0])          # left penalty spot
    assert L[21] == pytest.approx([41.5, 0])          # right penalty spot
    assert L[0] == pytest.approx([-52.5, 34])         # far-left corner is +y (far touchline)


def test_homography_roundtrip():
    cv2 = pytest.importorskip("cv2")
    from footylytics.calib.pitch import HomographySmoother, apply, fit_homography

    # a synthetic camera: perspective projection of the pitch landmarks
    H_true = np.array([[12.0, 3.0, 960.0], [0.5, -6.0, 540.0], [0.0, 0.004, 1.0]])
    px = apply(H_true, landmarks())
    conf = np.ones(32)
    conf[:20] = 0.0                                    # only 12 landmarks visible
    H = fit_homography(px, conf)
    assert H is not None
    assert np.abs(apply(H, px[25:]) - landmarks()[25:]).max() < 1e-3
    assert fit_homography(px, np.zeros(32)) is None    # too few reliable keypoints
    sm = HomographySmoother()
    assert np.allclose(sm.update(H), H) and sm.current is not None
    sm.reset()
    assert sm.current is None
    assert cv2 is not None


def test_interpolate_ball_fills_short_gaps_only():
    b = interpolate_ball([[0, 0], None, None, [3, 3], None, None, None, None, [9, 9]], max_gap=3)
    assert b[1] == pytest.approx([1, 1]) and b[2] == pytest.approx([2, 2])
    assert b[4] is None                                 # gap of 4 is too long


def test_foot_point():
    assert foot_point(np.array([[10, 20, 30, 80]])).tolist() == [[20, 80]]


def test_label_shots():
    shots = label_shots([0, 0, 0, 1, 1, 1, 1], [True, True, False, False, False, True, False])
    assert [(s["start"], s["end"], s["type"]) for s in shots] == [(0, 2, "wide"), (3, 6, "close")]


def test_team_vote_and_goalkeepers():
    assert vote({1: [0, 0, 1], 2: [1, 1]}) == {1: 0, 2: 1}
    team_xy = {0: [np.array([-20.0, 0])], 1: [np.array([15.0, 0])]}
    assert assign_goalkeepers({7: np.array([-48.0, 2]), 8: np.array([49.0, -1])}, team_xy) == {7: 0, 8: 1}


def test_cut_detector_catches_same_camera_cut_but_not_a_pan():
    cv2 = pytest.importorskip("cv2")
    from footylytics.ingest.shots import CutDetector

    rng = np.random.default_rng(0)
    blobs = (rng.random((18, 60, 3)) * 255).astype(np.uint8)
    scene = cv2.resize(blobs, (1200, 360), interpolation=cv2.INTER_CUBIC)   # large high-contrast shapes
    other = np.ascontiguousarray(scene[:, ::-1])                       # same colours, different layout
    det = CutDetector()
    pan = [det(np.ascontiguousarray(scene[:, x:x + 640])) for x in range(0, 200, 4)]   # slow pan: no cuts
    assert not any(pan)
    assert det(np.ascontiguousarray(other[:, 300:940]))               # jump to a different view: a cut
