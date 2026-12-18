# Melody Harbor — A5 independent technical and assessment review (Control Tower issue #17)

**Reviewer:** Claude (technical lane only), 2026-12-18 UTC. Read-only review; no fixes, mastery changes, production source edits or Control Tower `main` mutation.
**Verdict:** `RETURN_FOR_CORRECTION`. The design-level arithmetic is reproduced. Actual eligibility remains `BLOCKED_EVIDENCE` for every window. Details are in §8.

The author's reported counts reproduce exactly from independent processes, each exiting 0:
- A4: 3,000/3,000 conditional assemblies.
- A5: 8,800/9,700 conditional assemblies, with the same nine blocked windows.
- Special workflows: 215/215 synthetic checks.

Every one of the 1,643 A5 reference answers that can be recomputed from its public stimulus is consistent.

The gaps are in the verifiers and workflow contracts themselves, not in the arithmetic:
- Wrong, substituted, omitted and extra answer notes pass silently.
- A dropped plan category passes silently, and so do widened timing tolerances.
- The T3 real-piano quota is not enforced.
- The recital scorer fails any performance that deviates from the synthetic grid by ±5% tempo or by 120 ms of latency.
- A single note played 111 ms late fails Hot Cross Buns, while a wrong note played on time passes.
- Review replay protection can be bypassed with a new round id.
- A forward device-clock jump awards Day 3 and Day 6 retention in one sitting.

None of these involve the live engine, which still implements none of the A3–A5 contracts.

---

## 0. Evidence pins and disclosure

### 0.1 Exact inputs

The inputs came from a read-only `git archive` of Control Tower `9895f32c50b670d9d0adfa75323901bed4929e59` (2026-12-18T06:09:28-08:00). The artifacts directory was made non-writable before the runs.

| Artifact | Required blob | Observed blob | sha256 | Commit introducing |
|---|---|---|---|---|
| A5 instances JSON | b418de57dd99846ca7d25e4c22d3ca556e65629b | match | eaf9eaf1bc1c8d17e0f0dac83fc1902f8696cb6cb1eb653d6bfcc444b50d18d5 | 9895f32 |
| A5 reproducer JS | 54b0b0e275fa87e394fe7236d71836d5e377371d | match | 0f3b162d2cec3ba77e48c335ec4158701127049b46bc91c29931b83d0f732442 | 9895f32 |
| Special-workflow fixtures JSON | 9e8feb9b72eb336c9079c3013a875126824d7f79 | match | 67650a26efe8a087cb3a70c26288803da290fd834f7539e93d4da8939f5a6472 | 9895f32 |
| Special-workflow reproducer JS | 94636045e1b6b5b2d9073d9eac1c01420f91b50f | match | d901904e5376b45fa1c62474bf733f2f5051c6ef969b8c0c9f5c517bd7acdec4 | 9895f32 |
| A4 instances JSON | e46b3b2f68920f02f532eb8eaae8932bb39925e1 | match | e49d45473a62423785a63a1f04b09bc160993e93675da2f96b430f2feed0f4a3 | 2278cc2 |
| A4 reproducer JS | d437221f0aec1ceb45adee1b61b39166774eeb02 | match | 7e7f542b19c1a15619d7a76b0b150b3a8585c44c400588ffdc01b8bef7f6319b | 2278cc2 |
| A3 inventory | c4f5f15d7ee994bbca242b1f09ece8bf7dff9735 | match | — | — |

**Drift**
- Control Tower `main` is at `1255b88`. The only change since `9895f32` is a hair-QA receiving file plus `project.json`, so there is no Harbor drift.
- NoteQuest `origin/main` is still `0f48b2b5bc5cad8cb9ba04aad383d34cb6c30eaa`, unchanged.

**Other documents read**
- Owner decisions D1–D10 (`melody-harbor-owner-decisions-v0.1.md`).
- Review integration C01–C16 (`melody-harbor-independent-review-integration-v0.1.md`).
- A3 shared contracts and audit, the A4 kickoff and resolution, and the A5 checkpoint and kickoff.
- At the pinned NoteQuest commit: `index.html`, Prep A spec and V34.

**Not consulted:** the educational lane and any Grok output.

### 0.2 Disclosure
- I wrote the original issue #17 report (`HARBOR_TECHNICAL_REVIEW_ISSUE17.md`, NoteQuest [kevintmacneill/NoteQuest#205](https://github.com/kevintmacneill/NoteQuest/pull/205)).
- Claude sessions also wrote V34 and earlier engine pull requests.
- I did not write A3, A4 or A5.
- Findings below that rest on V34 semantics (A5-T05, A5-T09) should be confirmed by a non-Claude reviewer.

