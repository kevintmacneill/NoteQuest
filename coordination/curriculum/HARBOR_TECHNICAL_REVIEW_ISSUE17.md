# NoteQuest Melody Harbor: independent technical and interaction curriculum review

**Assignment:** Control Tower issue #17 (`kevintmacneill/Control-Tower-Portfolio`), "NoteQuest: Melody Harbor technical and interaction independent review"
**Reviewer:** Claude (Anthropic), Claude Code session, 2026-12-17 PT
**For:** Kevin MacNeill, to be integrated by the coordinating ChatGPT thread
**Mode:** Read-only. Nothing was edited, committed, merged or published in either repository, and Control Tower `main` was not changed.

**Final verdict: `RETURN_FOR_CORRECTION`** (reasons in §1.4)

---

## 0. Evidence, pins, disclosure and limits

### 0.1 Frozen evidence I used

| Item | Pin | Verified |
|---|---|---|
| Control Tower review snapshot | `21e5281a089feb1ca5ea4e0e8579061272e43b11` | fetched by exact SHA |
| `melody-harbor-integrated-lessons-v0.2.md` | blob `6898736be9add9d26526f76272ddb7cfa64098b8` | matches the predecessor blob cited by the banks and v0.3 |
| `melody-harbor-exercise-bank-index-v0.1.md` | blob `6d2028b8254d25f05dafbbbd3e34a3c4a779b967` | — |
| `melody-harbor-lessons-01-02-exercise-bank-v0.1.md` | blob `22d62c4da61161c1ec70a49a245f1573774146ae` | matches cited blob |
| `melody-harbor-lessons-03-08-exercise-bank-v0.1.md` | blob `f5b34909a260ff223aebc8508dac84552210c166` | — |
| `melody-harbor-lessons-09-12-exercise-bank-v0.1.md` | blob `3929e658764fba8c08f9a3679b9d729afa2e6090` | — |
| `melody-harbor-lessons-13-16-exercise-bank-v0.1.md` | blob `e77b168328a03ab2b482407f756f3328c9e1a25f` | — |
| `melody-harbor-curriculum-review-v0.3.md` | blob `719dec9014a6e4a7713f62d4eeb4ee83ecb8cb93` | matches cited blob; **read only after my initial findings were recorded** (§0.4) |
| NoteQuest source | `0f48b2b5bc5cad8cb9ba04aad383d34cb6c30eaa` | checked out at that exact commit |
| `coordination/curriculum/HARBOR_PREP_A_CURRICULUM_SPEC.md` | blob `e87b555f4681bffad305a9af5b7fba70701abef1` | exact match |
| `coordination/curriculum/HARBOR_V34_RECONCILIATION.md` | blob `dfd926cc94adca6a99811a05e83574995c7e24ba` | exact match |
| `index.html` | blob `a5d3f790c8288b4907689d6d81f3024d0f04bec6` | exact match (engine `VERSION='1.10.1'`, curriculum `3.2`) |

I also inspected `assets/nq-activity.js`, `assets/nq-harbor.js`, `assets/nq-rhythm-v0.1.js`, `assets/nq-lesson-route.js`, the curriculum JSON files and `tests/`. Every quoted line number below refers to the pinned commit.

### 0.2 Checks for later drift (not used in place of the frozen baseline)

- **NoteQuest `main`:** `origin/main` is still `0f48b2b…` (committed 2026-11-30), so there is no drift on `main`. Several open draft PRs touch exactly the capabilities under review: #152 (E1–E3 9/10 scoring), #195 (rescue of #172, "lessons listen to the piano"), #197 (rescue of #174, cool-down), #182 (decaying-strike onset guard), #186 (full piano sweep), #185 (device setup) and #193 (variety). **None is merged.** I treat their capabilities as *proposed, not existing*. #195 and #197 report `mergeable_state: dirty`.
- **Control Tower `main`:** the current head `37d2b654…` adds only `lesson-scene-design-v0.1.md` and `v0.2.md` (selectable human instructors, roughly four personas). I did not substitute them. They are relevant only to the narration and asset multiplication noted in §6.

### 0.3 Disclosure of prior involvement

- I am a Claude model. **Claude sessions wrote `HARBOR_V34_RECONCILIATION.md`** (it names "Claude" as author and states "Claude never reviews Claude", §0/§1). Claude sessions also wrote much of the `index.html` engine and draft PRs #172/#174 (now #195/#197). I have no memory of those sessions. I read them here as documents, but this is the same model family reviewing its own prior design, which carries a self-review bias risk.
- Findings that criticise V34 or the Claude-authored engine (F-01, F-02, F-03, F-10, F-13) are **independently derived from source text and from executed probes**. Even so, a non-Claude reviewer should confirm them before they are acted on.
- Where I rely on V34 or engine comments for *intended* behaviour, I label it a **design assumption**, not a verified fact.
- I did not consult Grok's independent educational review.

### 0.4 Order of reading

My initial independent findings were written to a timestamped file (`initial-findings.md`, recorded 2026-12-17 22:15:16 UTC) before I opened `melody-harbor-curriculum-review-v0.3.md`. §11 compares the two.

### 0.5 What I ran, and what I did not do

- **Ran:** `tests/run_engine_tests.sh` at the pin (exit 0). Node probes against the real extracted engine (`/tmp/nq-engine.js`), results quoted in F-01 to F-04. Python scripts that reproduce ID coverage, the 148/592 counts and every measured bar.
- **Not done:**
  - No browser or tablet run, no real-piano or microphone test, no TalkBack test, no network capture.
  - No educator certification.
  - No exact Alfred page equivalence asserted.
  - Statements about Android echo-cancellation and latency behaviour, and typical tablet dp widths, come from general engineering knowledge. They are marked **device-test required**.

---

## 1. Overall technical review report

### 1.1 What is sound and independently verified

- **Coverage:** 47 canonical skill IDs in the spec, 47 mappings in the integrated crosswalk, 47 across the four banks. Zero missing, extra or duplicate IDs.
- **Bank counts:** 148 category groups and 592 example specifications reproduce exactly (24/96, 50/200, 34/136, 40/160). Every group has exactly 4 non-empty, textually distinct strings.
- **Bar arithmetic:**
  - All 64 measured bank examples, containing 132 bars, sum correctly in 3/4 or 4/4.
  - Every "N attacks" claim is correct.
  - All 12 original lesson tunes (33 bars) are valid.
  - Recital catalog entries are correct: `hcb` has 13 events in 16 beats, `mary` 26 events in 32 beats, `ode` 28 events in 32 beats, all aligned to complete 4/4 bars. The bank's recital phrase transcriptions match `index.html:515-518`.
- **Notation facts:** staff positions are correct. Bass C3 is on space 2, D3 line 3, E3 space 3, F3 line 4, G3 space 4, A3 line 5, B3 the space above and C4 the ledger above. Treble C4 is the ledger below, D4 the space below, E4 line 1, F4 space 1 and G4 line 2. LH C-position and Middle-C-position finger maps are correct. Anchored black-key finger examples are correct.
- **Sensing claims:** the curriculum consistently refuses to infer finger, hand or posture from pitch, and keeps `mfPlayScoring=false`. That is the right technical posture.

### 1.2 The central technical fact

**The pinned engine implements none of the assessment machinery the curriculum relies on.** At `0f48b2b` the game runs curriculum 3.2, with an 18-skill, 6-stop Harbor whose IDs partly mean different things (F-01). There are no tiers, no Day 1/3/6 mastery, no cool-down, no `minPerSkill`, no category balancing, no `maxResponseMs`, no `staffLine`, no `spotChoice`, no `twoHandTrack`, no `mfPlayScoring`, no dynamics judge, no recital adapter and no `hcb-black`.

What does exist:
- a 10-item check that passes at **8/10** (`index.html:1484`);
- a retry of the same item, not "+5 unscored extras";
- `secure` after **any two passing days** (`:1489`);
- placement that writes `secure` (`:1505`);
- a Harbor UI with no real-piano answer path at all (`nq-activity.js:4`).

v0.3 R20 and the banks repeatedly say that "existing tier/stop access and cooldown stay authoritative". In the pinned code those rules are **design documents and unmerged drafts, not existing behaviour**. Every "existing engine" claim in the packet needs re-reading in that light.

### 1.3 Most consequential problems

1. **False-mastery risk at migration (P0).** V34 converts v3.2 `secure` into Tier-3 mastery. Eight live v3.2 Harbor IDs mean different skills from the canonical spec, and v3.2 `secure` can come from self-report taps or placement. Executed probe: two "I tried this" taps on two days make `NQ-00-U06-S01` `secure`. The canonical meaning of that ID is "Name C, D and E" (F-01, F-02).
2. **Formal assessment contracts are arithmetically unsatisfiable for at least 9 skills (P1):**
   - U03-S01, U05-S01, U06-S03, U07-S04, U10-S02, U11-S02, U12-S02, U05-S04, U12-S04;
   - three more skills (U08-S01, U09-S03, U02) have no defined categories;
   - the recital E1 semantics are undefined (F-05, F-06, F-07).
