"""The trumpet's player (varimu/woodwind/trumpet_player.py): its controls do what its habits say."""

from __future__ import annotations

import numpy as np

from varimu.woodwind import brass
from varimu.woodwind import trumpet_player as tp
from varimu.woodwind.brass import FS_SIM, hz

CHART = brass.Chart(3, lambda m: (np.zeros(3), 0.9 * hz(m)), "test")


def line():
    return [
        tp.LineNote(65, 0.3, 0.4),
        tp.LineNote(67, 0.75, 0.4),  # detached within the line (a 50 ms gap)
        tp.LineNote(69, 1.15, 0.4, slurred=True),
        tp.LineNote(65, 2.0, 1.6),  # after a rest, long
    ]


def test_the_same_seed_plays_the_same():
    a = tp.controls(line(), CHART, 4.0, seed=3)
    b = tp.controls(line(), CHART, 4.0, seed=3)
    c = tp.controls(line(), CHART, 4.0, seed=4)
    assert np.array_equal(a.mouth_pa, b.mouth_pa) and np.array_equal(a.tongue, b.tongue)
    assert not np.array_equal(a.mouth_pa, c.mouth_pa)


def test_timing_endings_and_the_tongue():
    h = tp.Habits()
    ctl = tp.controls(line(), CHART, 4.0, h, seed=1)

    def at(t: float) -> int:
        return int(round(t * FS_SIM))

    # the tongue opens lead_s before each tongued onset, and is open by then + its release
    assert ctl.tongue[at(0.3 - h.lead_s) - 2] == 1.0
    assert ctl.tongue[at(0.3 - h.lead_s + h.tongue_release_s) + 2] < 1e-6
    # a detached note in the line: the tongue seals in the gap
    gap = 0.3 + h.sounding_share * 0.45
    assert ctl.tongue[at(gap + h.tongue_close_s) + 2] == 1.0
    # a slur: the tongue stays open
    assert ctl.tongue[at(1.15)] < 1e-6
    # before the rest: the breath down by the note's written end, the tongue sealing after
    assert ctl.mouth_pa[at(1.55) + 2] == 0.0
    assert ctl.tongue[at(1.55 + 0.01 + h.tongue_close_s) + 2] == 1.0


def test_the_breath_wanders_by_its_habit():
    h = tp.Habits(swell_db=0.0)
    ctl = tp.controls(line(), CHART, 4.0, h, seed=1)
    calm = tp.controls(line(), CHART, 4.0, tp.Habits(swell_db=0.0, breath_wander=0.0), seed=1)
    a, b = int(2.3 * FS_SIM), int(3.4 * FS_SIM)
    ratio = ctl.mouth_pa[a:b] / calm.mouth_pa[a:b]
    assert 0.6 * h.breath_wander < np.std(ratio) < 1.6 * h.breath_wander