### 0.3 Kinds of evidence (kept separate throughout)

| Label | Meaning | Present in this review |
|---|---|---|
| **RD** reference-design validation | Author JSON designs checked by author verifier logic | Yes (reproduced) |
| **SC** synthetic contract testing | Author or reviewer fixtures on predicate functions, synthetic events | Yes (author 215, reviewer adversarial) |
| **ET** actual engine testing | NoteQuest runtime executes the contract | **No.** The pinned engine implements none of these contracts. Its existing suite was re-run only as a baseline (§1.4). |
| **DQ** device qualification | Real tablet, piano, microphone, latency or AEC measurement | **No.** None performed or claimed. |

---

## 1. Independent reproduction (exact processes)

All three runs used Node v22.23.5, started from the artifacts directory, with stdout, stderr and exit status captured to files. The evidence directory is listed in §9.

```sh
node melody-harbor-assessment-shortage-reproduce-a4-v0.2.js melody-harbor-assessment-shortage-reference-instances-a4-v0.2.json
node melody-harbor-remaining-reference-reproduce-a5-v0.2.js melody-harbor-remaining-reference-instances-a5-v0.2.json
node melody-harbor-special-workflow-reproduce-a5-v0.2.js melody-harbor-special-workflow-fixtures-a5-v0.2.json
```

| Run | Exit | stderr | stdout (exact) | Author-reported | Match |
|---|---|---|---|---|---|
| A4 | **0** | 0 bytes | referenceInstances 362, categoryTierPools 63, plans 30, conditionalRounds **3000**, originalShortageRounds 2600, resolvedConditionalWindows 26, actualEligibilityBlocked 3000, noPianoBlocked 1000, missingCategoryBlocked 3000, recurrences U05-S02 T1 (min 6), U10-S03 T1 (5), U11-S03 T1 (5), minCategoryDistinct 4 | same | ✔ |
| A5 | **0** | 0 bytes | references 2264, pools 324, plans 97, conditionalPassWindows 88, blockedWindows **9**, conditionalAssemblies **8800**, blockedAssemblies 900, actualEligibilityBlocked 9700, noPianoBlocked 2700, missingCategoryBlocked 9700 | same | ✔ |
| Special workflows | **0** | 0 bytes | tests **215**, pass 215, fail 0 | same | ✔ |

**What exit 0 means.** Each wrapper recomputes the full result and compares it with the `results` or `verification` block saved in its JSON, setting exit 1 on any mismatch. Exit 0 therefore also shows that the saved per-window results equal a fresh recomputation. This is the first standalone process exit for these wrappers; the A4 and A5 checkpoints both state that none had been claimed before.

### 1.1 Nine blocked windows (independently recomputed)

My recomputation matches the checkpoint exactly:

| Window | Blocked category (distinct designs) |
|---|---|
| U01-S02 T2 | register-play (0), register-name (0) |
| U01-S02 T3 | register-play (0), register-name (0) |
| U01-S03 T3 | side-plus-register (0) |
| U06-S01 T1, T2, T3 | g01 (3) |
| U07-S01 T1, T2, T3 | g01 (3) |

The three D6 windows and the six finite-domain windows fail closed at the capacity gate, as intended.

### 1.2 Structure count
- Ordinary competency-tier combinations: A5 contributes 93 across 31 skills and 97 windows, including the U05-S01 T3 A/B split and the U06-S03 T1, T2 and T3 A/B splits. A4 contributes 30 across 10 skills.
- Special workflows contribute 18 tier structures (4 recitals, 2 reviews).
- Total: 93 + 30 + 18 = **141 tier structures over 47 distinct skills**. ✔ This is structural accounting only, not readiness.

### 1.3 Song binding cross-check (reviewer probe)
- The fixture events for hcb (13), mary (26) and ode (28) are **identical** in pitch, onset and duration to the pinned `index.html` `SONGS` lines 515–518.
- `hcb-black` (13 events) is **not** in the pinned catalogue, consistent with "PROPOSED_POSITIONAL_MAPPING_NO_ASSET".

### 1.4 Engine baseline (ET context only)
- `tests/run_engine_tests.sh` exited **0** on this branch's working tree. Its only difference from `0f48b2b` is the issue #17 report file.
- Static counts in the pinned `index.html`:

| Search term | Occurrences |
|---|---|
| `tier` | 0 |
| `cooldown` | 0 |
| `minPerSkill` | 0 |
| `latency` | 0 |
| `dynamics` | 0 |
| `mfPlay` | 0 |
| `highWater` | 0 |
| `hcb-black` | 0 |
| `indexedDB` | 0 |
| `serviceWorker` | 0 |
| `echoCancellation` | 2, both `false` |

- Journey readiness exists as `J_ITEMS=5, J_PASS=4` (`index.html:1536`), which is 80% and not 90%.
- **Conclusion: no A3–A5 contract is executable by the pinned runtime.** C01 and C02 remain unchanged from the original review.

---

## 2. Independent answer oracle (reviewer-written)

`tools/oracle-a5.js` recomputes the expected answer of every A5 row whose stimulus determines it. It does not use the author's signature or verifier code. It covers:
- black-key groups and positions;
- echo and pattern notes;
- higher/lower, left/right and contour direction;
- finger and anchor mappings for both hands;
- nearest named key;
- key letters;
- pitch-class sets and ascending/descending sweeps;
- alphabet next, previous, sequence and step/skip;
- note values and bar counts;
- staff letter, diatonic position, direction and step/skip;
- grand-staff hand assignment and Middle C locations;
- every "then play" conjunction.

**Result:** 2,264 rows; **1,643 checked, 1,643 consistent, 0 mismatches**; exit 0.

The 621 rows it could not check:
- free-text or illustration tasks;
- screen proxies for duration and dynamics;
- center-out sweeps, where only set membership was checked and the order convention is unverified;
- timed lines, which the author verifier already expands and checks;
- clef and staff-structure tasks;
- `C_position_comparison` and `grand_C_relationship`.

**Bug in my own first run.** The first pass reported 37 mismatches, but all were vocabulary differences on my side ("little" versus "pinky", "same/repeat" versus "same"). The final run fixes this. Both outputs are not kept; the final one is saved.

---

## 3. Adversarial testing of the author verifiers

`tools/adversarial.js` loads the author's **exact** `verifyA5`, `validateDesign` and signature functions from the pinned scripts (only the CLI tail is removed). It applies one mutation per case to a deep copy of the pinned input. Outcomes:
- **REJECTED** — the verifier threw.
- **CHANGED** — accepted, but the published counts differ.
- **SILENT** — accepted with identical counts.

### 3.1 A5 reference-instance verifier

| Mutation | Expected | Outcome |
|---|---|---|
| duplicate ID | reject | REJECTED ✔ |
| row marked `QUALIFIED` (premature eligibility) | reject | REJECTED ✔ |
| signature text tampered | reject | REJECTED ✔ |
| pitch 109 / staff diatonic off by one / bar sum wrong / repeat not expanded / T1 pulse at 140 bpm / piano count > category count | reject | REJECTED ✔ (the last as a `RangeError` crash, not a clean rule) |
| plan length 11 / category count 1 | reject | REJECTED ✔ |
| **wrong target:** `U06-S01/T1/g01/02` "nearest D" answer changed 62→63 (signature recomputed) | reject | **SILENT** ✘ |
| **substituted note:** echo answer differs from the heard model (`U03-S01/T1/g05/01`) | reject | **SILENT** ✘ |
| **omitted note** in echo answer (`U03-S03/T1/g02/01`) | reject | **SILENT** ✘ |
| **extra note** in echo answer | reject | **SILENT** ✘ |
| staff note C answered "D" (`U10-S02/T1/g01/01`) | reject | **SILENT** ✘ |
| contour "up" answered "down" | reject | **SILENT** ✘ |
| LH C-position finger 5 answered 1 | reject | **SILENT** ✘ |
| conjunction parts disagree (names C, plays D) | reject | **SILENT** ✘ |
| RH C-position timed line contains C6 (`U08-S04/T1/g02/01`) | reject | **SILENT** ✘ (the domain check exists only for U09-S03 and U12-S03/S05) |
| T3 pulse `toleranceMs` 110→1000 | reject | **SILENT** ✘ (tolerance is stripped from the signature and never range-checked) |
| T3 compound rhythm `toleranceMs` 110→600 | reject | **SILENT** ✘ |
| mode token `"Q"` | reject | **SILENT** ✘ |
| posture picture marked real-piano mode `P` | reject | **SILENT** ✘ |
| **plan drops a required category** (U01-S01 T1 `echo-in-group` folded into `find-two`) | reject | **SILENT** ✘ (no contract-to-plan category check) |
| **T3 piano quota zeroed** (U01-S01 T3) | reject | CHANGED ✘ (accepted; only `noPianoBlocked` falls) |
| duplicate plan | reject | CHANGED ✘ (89 pass windows published) |
| plan with tier 4 | reject | CHANGED ✘ (counted as a "blocked window") |
| row with tier 4 or unknown skill `U99-S99` | reject | CHANGED ✘ (orphan pool accepted) |
| cosmetic duplicate with an unlisted key (`theme:"blue"`) | reject | CHANGED ✘ (counted as a distinct design) |
| cosmetic duplicate on a listed key (`view`) | reject | REJECTED ✔ |