3. **Integrated lessons and stop gating are incompatible (P1).** The pinned engine unlocks a stop only when the previous stop is fully `secure`. Probe: U05 is locked at start, so lesson 2 cannot assess U05-S01. The same rule makes posture (U02) gate U03, which contradicts "never gates" (F-04).
4. **Sensing gaps (P1).**
   - Timing: no latency compensation on mic onsets; rhythm windows are ±300/±250 ms, not ±110 ms.
   - Register: exact octave is off by default; register-scored items are unverifiable.
   - Duration and loudness: no sustain or dynamics measurement.
   - Hands-in-lap: echo cancellation is disabled and demo audio is blanket-muted, the opposite of the canonical design, and an architectural conflict remains (F-08 to F-12).

### 1.4 Verdict rationale

The curriculum packet is coherent at the level of coverage and music arithmetic, and it is admirably explicit about its own holds. It is **not** `REVIEW_BLOCKED`: all evidence was accessible. It is **not** `ACCEPTED_BOUNDED` either:

- the formal assessment rules it carries forward are contradictory as written (F-05 to F-07);
- its premise that tier, stop, cool-down and placement behaviour "already exist" is false at the pin (F-03);
- the engine authority it defers to contains a P0 migration flaw (F-01, F-02);
- several bank items are defective (F-21, F-22).

**`RETURN_FOR_CORRECTION`**, with bounded acceptance of: ID coverage, the 148/592 counts, measure arithmetic, staff and finger maps, and the sensing-honesty principles.

---

## 2. 47-competency feasibility matrix

**Classes:**
- **E** = exists in the pinned engine and Harbor UI;
- **X** = needs an engine or UI extension;
- **C** = unresolved contract or architecture conflict;
- **D** = needs real-device validation;
- **U** = unavailable or not honestly measurable, so it must stay non-scored or screen-only.

**Interaction codes:** I01–I20, defined in §3.1. "Pinned" means what `0f48b2b` actually does.

**Sensing rules that apply to every row:**
- Pitch never proves finger, hand or posture.
- "Exact" means exact-MIDI octave validation (WP-0.10 Stage 2), which is not available today: `exactOctave:false` by default (`index.html:751`), and `micMatch` and the follower compare pitch class only (`:865`, `:1724`).

