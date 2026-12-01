# Harbor practice-games map (planning proposal, 2026-11-30)

**Status:** planning proposal only. Nothing here is approved to build, and no game code has changed.
**Source list:** `design/PRACTICE_GAMES_AND_VILLAGE_DIRECTION_2026-11-30.md` (Kevin, voice call ~17:28–17:35 PT: "I like it. Put it all in there.").
**Canonical skills:** `HARBOR_PREP_A_CURRICULUM_SPEC.md` (12 stops, 47 skills).

**Rules already decided (unchanged):**

- Practice games may earn avatar or streak rewards but **never lesson credit** (no-farming, DECISIONS 2026-11-25). Mastery (`secure`) is earned only in lessons, reviews and recitals.
- The mastery bar is unchanged: 9/10 first-try, Tiers 1–3, Day 1 → 3 → 6 `secure`, metrics never reduced for age.
- World 1 content stays inside Prep A: no rests, eighth notes, named intervals, hands together, accidentals, chords, or named pentascales. A game only uses notes, rhythms and dynamics the learner has already been taught.

## 1. Fit World 1 (Melody Harbor)

| Game | Harbor skills / stops | Harbor limits |
|---|---|---|
| **Echo game** | U03-S03 (echo 2–3 notes), U03-S04 (black-key mini-tunes), U05-S03 (rhythm echo), U06-S02 (C–D–E patterns), U07-S02 (LH C–B–A patterns), U08-S02 (RH C–G five-finger), U09-S02 (LH C-position patterns) | Copies the "watch me, now you" lesson flow (demo, then echo, same tempo). Models stay inside the notes already taught at that stop. |
| **Mystery note** | U01-S01 (black-key groups), U05-S02 (Middle C and every C), U06-S01 (C, D, E), U07-S01 (LH C, B, A), U08-S01 (F and G), U09-S01 (LH C3–G3) | Hear a note, find it on the keys. White keys C–G plus black keys, **within the taught range only** (black-key geography at first; letters unlock as the matching skill is taught). |
| **Rhythm drum** | U03-S02 (steady beat), U04-S02 (short and long), U05-S03 (rhythm echo), U06-S03 (note values) | Quarter, half and whole notes only at first. Dotted half may unlock after U06-S03. No rests or eighths. |
| **Dynamics game** | U04-S01 (`f` / `p`), U07-S04 (`mf`) | Scored play is `f` vs `p` only. `mf` play is coached practice (live "a little softer" / "a little louder", never scored, never dB) while `mfPlayScoring` is false. Ear-ID and symbol items may be scored. |
| **Finger match** | U05-S01 (finger numbers 1–5, both hands) | Anchored in a taught position (Middle C or C position). Finger is inferred honestly from pitch, as in the lesson skill. |
| **Flashcard races** | U06-S01, U06-S05 (musical alphabet A–G), U05-S02, U07-S01, U08-S01; later U10-S02, U11-S02, U12-S02 (staff letters) | Letter names within the Harbor range and already-taught set. No sharp/flat names. Timed fluency may use the invisible timer; no visible countdown unless the grown-up setting is on. |
| **Note catch** | Same letter-name skills as Flashcard races (U05-S02, U06-S01, U06-S05, U07-S01, U08-S01, then U10–U12 staff reading) | Notes fall toward the staff or keyboard; she plays (or names) each one before it lands. Harbor mode is **letter names within the taught range**, not named intervals. Unnamed step / skip / repeat may appear only after those reading skills are taught. |
| **Interval hop** | U03-S01 (up, down, same), U06-S05 (step / skip / repeat on letter-notes), U10-S02, U11-S02, U12-S02 (step / skip / repeat on the staff) | Direction first, then unnamed step / skip / repeat only. No 2nd / 3rd / 4th / 5th names. Anchors stay on known landmarks (Middle C, then bass F and treble G within Harbor ranges). |
| **Streak challenges** | Any Harbor skill, as a run of clean practice | Avatar / streak rewards only. A streak never grants lesson credit, never substitutes for Day 1 → 3 → 6 `secure`, and a hands-in-lap pause does not break or penalize a streak. |
| **Boss battles** | The four Recital Stage songs: U03-S05 (*Black-Key Buns*), U06-S04 (*Hot Cross Buns*), U08-S05 (*Mary Had a Little Lamb*), U12-S06 (*Ode to Joy*, world boss) | Boss battles **are** the recitals already in the Harbor map. They keep Recital Stage presentation and the existing mastery / next-world gate rules. Not a second, farmable copy of the same pieces. |

## 2. Fit World 1, with limits

| Game | Harbor skills / stops | Limits |
|---|---|---|
| **Duet mode** | Single-line play in time: U08-S03 (melody in time), U07-S03 / U09-S03 (hands take turns), recital melodies once taught | The learner plays one taught line. A villager may play a companion part the learner does **not** play. No `twoHandTrack:'together'`, no untaught notes, no left-hand bass companion under *Ode to Joy*. |
| **Spot the mistake** | Pattern and reading skills already taught: U06-S02, U08-S03, U08-S04, U10-S02/S03, U11-S02/S03, U12-S02/S03 | The error must be something she can already name or hear in Harbor (wrong letter, wrong direction, step vs skip, wrong rhythm value among quarter/half/dotted half/whole, or `f` vs `p`). No rests, eighths, accidentals, named intervals, or hands-together mistakes. |
| **Compose a song** | U04-S03 (question and answer), plus taught pitch sets from U06-S02, U07-S02, U08-S02, U09-S02 | **Taught notes only**, in a taught position. Rhythms limited to values she has learned. Playback is fine; publishing or scoring the composition as lesson credit is not. |

## 3. Later worlds (not Harbor)

| Game | Why it waits |
|---|---|
| **Sight-reading sprint** | Needs more range and reading vocabulary than Harbor's C3–G3 / C4–G4 / Middle C and C-position span. Harbor already has short sight-to-key lines inside U10-S03, U11-S03 and U12-S03; a timed sprint of unfamiliar pieces belongs later. |
| **Speed builder** (tempo rises each clean play) | Conflicts with Harbor's mastery-over-rushing stance and with `effortCooldown`. Fluency already has an invisible response window at Tier 3; a game that keeps pushing tempo is a later-world idea, if it is used at all. |

## 4. Under consideration (not decided)

**Performance battle** (Kevin's nephew's idea; Kevin: it could be in there "if it wasn't horrible," and it could be how boss battles work). Still under consideration, not approved.

Planning guidance if it is ever designed: damage or progress should come from **accuracy, not speed**; there should be **no harsh fail for young learners**; and it should stay **optional**, never a required gate. It must not replace or farm the Recital Stage mastery path, and it must respect the no-visible-timer default.

Posted by Coding Agent (Grok) for Kevin.