### 3.2 A4 verifier

| Mutation | Outcome |
|---|---|
| duplicate ID | REJECTED ✔ |
| premature eligibility | REJECTED ✔ |
| wrong sweep member | REJECTED ✔ |
| mf in played contrast | REJECTED ✔ |
| Middle C keyboard target moved to D4 | **SILENT** ✘ |
| substituted letter-pattern note | **SILENT** ✘ |
| T3 piano quota zeroed | REJECTED, but only because the P-only pool then fails assembly (incidental, not a rule) |
| category dropped | REJECTED, also through assembly failure, incidentally |
| `finiteRepeat:true` on a non-finite plan | SILENT (harmless only while pools stay ≥10) |

### 3.3 Tautological negative controls
In both verifiers the three "fail-closed" negative tests are weaker than they look:
- **`actualEligibilityBlocked`** is 100% by construction. Every row is required to be unvalidated, so no `QUALIFIED` path is ever exercised positively.
- **`missingCategoryBlocked`** only ever removes `Object.keys(counts)[0]`, the first category.
- **`noPianoBlocked`** is not compared with any required T3 quota.

The 9,700, 2,700 and 9,700 figures are therefore **not evidence** of qualification gating, category coverage or piano honesty.

---

## 4. Special-workflow contracts (D3, D4, D8, D10): adversarial probes

`tools/adversarial-workflows.js` exposes the author's own `score`, `review`, `nextDue` and `worldGate` functions. It does this by inserting one hoisted `return` at the top of `verifyWorkflows`; no logic is changed.

### 4.1 Recital scoring (D4)

| Probe (perfect pitch unless noted) | hcb (N=13) | mary (26) | ode (28) |
|---|---|---|---|
| uniformly 5% faster or slower | **MISS** (3/23) | **MISS** | **MISS** |
| uniformly 10% slower | **MISS** | **MISS** | **MISS** |
| every note +120 ms (uncompensated latency) | **MISS** (0 correct) | **MISS** | **MISS** |
| one wrong pitch on time | PASS 12/13 | PASS | PASS |
| one wrong pitch 109 ms late | PASS (substitution) | PASS | PASS |
| one wrong pitch 111 ms late | **MISS** (omission + extra, 12/14) | PASS | PASS |
| one **correct** pitch 111 ms late or early | **MISS** (12/14) | PASS 25/27 | PASS 27/29 |
| one skipped note | PASS 12/13 | PASS | PASS |

**Interpretation**
- Alignment is locked to absolute time against `syntheticBeatMs`. No tempo is estimated, no performance-relative grid is used, and there is no latency offset.
- A rhythm-only error just outside ±110 ms is charged **twice**: as an omission and as an extra. The A3 shared contract (§3) says "No substitution double penalty", and D4 counts skipped notes as single errors.
- For the 13-note pieces, one slightly late correct note fails while one wrong note passes.
- The fixture `-late` test checks only the counts, not the pass/fail outcome, which is why this was not caught.

### 4.2 Mixed review and retention (D3)

| Probe | Result |
|---|---|
| identical item evidence resubmitted under a new round id | **CONDITIONAL_PASS**, coverage re-credited |
| a later round reusing earlier item ids | **CONDITIONAL_PASS**, Day 6 slot credited |
| device clock moved forward within one sitting (claimed days 3, then 6) | U01-S01 mastery becomes **[1, 3, 6] in one sitting** |
| item with `firstCorrect = null` (technical failure) | `BLOCKED_INVALID_ENVELOPE` for the whole round (no unscored path) |
| `nextDue` for days 1, 2, 3, 6 and day 5 | d2 not on day 2, d2 on day 3, d3 on day 6, not on day 5 ✔ |

