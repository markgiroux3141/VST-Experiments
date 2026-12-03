"""VN5d, bowing (docs/VIOLIN_PLAN.md "Bowing"): which way the bow moves on each stroke.

The rule of the down-bow (model knowledge, as commonly taught: a bar's first beat on a down-bow, an
upbeat on an up-bow) against alternation: strokes alternate (the score's slurs are the strokes),
and where alternation would take a downbeat up-bow the player hooks two strokes the same way
(cheaply in a rest, where the bow can be retaken). The CNSM soloist's 9 takes each of his Bach
Allemanda and his Tchaikovsky (``scripts/violin_bowing.py cnsm``, the motion capture) bow 97 % / 95
% of slurred pairs the same way and change at 98 % / 86 % of new slurs; his downbeats are down-bows
(Bach 4 of 4, its upbeat up; Tchaikovsky 5 of 6), and his one hook (Tchaikovsky bar 25) keeps the
next downbeat down.

``plan(strokes)`` -> +1 (down) / -1 (up) per stroke. In the model the bow's place along the stick is
fixed at its middle (docs/VIOLIN_PLAN.md "Gaps"), so a stroke's direction isn't heard yet; the plan
is recorded and the player follows it (``player.perform(bow_dirs=)``).
"""

from __future__ import annotations

from dataclasses import dataclass

# provisional (model knowledge): a downbeat up-bow costs more than one hook, less than two
DOWNBEAT_UP = 1.0
HOOK = 0.6
HOOK_IN_REST = 0.1
# a downbeat inside a stroke (a slur over the barline) taken up-bow, x DOWNBEAT_UP: the rule is the
# bar's first beat's, slurred or not (the soloist hooks at Tchaikovsky bar 25 so that bar 26's C#5,
# inside its slur, comes down); 0 = session 22's plan (downbeats only where a stroke starts)
INNER_DOWNBEAT = 1.0
REST_S = 0.05


@dataclass(frozen=True)
class Stroke:
    t0: float
    t1: float
    downbeat: bool  # it starts on a bar's first beat
    rest_before: bool = False
    inner_downbeat: bool = False  # a bar's first beat falls inside it (a slur over the barline)


def _up_cost(s: Stroke) -> float:
    return DOWNBEAT_UP * (1.0 if s.downbeat else INNER_DOWNBEAT if s.inner_downbeat else 0.0)


def plan(strokes: list[Stroke]) -> list[int]:
    """The cheapest directions (a two-state Viterbi)."""
    if not strokes:
        return []
    cost = {d: (_up_cost(strokes[0]) if d < 0 else 0.0) for d in (1, -1)}
    back = []
    for s in strokes[1:]:
        nc, bk = {}, {}
        for d in (1, -1):
            best = None
            for q in (1, -1):
                c = cost[q] + (0.0 if q != d else (HOOK_IN_REST if s.rest_before else HOOK))
                if best is None or c < best[0]:
                    best = (c, q)
            nc[d] = best[0] + (_up_cost(s) if d < 0 else 0.0)
            bk[d] = best[1]
        cost = nc
        back.append(bk)
    d = min(cost, key=cost.get)
    out = [d]
    for bk in reversed(back):
        d = bk[d]
        out.append(d)
    return out[::-1]


# A slur longer than the bow is divided at a downbeat inside it (docs/VIOLIN_PLAN.md "The divided
# slur"): the CNSM soloist's undivided slurs take up to 0.90 of his bow (medians over his 9 takes),
# his one divided slur (Tchaikovsky bars 23-24, changed at bar 24's downbeat in 9 of 9) would take
# 1.33 (min 1.11); between them, provisional
DIVIDE_NEED = 1.0


def divide_slurs(sch, need_bows=DIVIDE_NEED):
    """``sch`` with each slur that would need more than ``need_bows`` of the bow at its notes'
    dynamics (``player.dynamics``' speed x each note's length over ``player.BOW_LENGTH_M``) divided
    at the downbeat inside it that best halves the need (again while a part needs more); a slur with
    no downbeat inside is left whole (the player slows it to fit: ``player.BOW_PLAN``). -> (the new
    schedule, [(bar, note index of the slur's new stroke start), ...])."""
    import dataclasses

    from .player import BOW_LENGTH_M, dynamics

    vel_at = {}
    for e in sch.events:
        if e.on:
            vel_at.setdefault(round(e.t_s, 6), e.vel)
    need = [
        (b - a) * dynamics(vel_at.get(round(a, 6), 0.5))[0] / BOW_LENGTH_M
        for a, b, *_r in sch.notes
    ]
    stroke = [n[5] for n in sch.notes]
    nxt = max(stroke) + 1
    cuts = []
    groups = {}
    for i, s in enumerate(stroke):
        groups.setdefault(s, []).append(i)
    work = list(groups.values())
    while work:
        idx = work.pop()
        total = sum(need[i] for i in idx)
        inner = [k for k in range(1, len(idx)) if abs(sch.notes[idx[k]][4]) < 1e-6]
        if total <= need_bows or not inner:
            continue
        k = min(inner, key=lambda k: abs(sum(need[i] for i in idx[:k]) - total / 2))
        for i in idx[k:]:
            stroke[i] = nxt
        nxt += 1
        cuts.append(idx[k])
        work += [idx[:k], idx[k:]]
    if not cuts:
        return sch, []
    notes = [(*n[:5], s, n[6]) for n, s in zip(sch.notes, stroke, strict=True)]
    spans: dict = {}
    for a, b, _m, _bar, _beat, s, _f in notes:
        lo, hi = spans.get(s, (a, b))
        spans[s] = (min(lo, a), max(hi, b))
    keys = []
    for i in sorted(cuts):
        k = sum(1 for j in range(i) if sch.notes[j][3] == sch.notes[i][3])
        keys.append((sch.notes[i][3], k))
    return dataclasses.replace(sch, notes=notes, strokes=sorted(spans.values())), keys


def schedule_strokes(sch) -> tuple[list[Stroke], list[int]]:
    """A ``score.Schedule``'s strokes (its slurs: notes sharing a stroke number) in time order, and
    each note's stroke index."""
    order: list[int] = []
    first: dict[int, tuple] = {}
    span: dict[int, list[float]] = {}
    inner: set = set()
    for n in sch.notes:
        st = n[5]
        if st in first and abs(n[4]) < 1e-6:
            inner.add(st)
        if st not in first:
            first[st] = n
            order.append(st)
            span[st] = [n[0], n[1]]
        span[st][0] = min(span[st][0], n[0])
        span[st][1] = max(span[st][1], n[1])
    idx = {st: k for k, st in enumerate(order)}
    out = []
    prev_end = None
    for st in order:
        a, b = span[st]
        out.append(
            Stroke(
                a,
                b,
                abs(first[st][4]) < 1e-6,
                prev_end is not None and a - prev_end > REST_S,
                st in inner,
            )
        )
        prev_end = b
    return out, [idx[n[5]] for n in sch.notes]
