import numpy as np

from footylytics.identity.embed import FragmentGallery
from footylytics.teams.classifier import team_switches


def labels_at(t, segments):
    """Team label at each time, from [(until_t, label), ...]."""
    out = []
    for x in t:
        out.append(next(lab for until, lab in segments if x < until))
    return np.array(out)


def test_a_swap_between_players_is_found_where_it_happens():
    t = np.arange(0, 12, 0.16)
    lab = labels_at(t, [(6.7, 0), (99, 1)])
    cuts = team_switches(t, lab, np.full(len(t), 0.6))
    assert len(cuts) == 1 and abs(cuts[0] - 6.7) < 0.2


def test_a_short_blip_is_not_a_swap():
    t = np.arange(0, 12, 0.16)
    lab = labels_at(t, [(4.0, 0), (4.5, 1), (99, 0)])     # half a second of the other colour: an opponent in front
    assert team_switches(t, lab, np.full(len(t), 0.6)) == []


def test_a_lone_odd_sample_at_the_start_is_not_a_swap():
    t = np.arange(0, 8, 0.16)
    lab = np.zeros(len(t), int)
    lab[0] = 1
    assert team_switches(t, lab, np.full(len(t), 0.6)) == []


def test_unconfident_samples_are_ignored():
    t = np.arange(0, 12, 0.16)
    lab = labels_at(t, [(6.0, 0), (99, 1)])
    conf = np.where(t >= 6.0, 0.02, 0.6)                  # the "other team" part is all low confidence
    assert team_switches(t, lab, conf) == []


def test_split_moves_later_crops_to_the_new_track():
    g = FragmentGallery()
    box = np.array([[0, 0, 20, 200]])
    for frame in range(10):
        g.add([7], box, np.array([[1.0, 0.0] if frame < 5 else [0.0, 1.0]]), frame=frame)
    g.split(7, 99, from_frame=5)
    fp = g.fingerprints()
    assert np.allclose(fp[7], [1, 0]) and np.allclose(fp[99], [0, 1])