**Coverage structure**
- U05-S04: 2 windows, 10/10 required sources.
- U12-S04: 8 windows, 40 slots, 38/38 distinct required sources. U01-S01 and U01-S02 are repeated to fill the last window.
- No posture, recital or review skill appears in either required list ✔.

### 4.3 What the special fixtures do not cover
- **D7 first-onset timing.** No predicate encodes the 2,500 ms or 3,000 ms single-response bound, or a passage first-onset clock. A search of all 2,264 A5 rows finds only rhythm `toleranceMs` values (160/130/110) and no response-time field.
- **D8 attempt state machine.** It is only touched by "outage → INCOMPLETE". Pause, resume, abandon, restart and mic-loss are untested.
- **D2 split aggregation.** No test shows that U05-S01 T3 A+B or U06-S03 A+B both have to pass.
- **D10 readiness.** `worldGate` takes booleans. It does not model the actual journey readiness `J_ITEMS=5 / J_PASS=4` (80%).

---

## 5. Correction register (prioritised)

**Severity scale**
- **P0** — false mastery or evidence integrity.
- **P1** — would mis-score or falsely pass or fail a formal assessment if implemented as specified.
- **P2** — verification gap or contract ambiguity.
- **P3** — minor.

Each finding is labelled with its evidence kind (§0.3).

### A5-T01 — Reference verifier does not check answer correctness (P1, RD)
- **Evidence:** §3.1 and §3.2. Ten answer-level mutations (wrong target, substituted, omitted or extra notes, wrong letter, direction, finger, conjunction mismatch) are SILENT in A5, and two are SILENT in A4.
- **Expected:** a verifier that "validates evidence" rejects any expected answer not derivable from its public stimulus.
- **Actual:** only pitch range, staff geometry, meter, onsets and a few skill-specific domains are checked.
- **Consequence:** the current data are consistent (§2), but any later edit can introduce wrong answer keys undetected. These keys become the scoring predicates.
- **Correction:** add a per-kind answer oracle, as in `oracle-a5.js`, that is independent of the author generator. Fail any row whose kind has no oracle unless it is explicitly marked for human review.
- **Verification:** all mutations in §3 should be REJECTED.

### A5-T02 — Plans are not checked against the contract matrix (P1, RD)
- **Evidence:** category dropped is SILENT; T3 piano zeroed is CHANGED; a duplicate plan is accepted; a tier-4 plan is counted as blocked.
- **Expected:** D2 requires "explicit category distributions … honest piano … complete required learning-objective coverage."
- **Correction:**
  - Load the A3 contract matrix as authority.
  - Require plan categories to equal the contract categories, and each piano quota to be at least the contract quota.
  - Require exactly one plan per skill, tier and window.
  - Require tier ∈ {1,2,3} and a known skill.
  - Reject `piano > count` with a rule, not a crash.
- **Verification:** the plan mutations in §3.1 should be REJECTED.

### A5-T03 — Negative controls are tautological (P2, RD)
- **Evidence:** §3.3.
- **Correction:**
  - Add a positive-control fixture in which a subset is `QUALIFIED`. Assemblies should pass only when enough qualified designs exist.
  - Remove each category in turn, not only the first.
  - Compare the no-piano block against the contract's required T3 quota.
- **Verification:** the counts become discriminating.

### A5-T04 — Timing tolerances and modes are not validated (P1, RD → future ET)
- **Evidence:** tolerances widened to 1000 ms and 600 ms are SILENT; the invalid mode `Q` and `P` on a posture picture are SILENT.
- **Correction:** enforce per-tier tolerances as written in the contract (T1 160, T2 130, T3 110 ms; recital 110 ms). Enforce the mode enum {S, P}. Allow a per-kind permitted-mode table, so that posture, clef and illustration tasks are never `P`.
- **Verification:** the mutations are REJECTED.

### A5-T05 — Recital alignment is locked to an absolute grid (P1, SC)
- **Evidence:** §4.1. Uniform ±5% tempo, or +120 ms constant latency, fails every song.
- **Expected:**
  - D4 T2/T3 are at "prescribed" tempi, which are still **unbound**.
  - T1 is guided phrase learning.
  - The contract requires latency-compensated onsets (C11).
- **Consequence:** if implemented, children would fail recitals for ordinary tempo drift or device latency. That is a false learner failure.
- **Correction (contract, not a mastery change):** score onsets relative to the performance tempo, either with a tempo-tracking alignment or with a tempo estimated from the first matched events within a bounded band. Subtract measured device latency before alignment. State the allowed tempo band for each tier. Keep ±110 ms per-onset after normalisation.
- **Verification:** ±5% and ±10% uniform tempo pass, while inconsistent tempo and real rhythm errors still fail. Repeat with measured latency on devices (DQ).

