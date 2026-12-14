import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

from footylytics.calib.pitch import apply  # noqa: E402
from footylytics.calib.verify import check, line_mask, line_score, refine, template  # noqa: E402

# a synthetic broadcast camera: pitch metres -> pixels (perspective, 1920x1080)
G = np.array([[14.0, 2.5, 960.0], [0.4, -9.0, 620.0], [0.0, 0.006, 1.0]])
H_TRUE = np.linalg.inv(G)                          # pixels -> pitch, as the pipeline stores it


def synthetic_frame() -> np.ndarray:
    img = np.zeros((1080, 1920, 3), np.uint8)
    img[:] = (40, 140, 40)                         # grass (BGR)
    pts = apply(G, template())
    for p in pts.astype(int):
        if 0 <= p[0] < 1920 and 0 <= p[1] < 1080:
            cv2.circle(img, tuple(int(v) for v in p), 2, (235, 235, 235), -1)
    return img


def shifted(H: np.ndarray, dx: float, dy: float = 0.0) -> np.ndarray:
    """H followed by a pitch-space shift of (dx, dy) metres."""
    T = np.array([[1.0, 0, dx], [0, 1.0, dy], [0, 0, 1.0]])
    return T @ H


def test_correct_calibration_scores_higher_than_a_wrong_one():
    mask = line_mask(synthetic_frame())
    good, bad = line_score(H_TRUE, mask), line_score(shifted(H_TRUE, 6.0), mask)
    assert good is not None and bad is not None and good > 0.6 and good > bad + 0.3


def test_refine_pulls_a_slightly_wrong_calibration_back_onto_the_lines():
    img = synthetic_frame()
    H_off = shifted(H_TRUE, 1.5, -1.0)
    H_ref, c0, c1 = refine(H_off, line_mask(img))
    probe = np.array([[x, y] for x in (400.0, 960.0, 1500.0) for y in (700.0, 900.0)])
    err_before = np.median(np.linalg.norm(apply(H_off, probe) - apply(H_TRUE, probe), axis=1))
    err_after = np.median(np.linalg.norm(apply(H_ref, probe) - apply(H_TRUE, probe), axis=1))
    assert c1 < c0 and err_after < 0.5 * err_before


def test_check_grades_and_never_makes_a_good_calibration_worse():
    img = synthetic_frame()
    H, quality, cost = check(H_TRUE, img)
    probe = np.array([[960.0, 800.0], [500.0, 900.0]])
    assert np.abs(apply(H, probe) - apply(H_TRUE, probe)).max() < 1.0
    assert quality in ("good", "low") and cost >= 0


def test_a_negative_scale_homography_is_still_in_front_of_the_camera():
    mask = line_mask(synthetic_frame())
    flipped = -H_TRUE                               # the same camera, scaled by -1
    assert line_score(flipped, mask) == pytest.approx(line_score(H_TRUE, mask))


def test_grade_rejects_a_collapsed_template_but_not_a_tight_fit():
    from footylytics.calib.verify import coverage, grade

    shape = (1080, 1920)
    assert coverage(H_TRUE, shape) > 0.3
    assert grade(H_TRUE, 5.0, shape) == "good"      # a tight fit is not suspicious by itself
    squash = np.diag([8.0, 8.0, 1.0]) @ H_TRUE      # the whole pitch shrunk into a sliver of the image
    assert coverage(squash, shape) < 0.3 and grade(squash, 5.0, shape) == "low"
