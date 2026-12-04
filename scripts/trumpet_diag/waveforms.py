"""Cup pressure, lip flow and lip displacement over three cycles of written C4 for a few lips
(docs/TRUMPET_PLAN.md, TP2). Argument: the PNG to write."""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from varimu.woodwind import lips  # noqa: E402
from varimu.woodwind import trumpet_lab as lab  # noqa: E402
from varimu.woodwind.brass import FS_SIM, hz  # noqa: E402

MU = lab.GEO.lip_mu
cases = [
    ("baseline r0.85 over4", lips.Lip(mu=MU), 0.85, 4.0),
    ("baseline r0.85 over8", lips.Lip(mu=MU), 0.85, 8.0),
    ("pressed0.4 r0.9 over4", lips.Lip(mu=MU, h_offset_m=-4e-4), 0.9, 4.0),
    ("area1 r0.85 over8", lips.Lip(mu=MU, area_exp=1.0, smooth_m=0.0), 0.85, 8.0),
]
m = lab.written("C4")
fig, axes = plt.subplots(len(cases), 1, figsize=(10, 2.6 * len(cases)), sharex=True)
for ax, (name, lip, r, ov) in zip(axes, cases, strict=True):
    pm = ov * 7 * hz(m)
    h = lab.blow(lip, m, r, pm, keep=True)
    o = h.out
    n = int(FS_SIM / hz(m) * 3)
    a = int(0.5 * FS_SIM)
    t = np.arange(n) / FS_SIM * 1e3
    ax.plot(t, o["mouthpiece"][a : a + n] / pm, label="cup / p_mouth")
    ax.plot(t, o["flow"][a : a + n] / max(o["flow"][a : a + n].max(), 1e-12), label="flow (norm)")
    ax.plot(t, o["h"][a : a + n] * 1e3, label="h (mm)")
    ax.axhline(0, color="k", lw=0.5)
    ax.set_title(
        f"{name}: speaks {h.speaks} cup h1-6 {h.cup.harmonics_db[:6].round(0)} "
        f"open {h.open_share:.2f}"
    )
    ax.legend(fontsize=7, loc="upper right")
axes[-1].set_xlabel("ms")
fig.tight_layout()
fig.savefig(Path(sys.argv[1]))