### A5-T06 — Rhythm-only error counted twice (P1, SC)
- **Evidence:** §4.1. A correct pitch at +111 ms counts as an omission plus an extra (12/14), so hcb fails. A wrong pitch at +109 ms counts as one substitution and passes.
- **Expected:** A3 §3 says "No substitution double penalty". D4 says "including required pitch and rhythm" and "skipped notes count as errors".
- **Correction:** add a two-stage alignment.
  1. Match by order and pitch within a wider association window, for example half a beat.
  2. Grade the timing of each matched event as correct or as a rhythm error.

  An unmatched observed event is an extra; an unmatched expected event is an omission. Each expected event then contributes at most one error.

  This changes the proposed denominator policy, so it is an owner and independent-review item, not a silent change.
- **Verification:** late-correct and late-wrong both count as exactly one error; boundary tests at 109/111 ms and at the association-window edges.

### A5-T07 — Review replay protection keyed on a caller-supplied round id (P0 if implemented, SC)
- **Evidence:** §4.2. Identical evidence under a new id is re-credited, and reused item ids credit Day 6.
- **Expected:** A3 §1 says "Reject … duplicate evidence"; T27 says "replayed result … no duplicate … credit".
- **Correction:**
  - Round ids are issued only by the engine at assembly time and bound to the persisted plan and seed.
  - Item evidence ids are globally consumed per profile.
  - Credit requires that the round id was issued, not yet consumed, and that its items match the issued plan.
- **Verification:** both replay probes return `BLOCKED_DUPLICATE_ATTEMPT`.

### A5-T08 — Forward clock jump grants spaced mastery in one sitting (P0 if implemented, SC)
- **Evidence:** §4.2. Mastery reaches [1,3,6] within one sitting.
- **Expected:** V34 and D3 require spaced evidence. The high-water mark only stops rollback.
- **Correction:** the owner has to choose a trusted-time policy. Options:
  - require a monotonic elapsed-time floor between slots, for example 36 hours of measured uptime or session separation;
  - cap the day index at the high-water mark plus the real elapsed time;
  - flag jumps larger than N days for re-verification.

  None of these changes the 1/3/6 rule.
- **Verification:** a forward-jump fixture yields no Day 3 or Day 6 credit; genuine elapsed days still credit.

### A5-T09 — D7 fluency absent from A5 predicates (P1, RD)
- **Evidence:**
  - No response-time field exists in any of the 2,264 rows.
  - The A3 shared contract §2 keeps the source values: 2,500 ms for keyboard geography and letters, 3,000 ms for staff T3.
- **Consequence:** T3 rounds assembled from these rows would grant mastery without the canonical fluency requirement. That would be a silent relaxation.
- **Correction:**
  - Add `responseLimitMs` and its reference point (end of prompt, or first valid onset for passages) to every applicable T3 row and kind.
  - Add D7 fixtures: single-note late miss; passage first-onset pass with continuous playing; no per-note clock inside passages.
- **Verification:** an oracle check that every applicable T3 row carries the limit; D7 boundary fixtures.

### A5-T10 — Technical failure inside a review voids the whole round (P2, SC)
- **Evidence:** `firstCorrect=null` gives `BLOCKED_INVALID_ENVELOPE`.
- **Expected:** D8 and A3 §1 say timeout or input failure is unscored, and the question is preserved and re-presented.
- **Correction:** define where technical failure is filtered (before commit). Add a fixture showing the round continuing with no recorded miss.

### A5-T11 — Split-window aggregation is not executable (P2, RD/SC)
- **Evidence:** the U05-S01 T3 A/B and U06-S03 T1–T3 A/B splits are verified as independent windows. No aggregate predicate exists.
- **Correction:** add an aggregation fixture: both windows pass, same tier, same day rules, no averaging, and the first window's evidence expires after a defined time. This is still subject to owner approval under D2.

### A5-T12 — U05-S01 T3 mastery rests mainly on pitch proxy (P2, RD)
- **Evidence:** T3 split A has 6/10 `anchored-play` items, 5 of them piano; split B has 8/10, 5 piano. Every such row says "pitch proxy only; physical finger unobserved".
- **Consequence:** this is honest labelling, but a finger-numbering competency is certified mostly by pitch evidence that cannot show which finger was used.
- **Correction:** have the owner or educator decide whether pitch-proxy items can count towards T3 finger-number mastery, or whether T3 should rely on screen identification and mirror items plus an explicitly unscored observed-play activity. This is not a mastery change until that decision is made.

