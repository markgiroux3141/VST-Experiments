"""The contact sweep's lip (scripts/oboe_blade.py, docs/OBOE_CONTACT_SWEEP_HANDOFF.md): the lip
behind a contact layer reduces to L-D's lumped lip as the contact stiffens and to the free blade
as it softens."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import oboe_blade as B  # noqa: E402

F_HZ = np.array([0.0, 233.0, 1000.0, 3000.0, 6000.0])


def _response(contact: tuple | None, tension: str = "medium") -> np.ndarray:
    b = B.Beam(kappa=B.fit_kappa())
    if contact is None:
        b.add_lip(5e-3, B.GAZENGEL_LIP[tension])
    else:
        b.add_lip_contact(5e-3, B.GAZENGEL_LIP[tension], *contact)
    return b.tip_response(F_HZ)


def test_a_stiff_contact_is_the_lumped_lip():
    for tension in ("small", "medium", "high"):
        lumped = _response(None, tension)
        stiff = _response((1e13, 0.1), tension)
        assert np.max(np.abs(stiff - lumped) / np.abs(lumped)) < 1e-6


def test_a_soft_contact_is_the_free_blade():
    free = B.Beam(kappa=B.fit_kappa()).tip_response(F_HZ)
    soft = _response((1e-6, 1e-8))
    assert np.max(np.abs(soft - free) / np.abs(free)) < 1e-6


def test_contact_names_round_trip():
    name = B.contact_name("high", 5.0, 14700.0, 0.928)
    sp = B.blade_spec(name)
    assert name == "c_high_5_k14700_r0.928"
    assert sp["contact"] == {"k_n_m": 14700.0, "r_ns_m": 0.928} and sp["contact_mm"] == 5.0