| ID (lesson) | Interactions | Expected-answer predicate | Tier-specific requirements | Pinned support | Missing | Assets | Sensors | Verification | Class |
|---|---|---|---|---|---|---|---|---|---|
| U01-S01 (L1) | I01, I05, I06 | key ∈ requested complete group (pitch class {1,3} or {6,8,10}); exact member set; position index; ordered positions for echo | T1 shown ≥2 oct; T2 find+play ≥2 oct; T3 full span, 2500 ms; `place` stays screen until Stage 2 | `keyGroup` generator (group of 2 only in data; pitch-class check); one-octave mini keyboard | full-span keyboard with complete-group marking; named-position and echo predicates; piano answer path; positional aria labels (F-14) | 88-key and cropped keyboard illustrations with declared absolute origin | mic pitch class is enough for group/position; exact octave for region/place | boundary groups never scored; target-size test (F-18) | X, D |
| U01-S02 (L1) | I03, I05, I01(band) | tile index; m > m_ref / m < m_ref; m ∈ register band | gapByTier T1 12→7, T2 7→4, T3 4→2; register name T2+ | `highLow` asks "higher" only, minGap 6 | "lower"; play/relative-play; register bands **undefined (G5 vs G4 open)** | piano-timbre tones (pinned uses an oscillator) | exact octave for band/relative judgements | gap instantiation per tier; band decision | C, X, D |
| U01-S03 (L1) | I01, I04, I06, I05 | m < split / m > split (split C4 excluded); order L,R; side AND band | T1 split at C4; T2 ordered play; T3 side+register | `keyboardSide` (text left/right buttons) | ordered-play judge; register band (same open threshold) | keyboard with centre marker | exact octave for side+register | C4 neither-side rule tested | X, C, D |
| U02-S01 (L1) | I14 | index of healthy picture | T1 2 pictures, T2 3, T3 3–4 subtle; screen at all tiers; never gates | `self` self-report checklist | `spotChoice`; **non-gating not enforced** (F-04) | posture picture sets (≥4 prompts per category per tier) | none; no posture inference | art accuracy by a teacher; accessible descriptions that don't reveal the answer | X |
| U02-S02 (L2) | I14 | as above | as above | `caregiver` 3-second hold | as above | arm/wrist sets | none | as above | X |
| U02-S03 (L2) | I14 | as above, including "stop and tell an adult" scenario | as above | `self` | as above | finger-curve and pain-stop sets | none | safety wording reviewed | X |
| U03-S01 (L3) | I03/I04, I05, I06 | dir ∈ {up,down,same}; sign(m2−m1); exact two-note sequence | gap T1 ≥4 → T3 1–2 semitones; T3 ≥5 piano | `contour` generator + arrow buttons (gap 2–6) | play-contour and echo judges; **quota conflict: max 4 piano** (F-05) | contour pictures | pitch class enough for adjacent semitones inside one octave | quota decision | C, X, D |
| U03-S02 (L2) | I10, I07, I20 | onsets within ±110 ms of tᵢ = t₀ + i·60/BPM after latency compensation; dropout beats continue | BPM T1 60–72, T2 72–84, T3 84–100; dropout 2→4 beats; tolerance ±160/±130/±110 | `rhythmTap` pad: ±300 ms matching, pass with ≤1 "close" (≤250 ms); visible countdown | audible click and visual beat with separate switches; dropout; piano-key onsets ("rhythm stays tapped" decision); latency loopback | click sound, beat visual | mic onsets with latency calibration | §8 T-LAT, T-ONSET | X, D |
| U03-S03 (L6) | I06 | exact ordered MIDI sequence; first wrong note = miss; a repeated note needs 2 onsets | categories echo2/echo3/repeat | `echo` type is "coming soon" (`:1165`) | echo generator and judge | model audio (piano timbre) | Listener onsets (spectral flux) + pitch; exact octave not needed if the C4–E4 anchor is declared | repeated-note test T-ECHO | X, D |
| U03-S04 (L3) | I06, I11 (dot picture) | ordered group positions | 3–5 notes in one group | none | echo judge; dot-picture renderer | dot pictures | pitch class enough | as above | X, D |
| U03-S05 (L4) | I16, I06 | all events in pitch order; onsets ±110 ms at T3 | T1 phrases, T2 whole at gentle tempo, T3 performance tempo, no hints | **`hcb-black` absent**; Song Station follower does not count skips as mistakes (`:1742`) | song data; recital adapter; **E1 unit undefined** (F-07); tempo binding | arrangement, count-in, recital stage art | onsets + pitch | T-ECHO, T-ONSET on the bound song | C, X, D |
| U04-S01 (L5) | I03, I11, I09 | paired-tile choice; symbol id; dB(f) − dB(p) ≥ minContrastDb after per-session calibration | T3 play f then p; never absolute dB; coaching never scored | live skill is `self`; `loudSoft` plays an oscillator at absolute gain .42 vs .07 (`:1202`) | dynamics judge and calibration; reference-paired ear items (F-11) | recorded piano p/f samples; f/p glyph tiles | RMS energy, AGC off (it is off) | T-DYN | X, D |
| U04-S02 (L4) | I03, I08 | tile; sounding ≥ N·spb − ε and no re-attack; "longer than model" | durations 1/2/4; T3 mic `holdBeats`/`sustainMs` | `durationCompare` (screen) | sustain/release judge (none exists) | metronome pulse visual | energy envelope plus damper-drop; **pedal and soft bass notes undermine release detection** | T-SUST | X, D (part U) |
| U04-S03 (L7) | I15 (I06 capture) | 3 notes ∈ taught set; differs from the question, or ends on C4; timing ignored | 2 categories | `self` | creative-answer generator and validator | — | pitch class enough within C–E | rule tests including the trivial answer (same note three times) | X |
| U05-S01 (L2) | I02, I11, I05 | finger id; number 1–5; {LHn, RHn} in either order, first wrong tap = miss; pitch = anchor mapping (**not finger evidence**) | T3 2500 ms; ≥5 piano | `finger` generator (number buttons) | hand-map targets; **quota infeasible: 6 screen + ≥5 piano = 11** (F-05) | dorsal two-hand illustration with 10 hit regions | pitch class for anchored play | T-TOUCH | C, X, D |
| U05-S02 (L6) | I01, I05, I06 (sweep) | m = 60; pc = 0; named Cn exact; ordered set of every C in instrument range | T1 C4 only; T2 low/middle/high; T3 all, 2500 ms per note | `noteFind`/`notePlay` exist but not in the Harbor UI | instrument range and anchor setup (draft #186); exact octave | full keyboard | **exact octave required** | T-PITCH octave | X, D |
| U05-S03 (L5) | I10, I07, I08 | onsets ±110 ms, durations; no visible pattern for echo | T1 tap → T3 piano key; whole note at T3 | pad shows per-note "1 beat / 2 beats" labels (an answer cue), visible countdown (F-15) | echo-by-ear presentation; piano onsets | click | mic onsets | T-ONSET | X, D |
| U05-S04 (L7) | I17 | per-source predicates; 9/10; credit only for sources with ≥2 items all first-try correct and due that day | `minPerSkill:2` across U01–U04 | none | assembler; **2 × 14 sources = 28 > 10** (F-06) | — | per source | ledger tests | C |
| U06-S01 (L6) | I05, I01, I11, I06 | exact D4/E4 near C4; letter; pc anywhere; complete pc set | T3 full span, 2500 ms | `letterFind`/`noteName` exist (not in the Harbor UI) | full keyboard; letter tiles | letter tiles | exact octave for "near Middle C" | T-PITCH | X, D |
| U06-S02 (L6) | I11 (display), I06, I18 | exact sequence | length 3→4→5; T3 no highlight | none | echo/read judge; spoken-letter prompt | narrated letters | pitch class (C4–E4 anchor) | T-ECHO | X, D |
| U06-S03 (L8) | I12, I11, I13, I07/I10 | beats; symbol; fill exact 3 or 4; bar-line position; double bar; timed line ±110 ms | T3 adds tap/play line | `beats` generator (number buttons) | construction UI; bar-line placement; **6–7 categories × 2 > 10; piano quota impossible** (F-05) | duration tiles, beat grid, glyphs | onsets for the T3 line | quota decision | C, X |
| U06-S04 (L8) | I16 | as U03-S05 | as recital | `hcb` exists (`:515`) | adapter; E1 unit; tempo | — | onsets + pitch | as U03-S05 | C, X, D |
| U06-S05 (L7) | I01/I11, I06, I05, I04 | next/previous letter with G→A wrap; sequences; step/skip/repeat | T3 2500 ms, no letter strip | `contourRead` (up/down/same only; no `stepSkip`, P5) | P5; wrap logic | letter tiles | pitch class (or exact if register-bound) | — | X, D |
| U07-S01 (L9) | I05, I02, I11, I06 | exact B3/A3/C4; LH finger id; letter; all-A/B set | T3 2500 ms, full span | partial (`letterFind`, `noteName`) | hand map; exact octave; anchored play ≠ finger | hand map | **exact octave** (B3 vs B4) | T-PITCH | X, D |
| U07-S02 (L9) | I06 | exact sequence in C4–A3 | 3–5 notes | none | echo/read judge | — | **exact octave** | T-ECHO | X, D |
| U07-S03 (L9) | I06 | pitch order + register (RH ≥ C4, LH ≤ C4; C4 either hand), never physical hand | categories RH→LH, LH→RH | none (`twoHandTrack` P4 absent) | P4 judge; clear LH/RH cues | LH/RH cue icons | **exact octave** | hand never claimed | X, D |
| U07-S04 (L9) | I03, I11, I09 (f/p only) | mf tile among calibrated p/mf/f; symbol; f/p contrast | scored: mf ear + mf symbol + **one** f/p play item at T3; mf play unscored | none | **quota/category conflict** (one item vs ≥2 per category and ≥5 piano) (F-05) | recorded p/mf/f piano samples | RMS for f/p only | T-DYN | C, D |
| U08-S01 (L10) | I05, I01, I06 | exact F4/G4; nearby octaves; complete sets | T1 nearest C4, T2 nearby, T3 all, 2500 ms | partial | **canonical categories undefined** (F-26) | keyboard | exact octave | — | C, X, D |
| U08-S02 (L10) | I06 | exact sequence C4–G4 | finger-number / letter / echo categories | none | judge | — | pitch class adequate in C4–G4 with declared anchor | T-ECHO | X, D |
| U08-S03 (L10) | I07, I20 | pitch sequence + onsets ±110 ms | 4–8 attacks, count-in | `judgeOnsets` (perfect 120 ms, close 250 ms) | latency compensation; timed sequence judge | click | onsets | T-ONSET | X, D |
| U08-S04 (L11) | I13/I11, I07, I12 | bar count; 3/4 line; repeat expanded (sequence × 2); meter fill + play | T3 ±110 ms | `staffSVG` draws bar lines and double bar; no `repeat-end` | repeat glyph and expansion; construction UI | repeat glyph | onsets | — | X, D |
| U08-S05 (L11) | I16 | as recital; f/p only where configured | — | `mary` exists | adapter; E1; tempo; dyn fields | — | onsets (+RMS if f/p) | — | C, X, D |
| U09-S01 (L12) | I02, I05, I11, I05/I06 | LH finger id (C position); exact key; letter; exact C3 vs C4 | T3 2500 ms | partial | exact octave; hand map | hand map | **exact octave essential** | T-PITCH | X, D |
| U09-S02 (L12) | I06 | exact C3–G3 sequence | 3–5 notes | none | judge | — | **exact octave** | T-ECHO | X, D |
| U09-S03 (L12) | I07 | pitch order + register + onsets ±110 ms | T3 in time; **no categories defined** | none | P4; timing; categories (F-26) | — | exact octave + onsets | — | C, X, D |
| U10-S01 (L13) | I13 | glyph or region id; line n / space n | screen at all tiers; T3 3000 ms | `staffSVG` is draw-only | staff hit-testing (F-18) | clef glyphs; staff | none | T-TOUCH (staff) | X, D (tablet) |
| U10-S02 (L13) | I11, I13, I04 | letter; placed position; direction; step/skip/repeat (P5); landmark | T3 3000 ms, plain staff; "piano at T3 via U10-S03 mix" | none | notehead placement; P5; **piano quota conflict** (F-05) | — | — | — | C, X |
| U10-S03 (L13) | I05, I06 (+I07 when metered) | exact key; 2–4-note sequence | **3000 ms per note (spec) vs first note (V34 P6)** (F-13) | none (`staffLine` P6 absent) | P6 | engraved lines | **exact octave** (C3 vs C4) | — | C, X, D |
| U11-S01 (L14) | I13 | as U10-S01 (treble; G line) | screen | draw-only | as U10-S01 | — | none | T-TOUCH | X, D |
| U11-S02 (L14) | I11, I13, I04 | as U10-S02 including ledger C4 | as U10-S02 | none | as U10-S02 | — | — | — | C, X |
| U11-S03 (L14) | I05, I06 | as U10-S03 | as U10-S03 | none | P6 | — | pitch class adequate in C4–G4 if anchored; exact octave preferred | — | C, X, D |
| U12-S01 (L15) | I13, I11, I01 | part id; staff/hand icon; C4 on either staff; one key for two spellings | screen; 3000 ms | brace and grand staff drawn; **bass-staff C4 not supported** (`noteItems` puts ≥ C4 on treble, `:1193`) | P2; hit-testing | — | none | — | X |
| U12-S02 (L15) | I11, I13, I04 | letter; hand icon; cross-staff direction and step/skip | T3 3000 ms, mixed staves | none | P2; cross-staff `stepSkip`; **piano quota conflict** | — | — | — | C, X |
| U12-S03 (L15) | I07, I09 (f/p) | pitch order + register + onsets ±110 ms; f/p contrast where bound | 2–4 bars, 4/4 or 3/4, `:||`; mf unscored | none | **inactive-staff notation contract** (F-17); P4; P6 | engraved alternating lines | exact octave + onsets + RMS | — | C, X, D |
| U12-S04 (L16) | I17 | as U05-S04 | `minPerSkill:2` across every family; next-world gate tier ≥1 | none | **infeasible as written** (F-06) | — | per source | — | C |
| U12-S05 (L16) | I07, I09, I13 (display) | pitch + rhythm ±110 ms; f/p followed; repeat expanded | 6–8 attacks with whole/dotted half; 3/4; `:||`; f/p; grand staff at T3 | none | P6/P8 notation; f/p judge | engraved melodies | exact octave + onsets + RMS | — | C, X, D |
| U12-S06 (L16) | I16, I09 | all events; onsets ±110 ms; f/p contrast | T3 notation only; gate tier ≥1 | `ode` exists, **no `dyn` fields** | adapter; E1; P8 dyn/repeat | marked score | onsets + RMS | — | C, X, D |

**Tallies (independently derived):**
- **E (exists as specified):** 0 of 47. Even the closest matches, U03-S02, U04-S02 compare and U01-S01 group-find, miss canonical tier, timing or presentation rules.
- **X:** 44 of 47 need engine or UI extensions. The other three (U05-S04, U07-S04, U12-S04) are blocked first by their contracts (C).
- **C:** 21 of 47 carry at least one unresolved conflict (quota, contract, notation, band threshold, E1 unit or undefined categories).
- **D:** 36 of 47 need real-device validation before any piano-scored T3 evidence can be trusted.
- **U (not honestly measurable):** exact key-release timing on an acoustic piano with pedal or in soft bass (U04-S02 part), actual fingering, actual hand and actual posture. These must never be claimed as evidence.

---

## 3. Exercise and interaction capability crosswalk

### 3.1 Interaction primitives

| Code | Primitive | Pinned status |
|---|---|---|
| I01 | Keyboard touch: full or cropped span with declared absolute origin; single key, set, ordered sweep, band | **Missing.** Only a one-octave, five-black-key mini keyboard (`nq-activity.js:150-165`). |
| I02 | Two-hand dorsal map: 10 non-overlapping finger targets; sequential multi-target "mirror"; first wrong = miss | **Missing** |
| I03 | Sound tiles: 2–3 playback tiles that reveal nothing | **Partial.** "First/Second sound" listen pattern exists; oscillator timbre. |
| I04 | Direction response (arrow tiles or trace) | **Partial.** Arrow choice buttons for `contour`. |
| I05 | Piano single note (mic): pitch class or exact | **Engine only** (`notePlay`); **no Harbor UI path**; exact octave off |
| I06 | Piano ordered sequence (echo/read; repeats; first wrong = miss) | **Missing.** `echo` "coming soon"; the Listener can supply events. |
| I07 | Piano timed sequence (onsets vs metronome grid, latency-compensated, ±110/130/160 ms) | **Partial.** `judgeOnsets` exists at 120/250 ms with no latency compensation. |
| I08 | Piano sustain or hold N beats | **Missing** |
| I09 | Piano dynamics contrast (per-session calibrated) | **Missing** |
| I10 | Screen tap rhythm | **Exists**, with defects F-08 and F-15 |
| I11 | Symbol, letter or number tiles (select or place) | **Partial.** Text multiple choice exists; placement does not. |
| I12 | Rhythm construction (beat grid, duration tiles, bar lines, meter) | **Missing** |
| I13 | Staff touch/place (line/space, notehead incl. ledgers, clef/brace/bar/double-bar/repeat parts) | **Missing.** `staffSVG` is draw-only. |
| I14 | Picture comparison (`spotChoice`) | **Missing.** Self/caregiver checklist instead. |
| I15 | Creative response with rule validation | **Missing** |
| I16 | Recital performance through a learn adapter | **Missing.** Song Station follower exists outside `learn`. |
| I17 | Mixed-review assembly and evidence ledger | **Missing** |
| I18 | Spoken or narrated prompt (letters, instructions; explorer non-readers) | **Missing.** No TTS or recorded narration in the app. |
| I19 | Hands-in-lap monitor (unscored) | **Missing.** Demo playback blanket-mutes detection (`Mic.muteUntil`, Listener `muteUntil`). |
| I20 | Count-in and beat aids (audible and visual, separately switchable, no countdown) | **Partial.** Harbor pad has a visual text countdown and no click. |

### 3.2 All 148 groups mapped to primitives

Group names are as written in the banks; L3–L16 groups are `gNN`.

**Lessons 1–2**
- **U01-S01:** find-two I01/I05 · find-three I01/I05 · place I01 (screen until Stage 2) · named-position I01/I05 · echo-in-group I06
- **U01-S02:** higher I03/I05 · lower I03/I05 · register-play I05 · relative-play I05 · register-name I03→I01 band
- **U01-S03:** tap-side I01 · which-side I04 · ordered-play I06 · side-plus-register I05
- **U02-S01, U02-S02, U02-S03:** one picture group each, I14
- **U05-S01:** number-to-finger I02 · finger-to-number I02+I11 · mirror I02 · anchored-play I05
- **U03-S02:** with-click I10/I07+I20 · dropout I10/I07+I20 · on-a-key I07+I20

**Lessons 3–8**
- **U03-S01:** g01–g03 I03+I04 · g04 I05 · g05 I06
- **U03-S04:** g01–g02 I06 · g03 dot picture + I06
- **U04-S02:** g01 I03 · g02–g03 I08
- **U03-S05:** g01 I06 (phrase) · g02 I16
- **U04-S01:** g01 I03/I11 · g02 I03+I11 · g03 I09
- **U05-S03:** g01 I10 · g02–g03 I07+I08
- **U05-S02:** g01–g03 I01/I05 (exact) · g04 I01/I06 sweep
- **U06-S01:** g01 I05/I01 · g02 I11 · g03 I05 · g04 I01/I06
- **U03-S03:** g01–g03 I06
- **U06-S02:** g01 I11 display + I06 · g02 I06 · g03 I18+I06
- **U06-S05:** g01–g02 I01/I11 · g03–g04 I06 · g05 I05/I01
- **U04-S03:** g01–g02 I15
- **U05-S04:** g01 I17
- **U06-S03:** g01–g02 I12 · g03 I11 · g04–g05 I12 · g06 I13 · g07 I07/I10
- **U06-S04:** g01 I06 · g02 I16

**Lessons 9–12**
- **U07-S01:** g01 I05 · g02 I02 · g03 I11 · g04 I06 sweep
- **U07-S02:** g01–g02 I06
- **U07-S03:** g01–g02 I06 (register)
- **U07-S04:** g01 I03 · g02 I11 · g03 I09 · g04 I09 unscored
- **U08-S01:** g01–g02 I05/I01 · g03 I06 sweep
- **U08-S02:** g01–g03 I06
- **U08-S03:** g01–g02 I07+I20
- **U08-S04:** g01 I13/I11 · g02–g03 I07 · g04 I12+I07
- **U08-S05:** g01 I06 · g02 I16
- **U09-S01:** g01 I02 · g02 I05 · g03 I11 · g04 I05/I06 exact
- **U09-S02:** g01–g03 I06
- **U09-S03:** g01 I07

**Lessons 13–16**
- **U10-S01:** g01–g04 I13
- **U10-S02:** g01 I11 · g02 I13 · g03 I04 · g04 I11 · g05 I13
- **U10-S03:** g01 I05 · g02 I06
- **U11-S01:** g01–g03 I13
- **U11-S02:** as U10-S02
- **U11-S03:** as U10-S03
- **U12-S01:** g01 I13 · g02 I11 (hand icon) · g03 I13 · g04 I01
- **U12-S02:** g01–g02 I11 · g03 I04 · g04 I11 · g05 I13/I05
- **U12-S03:** g01 I07+I09 · g02 I07+I09 unscored
- **U12-S04:** g01 I17
- **U12-S05:** g01–g03 I07 · g04 I07+I09 · g05 unscored
- **U12-S06:** g01 I06 · g02 I16+I09

**Primitive demand.** Of 148 groups, about 62 need a piano primitive (I05–I09, I16) and about 70 need new screen primitives (I01, I02, I12, I13, I14). Only I03, I04, I10 and text-choice I11 exist in any form.

---

## 4. Confirmed defects and contradictions

**Severity:** P0 = false mastery, data integrity or child safety; P1 = blocks or mis-scores a required formal assessment; P2 = significant feasibility or quality problem; P3 = minor.
**Status:** "Verified" = shown in source or by an executed probe. "Reasoned" = derived from the documents. "Device" = needs hardware to confirm.

### F-01 · P0 · Verified (probe) · Skill-ID meaning collision makes migration fabricate mastery

**Evidence.** Live v3.2 (`index.html:1151`) Harbor IDs compared with the canonical meanings (SPEC §4):

| ID | Live v3.2 meaning | Canonical meaning |
|---|---|---|
| U03-S01 | "Tell high sounds from low sounds" | Up, down or same |
| U05-S01 | "Find matching black-key groups" | Finger numbers |
| U05-S02 | "Echo a rhythm" | Middle C and every C |
| U05-S03 | "Attempt a note-name or staff sample" | Rhythm echo |
| U06-S01 | "Choose one short task" (`self`) | Name C, D and E |
| U06-S02 | "Use a hint…" (`self`) | C–D–E patterns |
| U06-S03 | "Finish a brief exploration and reflect" (`self`) | Note values |
| U03-S03 | echo (coming soon) | echo (equivalent) |

V34 §1 (line 34) says "v3.3 U01–U06 S01–S03 IDs and meanings match the spec… needs no save migration beyond §6". V34 §6 (line 119) says "`secure` gives `tier 3` and a complete `mastery`".

**Probe.** `learn.start('NQ-00-U06-S01','check')` followed by a single `answer(true)` on each of two days gives state `secure`.

- **Expected:** a skill's mastery transfers only when the old and new skills are semantically equivalent and the old evidence type qualifies.
- **Actual:** the ID-keyed migration carries `secure` across changed meanings.
- **Consequence:** a child who tapped "I tried this" twice would be recorded as Tier-3-mastered on "Name C, D and E" and "Note values", which skips instruction and the World-2 readiness inputs.
- **Correction (smallest):** add a versioned migration table keyed by `(fromCurriculum, skillId)` with `equivalent | strengthened | changed-meaning`.
  - `changed-meaning`: the new skill starts at tier 0, and the old record moves to `p.legacy` (as v3.2 S-3 did).
  - `strengthened`: tier 1 plus an R6 recheck.
  - `equivalent` with engine evidence: the existing mapping.
- **Verification:** fixture saves from v3.2 with every Harbor skill `secure` load into 3.4/3.5, and the test asserts the expected tier and mastery per ID. Also assert that no skill whose `secure` came from `self`/`caregiver` evidence receives `mastery`.

### F-02 · P0 · Verified · Placement and self-report evidence reach Tier-3 mastery

**Evidence.**
- `placeStops` writes `state='secure'` (`index.html:1505`). Probe: after `place('NQ-00-U06')`, U05-S01/S02/S03 are `secure`.
- `self`/`caregiver` checks pass with one tap (`:1484`, `human ? rate>=1`).
- The canonical spec says placement credits Tier 1 only (SPEC §2; V34 §5), and the integrated v0.2 says "do not treat self-report or silent screen interaction as real-instrument evidence".

**Expected:** placed means tier ≥ 1 and `credited:true`, never `mastery`. **Actual:** `secure`, which V34 §6 would turn into a complete `mastery`.

**Consequence:** unearned spaced-mastery records, and a false next-world gate input.

**Correction:** the migration uses `placed` and the evidence type. `placed` → tier 1 `credited`. Human-only evidence → tier ≤ 1 with recheck. Never `mastery`.

**Verification:** fixture tests as in F-01, plus a test that only engine-checked T3 passes write `mastery`.

### F-03 · P1 · Verified · The packet's premise "existing tier/stop/cool-down/placement rules" is false at the pin

**Evidence.**
- grep at the pin finds zero occurrences of `harborTierRules`, `mfPlayScoring`, `staffLine`, `minPerSkill`, `spotChoice`, `twoHandTrack`, `maxResponseMs`, `cooldown`, `minContrastDb` and `holdBeats` in `index.html`, `nq-harbor.js` or `nq-worlds-data`.
- Pass rule is `rate>=.8` (`:1484`); probe: 8/10 passes. Mastery is `passDays.length>=2` (`:1489`). A miss retries the same item, with reveal after 2 tries (`:1479-1481`).
- Drafts #152, #195 and #197 are unmerged; #195 and #197 are `dirty`.

**Expected:** curriculum holds should name the actual baseline. **Actual:** v0.3 R20 and every bank defer to "existing… stay authoritative".

**Consequence:** reviewers may believe protections exist that do not. Nothing in the packet is currently enforceable.

**Correction:** add a baseline statement ("pinned engine 1.10.1 / curriculum 3.2 implements none of Phase C/D; V34 is design authority only") and gate any content release on the Phase C/D engine milestones in §10.

**Verification:** a capability manifest test that fails if 3.4 content is loaded into an engine without the required primitives (extend the existing `comingSoon` pattern so it fails closed).

### F-04 · P1 · Verified (probe) · Stop gating contradicts the integrated lesson order and makes posture gate

**Evidence.**
- `stopUnlocked` (`:1175-1179`) needs the previous stop `stopComplete`, meaning every playable skill `secure`, or the stop already started.
- Probe: `stopStatus('NQ-00-U05').unlocked === false`, and `learn.start('NQ-00-U05-S01','check')` returns `locked`.
- Integrated L2 teaches U05-S01 and U03-S02; L4 runs the U03-S05 recital; L5 teaches U04-S01.
- U02 (posture) skills are playable `self`/`caregiver`, so U03 cannot open until U02 is `secure`. That contradicts SPEC "U02… never gates U03".

**Expected:** teaching exposure is separate from assessment eligibility, and `pace:false` is enforced.

**Actual:** strict stop order. Posture gates. In V34 §4 (draft #197), the "≥4 skills started this session with none reaching Tier 1" pileup signal would fire in L6, which introduces 4 new skills while v0.2 says "no forced 10-item test for every skill in one sitting".

**Correction (smallest):**
- add skill-level `assessAfter` prerequisites derived from the integrated lesson order;
- keep stops as the presentation and map unit;
- exclude `pace:false` skills from `stopComplete`;
- count a skill as "started" for pileup only when a scored check begins, not on lesson exposure.

**Verification:** route test across all 16 lessons. Every primary skill must be assessable after its lesson and before the next lesson that depends on it. Posture must never block. A fast, accurate learner must see no cool-down across L1–L6 (V34 §7 already requires this).

### F-05 · P1 · Reasoned (arithmetic) · Category minimums and the ≥5 real-piano quota are unsatisfiable for several skills

**Rules applied:** a T3 round has 10 scored items (E1); each category ≥ 2 (E3/R4); ≥ 5 play/echo items "where an honest play form exists"; up to 2 related-skill items (optional).

| Skill | Categories (SPEC §4) | Screen-only categories | Minimum required | Result |
|---|---|---|---|---|
| U05-S01 | 4 | 3 (n→f, f→n, mirror) | 6 + 5 piano = **11** | infeasible |
| U06-S03 | 6, plus the T3 timed line | ≥5 | **12–14** | infeasible |
| U03-S01 | 5 (up, down, same, play, echo) | 3 if up/down/same are identify items | 10, with **4 piano max** | piano quota fails |
| U07-S04 | mf ear, mf symbol, **one** f/p play | 2 | f/p category has 1 item (<2), piano 1 (<5) | spec-specific rule contradicts both general rules |
| U10-S02, U11-S02, U12-S02 | 5 reading categories | all 5 ("screen T1–T2 → piano at T3 via U10-S03 mix") | 10 screen; piano 0, or 2 with related items | piano quota fails, or T3 duplicates S03 |
| U08-S01, U09-S03, U02-S01–03 | none listed (tiers only) | — | — | ≥2/category and ≥4 prompts/category are unenforceable (F-26) |

**Expected:** every T3 contract is satisfiable as written, or carries an explicit owner-approved exception.

**Actual:** contradictory. The banks and v0.3 R19 note U05-S01 and U07-S04 only.

**Consequence:** a compiler must either fail or silently relax a rule.

**Correction:** choosing among these is the owner's decision (§12, D2), offered without silent relaxation:
- (a) tier-specific mandatory categories, with screen-only categories required at T1/T2 and in Day 3/6 reviews;
- (b) a declared per-skill piano quota = min(5, 10 − 2 × screen-only categories), with the reduction stated explicitly as an approved exception;
- (c) honest multi-tag items, counted only where both claims are separately observable. Example: U03-S01 "hear two notes, then play a note in the same direction from the anchor" is both a direction answer and a piano item.

**Verification:** a static feasibility lint. For each skill and tier, an integer check that a 10-item multiset satisfies every constraint. **Release fails closed** if any skill is infeasible.

### F-06 · P1 · Reasoned · Mixed-review contracts are infeasible and contradict "posture never gates"

**Evidence.**
- U05-S04 covers U01–U04: 3 + 3 + 5 + 3 = 14 skills, × `minPerSkill:2` = 28 > 10. Without posture it is 22, and without the recital too, 20.
- U12-S04 "across every family" covers about 44 or more skills.
- V34 §3 credits sources with ≥2 items, all first-try correct, only when due.
- The bank's U05-S04 windows include U02 posture sources. A posture miss can fail U05-S04, and U05-S04 sits in the U05 stop.
- Related-skill items (T3 "up to 2 of 10") have no attribution rule.

**Correction:**
- coverage windows of ≤5 sources per 10-item round, plus a versioned coverage ledger. This is v0.3 proposal 2, endorsed with these specifics;
- `pace:false` sources included for practice but **excluded from pass/fail**: their items are unscored, or scored only for their own skill;
- recital sources represented by a phrase item, not a full performance;
- related-skill items credit nothing;
- the U12-S04 "Tier ≥1" gate means "every window of the current coverage plan passed at least once".

**Verification:** ledger tests showing that credit never fills `d1`, only due skills are credited, and posture never changes the pass outcome.

### F-07 · P1 · Verified (source) · Recital assessment unit, judge and catalog are not defined

**Evidence.**
- E1 says "9 of first 10… including recitals", but a recital is one performance. The `song` generator is `single` with round size 1 (`:1156`, `:1212`).
- The follower allows a skipped step without a mistake (`:1742`, `st.skipped++`).
- Its timing "ok" window is 0.35 × beat (350 ms at 60 BPM, `:1732`).
- Matching is octave-free by default (`:1724`).
- `hcb-black` is absent from `SONGS`; `ode` has no `dyn` fields; there are no tempo fields.

**Correction (proposal for the owner):** the scored unit is the note event. A T3 recital passes when every event is in pitch order (a skip or wrong note is a miss) and ≥ 90% of events are within ±110 ms after latency compensation. That is the natural event-level reading of 9/10. U12-S06 additionally needs the calibrated f/p contrast. Bind `hcb-black` as a positional arrangement with version, tempo and count-in.

**Verification:** synthetic event-stream fixtures (skip, wrong note, late onsets at 109/111 ms), then device T-ECHO and T-ONSET runs on each bound song.

### F-08 · P1 · Verified (source) and Device · Timing evidence cannot meet ±110 ms as built

**Evidence.**
- `judgeOnsets` uses perfect 120 ms and close 250 ms (`:1718`); `rhythmTap` passes with `miss===0 && close<=1` (`:1208`).
- The screen `rhythmJudge` match window is 300 ms (`:804`).
- The Listener's onset times come from the input clock with **no input or output latency compensation**. Only the legacy `VIEWS.tap` uses `outputLatency` (`:2650`).
- The Harbor pad uses `performance.now()` against a visual-only count-in (`nq-rhythm-v0.1.js:21-27`).

**Consequence:** Android round-trip latency (commonly tens to over 100 ms; Bluetooth 150–300 ms+) can exceed the whole ±110 ms window, so the result would be systematic false fails, or false passes if the window is widened.

**Correction:** add a latency loopback calibration per device, output route and piano. Refuse timed T3 on a Bluetooth output. Add tier tolerances 160/130/110 ms as named constants. Add an audible click with a scheduled audio-clock grid.

**Verification:** T-LAT and T-ONSET (§8).

### F-09 · P1 · Verified (source) and Device · Register- and octave-dependent items are unverifiable

**Evidence:** `exactOctave:false` by default (`:751`); `micMatch` compares pitch class (`:865`); the follower is octave-free (`:1724`); SPEC itself defers exact-MIDI to Stage 2.

**Affected items (scoring needs the exact octave):** U01-S02 bands/relative, U01-S03 side+register, U05-S02, U06-S01 near-C4, U07-S01/S02/S03, U08-S01, U09-S01/S02/S03, U10-S03, U12-S03/S05.

**Consequence:** with pitch class only, "C3 vs Middle C" and "LH ≤ C4" are meaningless, and those T3 rounds cannot honestly reach ≥5 piano items.

**Correction:** a Stage-2 per-piano range and octave sweep (draft #186) with a validated band (for example C3–C6) where exact octave is trusted. Outside the band, items stay screen-only. If the quota then cannot be met, T3 shows "Connect your piano" and never fails the child.

**Verification:** T-PITCH octave.

### F-10 · P1 · Verified (source) and Device · Hands-in-lap design conflicts with the capture configuration

**Evidence:**
- Both capture paths set `echoCancellation:false, noiseSuppression:false, autoGainControl:false` (`:831`, `:1757`).
- Demo playback blanket-mutes detection (`Mic.muteUntil`, Listener `muteUntil`), so a learner's notes during a demo are discarded by construction.
- SPEC lesson-flow step 3 requires browser echo cancellation, then pitch and time filtering.

**Architectural conflict:** turning on AEC/NS changes piano onsets, sustain and loudness, which are the measurements T3 depends on. Many Android stacks cannot run two capture tracks with different processing at once (device test needed).

**Correction:** keep one raw capture (AEC off). Replace blanket muting with **reference-aware suppression**: the app knows every demo note's pitch and audio-clock time, so it suppresses events within ±50 cents and [t + latency ± 80 ms] of a scheduled demo note. It flags any other confident onset, and handles the same-note case by energy jump as the SPEC specifies. Headphone and grown-up override as specified.

**Verification:** T-HIL (§8).

### F-11 · P1 · Verified (source) and Device · Dynamics are neither measured nor presented fairly

**Evidence:** there is no loudness judge; `loudSoft` plays one oscillator tone at gain .42 or .07 and asks "loud or soft?" (`:1202`, `nq-activity.js`). A single sample's absolute loudness depends on the tablet's volume. Bank items U04-S01/g01/3–4 and U07-S04/g01/4 ("hear a soft example; tap p") repeat this.

**Correction:** ear items always present a reference pair or triple (p/f or p/mf/f) from **recorded piano samples**. Play items use the per-session f/p calibration and `minContrastDb`. mf play stays unscored (SPEC).

**Verification:** T-DYN; a lint that rejects single-sample absolute dynamics items.

### F-12 · P1 · Device · Sustain and duration have no judge, and key release is not reliably observable

**Evidence:** no hold or release logic exists. SPEC U04-S02 T3 relies on `holdBeats`/`sustainMs`.

**Consequence:** the damper drop is detectable on many acoustic pianos, but soft or bass notes, the sustain pedal and room reverb blur it.

**Correction:** judge only "still sounding at N beats and no re-attack". Treat early-release detection as advisory unless T-SUST passes per piano. Fall back to screen hold-pad items at T1/T2.

**Verification:** T-SUST.

### F-13 · P2 · Verified (docs) · Staff fluency: "3,000 ms per note" (SPEC) vs "first note" (V34)

**Evidence:** SPEC line 246/257 (U10-S03, U11-S03) says "3,000 ms per note". V34 §2 (line 40) and P6 (line 171) say "applies to the first note". V34 says the spec wins on content.

**Correction:** the owner rules (metrics are content). Implement it as a named per-skill parameter.

**Verification:** fluency tests at 2999/3001 ms for the first and later notes.

### F-14 · P2 · Verified · Black keys are announced as sharps to screen readers (P9 presentation rule)

**Evidence:** `nq-activity.js:157-159` gives aria labels "Black key 1 from the left (C sharp)", and so on. V34 §9 says "No visible text or accessibility label names a black key as a sharp or flat".

**Correction:** positional labels only.

**Verification:** a DOM/aria crawl test that fails on `/sharp|flat|♯|♭|#/` in Harbor.

### F-15 · P2 · Verified · The rhythm pad reveals answers and shows a countdown

**Evidence:** `nq-rhythm-v0.1.js:11` prints each note's length ("1 beat", "2 beats") before an echo-by-ear item; `:23-27` shows "Count in: N beats remaining" and "Playing · k / total beats". SPEC: no countdown; T3 no visual hints.

**Correction:** visual beat pulse only, separately switchable from the audible click; no per-note lengths for echo items.

**Verification:** UI snapshot tests per tier.

### F-16 · P2 · Verified (source) · First-try integrity on abandon or reload is undefined

**Evidence:** rounds live only in memory (`ROUNDS`, `:1451`). `learnCancel` deletes a round with no record (`:1501`), and a reload loses it. A learner can abandon after early misses and start a fresh "first 10".

**Correction (owner decision):** persist an attempt record. A scored check abandoned after any first-try miss counts as "not passed" (no state change, no penalty to the child) and feeds the cool-down `failedChecks`. Resume returns a new seed.

**Verification:** reload and cancel tests.

### F-17 · P2 · Reasoned · The grand-staff "BLOCKER" has a rest-free option that v0.3 did not consider

**Evidence:** v0.2 L15/L16 and v0.3 R16 offer two choices: structural rests (an exception to the Prep A no-rest lint), or segmented phrase cards. In the renderer, `noteItems`/`songStaff` place every note ≥ C4 on the treble staff (`:810`, `:1193`), so bass-staff C4 (P2) is not possible yet.

**Option for the owner and an educator:** a single-voice cross-staff primer convention. The melody is one voice distributed across both staves. The union of the two staves fills each measure, the inactive staff is left blank, and no rests are drawn. I believe this convention is used in beginner method books, but I have **not** verified it against the Alfred Prep A pages, so an educator must confirm it.

**Lint for this option:** no simultaneous onsets; the union of each bar's durations equals the meter; each note's staff matches its hand position.

**Verification:** engraving review by a teacher; a renderer snapshot; the union-sum lint.

### F-18 · P2 · Reasoned and Device · Touch targets are too small for full-keyboard and staff tasks

**Evidence (typical 10-inch Android tablet, ~1280 dp landscape):**
- 52 white keys → ~24.6 dp each; black keys ~14 dp.
- Material's minimum target is 48 dp; WCAG 2.5.8 AA asks for 24 CSS px.
- Staff positions are half a line-space apart (about 6–12 px at typical sizes).

**Affected bank items:** U01-S01/place/1–2 ("full 88-key illustration"), U05-S02/g01/1, every I13 placement.

**Correction:**
- two-step keyboard targeting (pick a region, then the key, at ≥ 2 octaves visible);
- a staff at ≥ 40 px line spacing with drag, snap and confirm, plus a magnified preview;
- hand map with ≥ 48 dp finger regions;
- no multi-touch.

**Verification:** T-TOUCH (≥95% intended-target first touch for children 5–9 and adults).

### F-19 · P2 · Verified · No narration, synthetic demo timbre

**Evidence:** no `speechSynthesis` and no audio files. The `soundPlayer` and `holdNode` produce oscillator tones. The explorer profile ("spoken and short") and "Watch me" demonstrations have no voice or piano-sample assets. The new instructor-persona design (CT `main`, not frozen) could multiply narration by four.

**Correction:** a sampled piano set at three velocity layers; recorded narration shared across personas with persona-specific framing only; and a narration manifest generated per prompt.

**Verification:** an asset coverage lint (every prompt id has explorer/standard/direct audio).

### F-20 · P2 · Verified · Offline operation

**Evidence:** no service worker. Fonts load from Google (`:7-8`, with a fallback that degrades). Saves are localStorage, plus an optional `window.claude` cloud doc.

**Consequence:** a cold start offline fails. No-piano behaviour is otherwise correct by design.

**Correction:** service-worker precache of the app, audio and art; local fonts.

**Verification:** T-OFFLINE.

### F-21 · P2 · Verified · Bank content defects

1. U11-S02/g05/4 "Anchor G4; locate G4" is a trivial item (the anchor is the target).
2. U12-S05/g01/1 and g01/3 are musically identical (they differ only by the word "perform"). Nine measured melodies are reused across groups and skills (U12-S03 g01/g02 ↔ U12-S05 g02–g05, and others). The "4 distinct strings" check passes on wording, not musical content.
3. U04-S02/g03/4 contradicts itself ("model at a different tempo … same tempo").
4. U01-S03/tap-side/3 does not define the C4 split key (the engine counts C4 as neither side).
5. U05-S03 tap items (g01) claim "exact pitch/duration sequence" for unpitched taps.

**Correction:** fix the items; add a semantic-duplicate lint keyed on the musical content (meter plus token sequence) and on anchor ≠ target.

### F-22 · P2 · Verified · U05-S03 (lesson 5) uses notation before it is taught

**Evidence:** U05-S03 g01–g03 say "Show or model 4/4: …". Duration symbols and 4/4 are taught in L8 (v0.2 L4 states "No note-value symbols yet").

**Correction:** model-only (by ear) through L7; the "show" variant becomes eligible after L8.

### F-23 · P2 · Verified · Examples only instantiate T1 parameters for some skills

**Evidence:**
- U03-S02 examples are all 60–72 BPM with 2-beat dropout (T1); there are no T2/T3 (72–100 BPM, 4-beat) instances.
- U01-S02 gaps are 12/7/7/4/12/7/5/4 semitones; there are no T3 2–3-semitone instances.
- The banks call these "illustrative".

**Correction:** add at least one instance per tier per category before the feasibility claims.

### F-24 · P2 · Reasoned · Assessment volume vs the "2–4 weeks" target

**Arithmetic:** 44 non-posture skills × 5 ten-item rounds (T1, T2, T3 d1, d3, d6) = 2,200 first-try items, before extras (agrees with v0.3 R21). At about 10 s per item (prompt, model, response) that is about 6.1 hours. At 3.5 sessions a week of 15 minutes, with half the time spent on checks, that is about 14 weeks.

**Correction:** an owner decision on the target. Mixed-review credit and placement reduce the load; no threshold should change silently.

### F-25 · P2 · Verified (docs) · Placement past a world bypasses the U12-S04/S06 gate

**Evidence:** `placeAt` marks a passed world's journey as `placed` (`:1506-1509`). V34 §5 leaves "placement into a later world" for Kevin to confirm, while V34 §6 requires U12-S04/S06 tier ≥ 1 to open the next world.

**Correction:** an explicit owner decision, then a test.

### F-26 · P2 · Verified (docs) · Undefined categories

**Evidence:** U08-S01 and U09-S03 list tiers or metrics but no categories. U02-S01–03 have none. Lint §8 requires ≥4 prompts per category.

**Correction:** the curriculum owner defines categories. The bank's U08-S01 groups (near, nearby, full span) are tier bands, not categories.

### F-27 · P2 · Reasoned · Child privacy around always-on listening

**Evidence:** SPEC keeps the microphone on during instruction. Audio is processed in memory (the Listener ring buffer) and never stored (verified: no audio persistence or upload path; `fetch` is only used for the local avatar manifest). The cloud save writes the whole multi-learner state, including child names and history, to the adult's Claude-account document.

**Correction:**
- a visible mic-on indicator and a grown-up consent toggle (draft #172 design);
- no raw audio persisted;
- `ms`/dB kept only in grown-up reads (V34 P10);
- data-retention limits on `history`/`rt`;
- a per-learner delete.

**Verification:** T-PRIV.

### F-28 · P3 · Verified · Fluency timing must use onset time, not event arrival

**Evidence:** Listener pitch events arrive about 20 ms plus `pitchLen` (~170 ms) after the onset (`:1696`). The old `Mic` needs 3 × 60 ms stability ticks (`:850`).

**Correction:** measure `ms` from the end of the prompt to the onset time `ev.t`.

**Verification:** a synthetic test with a known onset.

### F-29 · P3 · Verified · Notation primitives inventory drift

**Evidence:** V34 P7 lists the brace "to add", but `staffSVG` already draws one (`:1928-1931`). `repeat-end` and `dyn-mf` are absent. The time-signature bottom number is hard-coded to 4, which is fine for Prep A.

**Correction:** update the P7 inventory.

---

## 5. Missing engine primitives

Ordered by dependency. Draft PRs that may partly cover an item are named but **not assumed**.

1. **Migration v3.2 → 3.4/3.5 with a semantic-equivalence table** (F-01, F-02).
2. **E1–E3 scoring:** 9 of first 10; unscored extras up to 5; no-repeat; category coverage (draft #152).
3. **Attempt persistence and abandon semantics** (F-16).
4. **Assessment contract schema and round compiler with a fail-closed feasibility lint** (§7).
5. **Skill-level eligibility (`assessAfter`), separate from stop presentation;** `pace:false` enforced (F-04).
6. **Tiers, spaced mastery, Tier-1 placement credit and due reviews** (V34 §2, §3, §5).
7. **Sensor stack:**
   - device/piano profile (#185);
   - range and octave sweep (#186);
   - latency loopback;
   - onset guard (#182);
   - sustain judge;
   - dynamics calibration and contrast judge;
   - reference-aware demo suppression;
   - a confidence model with R5 outcomes (timeout, low confidence, replay unscored).
8. **Harbor piano answer path** (draft #195), plus the I06 echo/sequence judge with first-wrong-note semantics.
9. **Timed judge** at 160/130/110 ms; metronome grid; dropout; audible/visual beat switches (I07, I20).
10. **Screen primitives:** I01 keyboard (span, origin, sets, sweeps), I02 hand map, I12 rhythm construction, I13 staff hit-testing and placement, I14 `spotChoice`, I15 creative validator.
11. **Notation:** P2 (bass-staff C4), P5 `stepSkip` (including cross-staff for U12-S02), P6 `staffLine`, `repeat-end`, `dyn-mf`, the cross-staff single-voice contract (F-17).
12. **Recital adapter** (event-level E1, skips = miss, dynamics, repeats; P8).
13. **Mixed-review compiler and evidence ledger** (F-06).
14. **Cool-down** (V34 §4, draft #197), adjusted to the exposure-vs-assessment model.
15. **Narration and asset manifest plumbing;** service-worker offline cache.

---

## 6. Required assets

### Illustrations (ChatGPT art ownership; owner approval)

- **Two-hand dorsal map:** palms down, wrists nearest the learner, thumbs inward, left and right clearly marked. Two variants: numbered (teaching) and unnumbered (scored). Ten finger hit regions of at least 48 dp, with no overlap and accessible names.
- **Keyboard art:** full 88-key; cropped 2-octave and 3-octave views with a declared absolute origin; complete-group highlighting; a centre (C4) marker.
- **Posture sets:** U02-S01, S02 and S03, with at least 4 prompts per category per tier and 2/3/3–4-picture variants, reviewed by a teacher for healthy technique.
- **Small graphics:** dot pictures for black-key tunes; contour paths; LH/RH icons; the lighthouse "two decks" grand-staff picture for T1–T2.
- **Recital stage and instructor "watch me" visuals:** persona count depends on the newer, unfrozen CT design.

### Audio

- **Sampled acoustic piano** across the C2–C7 range used, at three velocity layers (p, mf, f), for demonstrations and ear items.
- **Reference sets:** paired p/f and triple p/mf/f clips.
- **Metronome:** click and accent sounds.
- **Narration:** every prompt, feedback line and count-in, in explorer, standard and direct presentations, with persona framing as approved.

### Notation (engraved by the engine, Claude ownership per V34 P7)

- **Exists:** clefs, ledger lines, bar line, double bar, dotted half, 4/4 and 3/4.
- **Needed:** `repeat-end`, `dyn-mf` (check that `dyn-f` and `dyn-p` actually render), bass-staff C4, cross-staff single-voice layout, construction tiles (quarter, half, dotted half, whole; bar-line tile).

### Song data

- `hcb-black`: positional arrangement, version and tempo.
- Tempo, count-in and `dyn` fields for `hcb`, `mary` and `ode`.
- Lightly Row (`row`, already present) stays encore-only.

---

## 7. Proposed assessment assembly architecture

1. **Item specification (data):** `{id, skillId, category, tiers, modality: screen|piano|either, honestPlayForm, predicate:{type, params}, claims:[pitchOrder|register|onset|sustain|dynamics|selection], assets, fallback}`. `claims` lists only what the sensors can verify. Finger, hand and posture are never claimable.
2. **Skill contract, versioned and per tier:** `{categories, mandatoryByTier, minPerCategory, pianoQuota, relatedMax, maxResponseMs (perNote|firstNote), rhythmTolerance, exceptions:[{rule, approvedBy, date}]}`. Exceptions exist only with recorded owner approval, which makes any relaxation visible.
3. **Static feasibility lint (build time):** for every skill and tier, find a 10-item category multiset meeting every constraint given the item pool, and check ≥4 distinct prompts per category by **musical content**, not wording. If infeasible, the build fails. Nothing is silently relaxed.
4. **Round compiler (runtime):** seeded and deterministic per attempt. It draws the multiset, orders it to avoid consecutive duplicate question keys (and category adjacency, if adopted), never repeats the previous check's seed, and keeps a reserve of unseen same-category items for extras.
5. **Scoring:** the first 10 scored items decide the result, and 9 correct are needed. Each miss queues one unscored corrective item, up to 5.
   - R5 outcomes (timeout, low confidence, replay) are unscored and replaced by an unseen same-category item. After 3 replacements the round pauses with "Let's check your piano setup"; that is not a fail.
   - Fluency is measured from the end of the prompt to the onset.
6. **Instrument availability:** T3 is offered only when the piano profile validates every claim the round needs, including the exact-octave band, latency and dynamics. Otherwise "Connect your piano to show mastery" appears. Nothing is recorded as a fail.
7. **Evidence ledger:** per item, record skillId, category, modality, claims verified, first-try result and confidence. Mixed-review credit reads only items tagged with the source skillId, never related or substituted items.
8. **Mixed reviews:** a coverage plan of windows with ≤5 sources each, ≥2 items per source and a 9/10 pass. Source credit needs every one of that source's items first-try correct, and only when due; it never fills `d1`. `pace:false` sources never affect pass or fail. The world gate is met when each window of the current plan has passed once.
9. **Recitals:** event-level E1 (F-07) and phrase-level items for mixed reviews.
10. **Persistence:** an attempt record at start; abandon semantics as in F-16; resume uses a new seed.

---

## 8. Verification and device-testing protocol

### 8.1 Bench (no hardware)

- **Contract lint:** feasibility per skill and tier; semantic duplicates; anchor ≠ target; Prep A scope (P9); no single-sample absolute dynamics; positional aria labels.
- **Engine unit tests:** E1/E2 boundaries (8/10 fails, 9/10 passes, extras cap), F-16 abandon, spaced mastery days 1/3/6 and 1/4/7, placement as Tier-1 credit, migration fixtures (F-01, F-02), the mixed-review ledger, the recital event judge (skip = miss, 109/111 ms), fluency at 2499/2501 and 2999/3001 ms.
- **Synthetic audio fixtures** (recorded WAVs replayed through the real Listener): repeated notes, decaying-strike octave flips, chords rejected, claps, speech, TV.

### 8.2 Device matrix (with guardian consent for child testers)

- **Tablets:** at least two Android tablets (one mid-range, one low-end) on current Chrome.
- **Instruments:** at least two acoustic pianos (one upright, one grand if available), plus a digital piano through its speakers as a control.
- **Rooms:** a quiet room and a moderate-noise room.
- **Players:** one adult and one child aged about 5–9.
- **Ground truth:** a simultaneous MIDI capture from the digital piano, or 240 fps video of the key-bed for the acoustic pianos.

### 8.3 Device tests

| Test | Method | Trials |
|---|---|---|
| T-LAT | Loopback: app clicks recorded by the mic; per output route; Bluetooth detection | 50 clicks × route |
| T-PITCH | Every key in the claimed range × p/mf/f × 3 repeats, per piano | about 88 × 9 |
| T-ECHO | Scripted 2–5-note sequences including repeats; 20% contain a deliberate error | 200 per piano |
| T-ONSET | Play to the metronome at 60/84/100 BPM; compare with ground truth | 300 onsets |
| T-SUST | Holds of 1/2/4 beats in low, middle and high registers, pedal off | 90 |
| T-DYN | Per-session f/p calibration, then contrasts, per player (the SPEC's "≥95% over 30" for mf as well) | 30 per player per type |
| T-HIL | Demo with learner silent (30 min); learner plays during the demo; same-note case | 100 intrusions |
| T-NOISE | Speech, TV, dog, clap during listening | 10 min each |
| T-TOUCH | Child and adult first-touch accuracy on the hand map, keyboard crops, staff drag-and-snap | 50 targets per person |
| T-A11Y | TalkBack names; non-colour feedback; contrast; reduced motion | full Harbor crawl |
| T-SAVE | Fixtures from v3.2 (secure, placed, self-confirmed, mixed) loaded into new builds; two learners on one device | all fixtures |
| T-OFFLINE | Airplane mode after the first load; cold start offline | 3 runs |
| T-PRIV | Network capture during a full lesson; storage inspection for audio | 1 lesson |

---

## 9. Measurable acceptance criteria

Until each item below is met for a given piano profile, the corresponding item class stays screen-only or practice-only.

1. **Contracts:** 47/47 skills pass the feasibility lint at every tier with zero silent relaxations; every exception carries `approvedBy`.
2. **Migration:** 100% of fixture cases are correct. Zero `mastery` written from placement or human-only evidence. Every changed-meaning ID resets to tier 0 with its legacy record kept.
3. **Scoring:** 9/10 passes, 8/10 fails, extras ≤ 5 and never counted; an abandoned check after a miss is never a pass.
4. **Latency:** after calibration, mean click offset ≤ 10 ms and SD ≤ 15 ms per route. Timed T3 is refused when this is not met or on Bluetooth.
5. **Pitch:** pitch-class accuracy ≥ 99.5% over the claimed range. Exact-octave accuracy ≥ 99% inside the declared band; outside it, no exact-octave scoring.
6. **Sequences:** echo/read sequence accuracy ≥ 98% on correct performances; false acceptance of an erroneous sequence ≤ 1%; repeated-note detection ≥ 98%.
7. **Onsets:** |error| P95 ≤ 30 ms against ground truth after compensation; false onsets ≤ 1 per 100 notes.
8. **Sustain:** hold classification (1/2/4 beats) ≥ 95%; early-release flags shown as advisory unless ≥ 95% on that piano.
9. **Dynamics:** f/p contrast detection ≥ 95% over 30 trials per player. mf stays unscored until the SPEC turn-on test passes.
10. **Hands-in-lap:** false pause ≤ 1 per 30 minutes of demo; true detection ≥ 95% of confident intrusions; never scored.
11. **Noise:** ≤ 1 false note event per 10 minutes of speech or TV.
12. **Touch:** ≥ 95% intended first touch for children and adults on every scored target type; no target < 48 dp except staff positions behind drag, snap and confirm.
13. **Accessibility:** every control named; no sharp/flat labels; feedback never colour-only.
14. **Offline:** full Harbor practice works offline after the first visit.
15. **Privacy:** no audio leaves or persists on the device; no `ms`/dB on child screens; per-learner delete works.
16. **Content:** zero semantic-duplicate or trivial items; at least one instance per tier per category; every recital bound with version, tempo and dynamics.

---

## 10. Recommended implementation dependencies and order

1. **Owner decisions** (§12): D1–D10.
2. **Safety first:** migration table and placement/self-evidence fixes (F-01, F-02), before any 3.4 content can load.
3. **Scoring core:** E1–E3 (#152, reviewed by a non-Claude reviewer), attempt persistence (F-16).
4. **Contract schema, compiler and feasibility lint** (§7). Port the bank into the item schema; fix F-21/F-22/F-23.
5. **Eligibility model and tiers:** skill-level `assessAfter`, `pace:false` enforcement, tiers, spaced mastery, Tier-1 placement.
6. **Sensor stack and device harness:** #185/#186/#182, latency loopback, onsets, sustain, dynamics, reference-aware suppression. **Run T-LAT, T-PITCH, T-ECHO and T-ONSET before building piano-scored content.**
7. **Harbor answer primitives:** piano path (#195), echo judge, timed judge, I01/I02/I14 screen primitives.
8. **Notation and construction:** I12/I13; P2, P5, P6; `repeat-end`; the cross-staff decision (F-17).
9. **Recital adapter and song bindings.**
10. **Mixed-review compiler and ledger.**
11. **Cool-down,** adapted to the exposure model (#197).
12. **Hands-in-lap monitor.**
13. **Assets and narration;** offline cache.
14. **Content compile:** 3.4 (U01–U09), then 3.5 (U10–U12). Independent review at exact heads. Device acceptance (§9 criteria, §8 tests). Then Kevin's tablet play-through.

---

## 11. Comparison with the coordinator's v0.3 review (read after my initial findings)

**v0.3 findings I independently confirm:**
- R01 coverage; R14/R15 staff positions; R16 inactive-staff notation (with a different proposal, F-17); R17 `ode` dynamics and gate; R19 for U05-S01 and U07-S04; R20 stop interleaving; R21 workload (same 2,200 figure); R05 `hcb-black` absent;
- the recital catalog counts;
- the 33-bar tune arithmetic;
- proposal 2 (coverage windows), which F-06 refines.

**Where I differ from or add to v0.3:**
- R20 treats tier, stop, cool-down and placement rules as existing authority; at the pin they do not exist (F-03). Placement and self-report actually write `secure` (F-02). Strict stop order also makes posture gate (F-04).
- Missing from v0.3:
  - the P0 save and meaning collision (F-01);
  - the full quota scan, which adds U03-S01, U06-S03, U10/U11/U12-S02 and undefined categories (F-05, F-26);
  - recital E1 unit and follower leniency (F-07);
  - concrete timing, latency, octave, echo-cancellation and muting defects in code (F-08 to F-12);
  - sharp-named aria labels (F-14);
  - rhythm pad cues (F-15);
  - abandon integrity (F-16);
  - touch arithmetic (F-18);
  - narration and offline (F-19, F-20);
  - bank semantic defects (F-21 to F-23);
  - per-note vs first-note fluency (F-13);
  - posture inside the mixed review (F-06).
- v0.3 says it made "no claim of runtime execution". I executed the engine suite and probes, as recorded in §0.5.

---

## 12. Unresolved owner decisions

- **D1** Exposure vs assessment eligibility model (F-04).
- **D2** Per-skill quota resolution: option (a), (b) or (c) from F-05, for U03-S01, U05-S01, U06-S03, U07-S04, U10/U11/U12-S02.
- **D3** Mixed-review windows, posture handling, related-item attribution, and the meaning of the U12-S04 gate (F-06).
- **D4** Recital scored unit (event-level 9/10 proposal) and tempo bindings (F-07).
- **D5** Grand-staff notation: structural rests (v0.3), cross-staff single voice (F-17) or phrase cards.
- **D6** Register band threshold (G4 vs G5) and the exact-octave band (F-09).
- **D7** Staff fluency per note vs first note (F-13).
- **D8** Abandon semantics (F-16).
- **D9** Schedule target: 2–4 weeks vs the measured workload (F-24).
- **D10** Placement past a world vs the U12-S04/S06 gate (F-25); categories for U08-S01, U09-S03 and U02 (F-26).

## 13. Next review criteria

- Before resubmission: all P0/P1 findings either corrected or carrying a recorded owner decision.
- The feasibility lint passes 47/47 skills.
- Migration fixtures exist.
- Bank defects fixed.
- Device evidence for T-LAT, T-PITCH, T-ECHO and T-ONSET on at least one tablet and piano pair.
- A non-Claude reviewer confirms F-01, F-02, F-03, F-10 and F-13 because of the self-review disclosure in §0.3.

*No claim of real-device testing or educator certification is made in this report.*