### A5-T13 — Self-anchored finite target (P2, RD; educational lane to confirm)
- **Evidence:** `U06-S01/T*/g01/01` asks for the nearest C with anchor 60, and the answer is 60. `U07-S01/T*/g01/01` asks for C4 with anchor 60, and the answer is 60.
- **Consequence:** if the anchor is visible, one of the three "finite targets" is answer leakage. The finite-domain exception would then effectively rest on two genuine targets.
- **Correction:** say whether the anchor is visible. If it is, replace the self-anchored form or move the anchor to a different landmark. This bears directly on whether the proposed three-target exception is justified.

### A5-T14 — Same-pitch repeat onsets (P2, DQ dependency)
- **Evidence:**
  - 18 U03-S01 "same" contour compound rows expect an echo of a repeated pitch, for example [48,48].
  - Repeated-note detection is also needed by U10-S02, U11-S02 and U12-S02 "repeat" items played at T3, and by recitals (hcb C4 C4; ode E4 E4).
  - The pinned mic needs 3 stable ticks and has no re-articulation detector.
- **Correction:** add `REPEAT_ONSET` as an explicit dependency, and hold these rows until re-articulation onset is validated on devices.

### A5-T15 — Dependency manifest incomplete (P3, RD)
- **Evidence:** 264 rows carry `ONSET` but only 54 carry `LATENCY`.
- **Correction:** derive dependencies from the predicate kind rather than hand-tagging them.

### A5-T16 — Readiness gate is boolean (P2, SC/ET)
- **Evidence:** `worldGate` takes booleans, and the engine's journey uses 4/5.
- **Correction:** bind readiness to the actual journey contract, or record an owner decision on whether 4/5 readiness stays a separate standard from the 90% mastery rounds.

---

## 6. C01–C16 dispositions (technical lane)

| Cluster | Evidence now | Disposition |
|---|---|---|
| **C01** migration, evidence integrity (P0) | No migration fixtures in A3–A5. The engine is unchanged (§1.4). | **OPEN / HELD_ENGINE.** Not closable by design artifacts. |
| **C02** capability baseline | Static counts §1.4. Engine suite passes as a baseline only. | **OPEN / HELD_ENGINE.** No capability manifest yet. |
| **C03** prerequisites | Dependency tags exist (`L2_/L7_…DEMONSTRATED`). No executable prerequisite lint. | **PARTIAL.** Educational lane leads. |
| **C04** feasibility, categories | Reproduced: 118 conditional and 9 blocked windows. Verifier defects A5-T01 to T04. | **RETURN** (verifier hardening). The finite-exception decision is pending A5-T13. |
| **C05** mixed review, gate | Coverage structure ✔ (§4.2). Replay and clock defects A5-T07, T08. Readiness A5-T16. | **RETURN.** |
| **C06** recital | Three songs match the pinned catalogue. hcb-black has no asset. Alignment defects A5-T05, T06. Tempi unbound. | **RETURN.** |
| **C07** D5 grand staff | Cross-staff event domains checked (U12-S03/S05). No rendered engraving. | **HELD_D5.** |
| **C08** semantic defects | Oracle 1,643/1,643 consistent. Self-anchor A5-T13. | **PARTIAL → near-close** after A5-T13. |
| **C09** coverage, tiers | 141 structures accounted for (§1.2). | **PARTIAL.** Actual items unqualified. |
| **C10** teaching | Out of technical scope. | **N/A (educational).** |
| **C11** timing, fluency | Tolerances encoded. No fluency field (A5-T09). No latency or tempo normalisation (A5-T05). | **RETURN.** |
| **C12** D6 | Three windows fail closed correctly. | **HELD_D6** (correct behaviour). |
| **C13** AEC, dynamics | Screen proxies labelled. Repeat-onset dependency (A5-T14). Engine AEC off. | **HELD_DEVICE.** |
| **C14** accessibility | Dependency tags only. | **HELD_ASSET.** |
| **C15** persistence | Review replay (A5-T07). No D8 state-machine fixtures (A5-T10). | **RETURN.** |
| **C16** offline, privacy, assets | No change. | **HELD_ENGINE.** |

