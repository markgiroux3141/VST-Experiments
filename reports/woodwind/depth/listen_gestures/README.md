# Step 4 (D7): the players' breath between tongued notes (2026-12-03, third session)

Each file is one phrase twice, 0.6 s apart, each at -20 LUFS: **today's breath first** (`clarinet.GESTURES`
"smooth": the breath held, then off after 0.25 s, a +20 % bump on every tongued note), **then Pàmies-Vilà et
al. 2018's** ("measured": the breath constant through portato, dipping by their P_d between staccato notes, the
bump only after a real silence). Same clarinet, same keys, same dynamic: only the breath differs. Numbers:
docs/CLARINET_DEPTH_PLAN.md "Step 4 (D7)", `pv_gestures/table.md` against `pv_smooth/table.md`.

| File | What | Listen for |
|---|---|---|
| `ours_portato_120_f.wav` | their melody, bars 1-2, portato, quarter = 60 (eighths 120), forte | today each note gets a little push at its start; measured the line is even, the notes start softer (22 -> 29 ms to steady, theirs 33) |
| `ours_portato_60_p.wav` | bar 1, portato, slow, piano | the attacks: today 19 ms to the steady level, measured 48 (players 48) |
| `ours_staccato_60_p.wav` | bar 1, slow staccato, piano | today the breath falls to nothing in each gap and comes back with a bump; measured it dips 1.2 kPa (theirs 1.2) and returns: the attacks are slower than the players' (55 ms vs 38) |
| `ours_staccato_120_f.wav` | bars 1-2, fast staccato, forte | a 0.8 kPa dip (theirs 0.8) instead of the bump |
| `bench_clarion_tongued_repeats_mf.wav` | the phrase bench's repeated tongued clarion eighths, mf | the re-tongued written B4s: today 3 of 4 late (48-56 ms to pitch), measured none |
| `bench_clarion_tongued_scale_p.wav` | the bench's tongued clarion scale, p | the same at piano (none late either way) |