**Scope of these dispositions**
- No original issue #17 finding is closed by A5. F-01 and F-02 (P0) remain open under C01.
- D7, D8 and D10 are approved designs whose executable contracts are still missing: A5-T09, A5-T10 and A5-T16.

---

## 7. Owner decision queue (technical; proposals only)

1. **Recital alignment** (A5-T05, A5-T06): tempo-relative, latency-compensated, two-stage alignment with at most one error per expected event. This replaces the absolute-grid, double-charge proposal.
2. **Trusted time** (A5-T08): which forward-clock policy protects the 1/3/6 spacing.
3. **Pitch proxy for finger mastery** (A5-T12): whether pitch-proxy items may count towards U05-S01 T3.
4. **Finite-domain exception** (U06-S01 and U07-S01 g01): decide only after A5-T13 is resolved, because one target may be self-anchored.
5. **Readiness standard** (A5-T16): keep the 4/5 journey readiness or bind it to 90%.
6. **Split aggregation** (A5-T11): approve or reject the A/B split windows with the explicit aggregation rule.

---

## 8. Verdict and acceptance criteria for the next review

**Verdict: `RETURN_FOR_CORRECTION`.**
- **Accepted at RD level:**
  - the reproduced counts;
  - the nine blocked windows;
  - 141 structures over 47 skills;
  - answer consistency of the 1,643 oracle-checkable rows;
  - song-binding fidelity for hcb, mary and ode.
- **Not accepted:** verifier assurance (A5-T01 to T04), recital and review contracts (A5-T05 to T08), and D7 completeness (A5-T09).
- **Actual eligibility:** `BLOCKED_EVIDENCE` everywhere. There are no ET or DQ results.

**The next review accepts when:**
1. Every mutation in `evidence/adversarial-a4a5.json` marked SILENT or CHANGED with expectation REJECT is REJECTED by the author verifier, with exit ≠ 0 from the CLI.
2. A positive-control `QUALIFIED` fixture shows the gates discriminate (A5-T03).
3. The workflow probes in `evidence/adversarial-workflows.json` give:
   - tempo ±5% and ±10% → PASS;
   - +latency compensated → PASS;
   - late correct → exactly one error;
   - replay and new id → BLOCKED;
   - forward clock → no credit.
4. Every applicable T3 row carries a D7 limit and reference point, with boundary fixtures.
5. D8 state-machine fixtures cover pause, resume, abandon, restart and mic-loss, with no fabricated misses.
6. ET follows: a capability manifest and runtime tests against an engine branch, reviewed by a non-Claude reviewer.
7. DQ follows: device latency, repeat-onset, AEC and dynamics measurement on real tablets and pianos.

---

## 9. Reproducible evidence (saved alongside this report)

Directory: `coordination/curriculum/harbor-review-evidence/a5/`

| File | Content |
|---|---|
| `a4.stdout`, `a4.stderr`, `a4.exit`; `a5.*`; `sw.*` | Exact author-script processes (§1) |
| `engine-tests.stdout`, `.stderr`, `.exit` | Pinned engine suite baseline |
| `oracle-a5.json`, `.exit` | Independent answer oracle output (§2) |
| `adversarial-a4a5.json`, `.exit` | Verifier mutation results (§3) |
| `adversarial-workflows.json`, `.exit` | Workflow probes (§4) |
| `tools/oracle-a5.js`, `tools/adversarial.js`, `tools/adversarial-workflows.js` | Reviewer scripts. Read-only; no network. They take the artifacts directory (and for workflows the pinned `index.html`) as arguments. |

**To rerun**

Export the pinned artifacts:
```sh
git -C <control-tower> archive 9895f32c50b670d9d0adfa75323901bed4929e59 data/projects/notequest/artifacts | tar -x -C <dir>
```

Run the author scripts as in §1, from `<dir>/data/projects/notequest/artifacts`. Then run the reviewer scripts:
```sh
node tools/oracle-a5.js <artifacts>/melody-harbor-remaining-reference-instances-a5-v0.2.json
```
```sh
node tools/adversarial.js <artifacts>
```
```sh
node tools/adversarial-workflows.js <artifacts> <NoteQuest@0f48b2b>/index.html
```

Supporting notes from the original issue #17 review are in `coordination/curriculum/harbor-review-evidence/issue17-v0.1/`:
- `initial-findings.md` (recorded before the v0.3 review was read);
- the coverage and measure parsers;
- the engine probe;
- the engine test log.

Scope reminder: no fixes implemented, no mastery requirement changed, no production source modified, Control Tower `main` not touched.
