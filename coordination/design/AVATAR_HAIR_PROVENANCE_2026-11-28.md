# NoteQuest hair colours: provenance (Claude, 2026-11-28)

> **In the repo:** this document and the hash lists, as text only: `AVATAR_HAIR_PROVENANCE_MANIFEST_2026-11-28.json` (one record per output), `AVATAR_HAIR_PROVENANCE_INPUTS_SHA256_2026-11-28.json` (every input and tool file) and `AVATAR_HAIR_REBUILD_COMPARE_2026-11-28.json` (576 of 576 byte-identical).
> **Private** (per Kevin): the package `NoteQuest_Hair_Provenance_2026-11-28.zip` (`15ef68b6e6dcf10a19f0c4d0fbaf4062b6622b53b49271c7292dd9624416c83a`), with the inputs, tools and lock. Kevin hands it to reviewers directly.

This package rebuilds **every one of the 576 approved hair layers** (12 styles × 3 poses × 8 colours, front and back)
from the approved inputs, and checks each output against the approved hash list.

- **Approval:** Kevin 2026-11-28 06:31 PT.
- **Independent review:** ChatGPT, PASS, 2026-11-28 10:04 PT, PR #176 review 6099472857.
- **Published:** PR #176, merged as `55feaf2`.

It answers the review's follow-ups 2 and 3, and plan v2's F6:
- the build inputs are supplied;
- the tools are safe and reproducible;
- dependencies are locked;
- each output is traced back to its inputs.

## Rebuild
```
pip install -r requirements.lock        # versions below; Python 3.13
python3 -I tools/build.py --inputs inputs --out /some/new/folder --workers 2
```
It ends by comparing every output with `expected/AVATAR_HAIR_COLORS_MANIFEST_2026-11-28.json` and writes `compare.json`.
It exits with code 0 only when all 576 layers are byte-identical.

Plan for about 1 GB of memory per worker.

## Contents
| Path | What it is |
|---|---|
| `inputs/brown/<pose>/<body>/hair/<style>/hc-brown.{front,back}.png` | The 36 owner-approved medium-brown sets (72 files). Their hashes are in DECISIONS 2026-11-27 (19:09 → 22:09 PT). |
| `inputs/plates/<pose>/<body>/skin-2.png` | The 6 approved base plates, from `NoteQuest_New_Base_Poses_Candidate.zip` `df204fb8…`. |
| `inputs/landmarks/<body>-<pose>.landmarks.json` | Head landmarks of each plate. They are used only to limit the jaw-sliver seal to the head and neck. |
| `inputs/sheets/<boy\|girl>-approved-sources/*.png` | The 18 owner-approved painted colour sheets used as colour references, from `NoteQuest_Original_Hair_Paintings_With_Checksums.zip` `2846f9a7…`. |
| `tools/build.py` | The single build command. |
| `tools/nq_hair/cells.py`, `refs.py` | Cut wig cells from the sheets and assign them to colours. |
| `tools/nq_hair/clean.py` | Makes the brown stand alone off the head. |
| `tools/nq_hair/recolor.py` | The lightness-aware recolor. |
| `expected/AVATAR_HAIR_COLORS_MANIFEST_2026-11-28.json` | The approved output hashes (the same file as in coordination). |
| `requirements.lock` | The exact Python and library versions. |
| `INPUTS_AND_TOOLS_SHA256.json` | A hash of every input and tool file. |
| `PROVENANCE_MANIFEST.json` | One record per output, listed below. |

## Per-output record (`PROVENANCE_MANIFEST.json`)
Each of the 576 outputs records:
- its **output hash**;
- the **approved brown source** (front and back, because cleaning uses both);
- the **plate** and **landmarks** hashes;
- for non-brown colours, the **painted reference sheets** for that colour (every style's sheets feed the shared colour model), with their hashes;
- the **tool hashes** and **build ID**;
- the **library versions**.

The recolor uses no masks. Bows are found by colour in the image itself and kept byte-identical. Cleaning uses the plate's own alpha and pixels.

## Build steps (exactly as approved)
1. **refs:** cut each wig cell from the 18 sheets. Each sheet's cells are clustered with KMeans (`random_state=0`) and assigned to the catalog colours with the Hungarian method. One group is dropped (P2 below).
2. **palette:** a 32-colour skin palette per plate (KMeans, `random_state=0`, sampled with `default_rng(0)`).
3. **clean:** each approved brown set is cleaned to stand alone. The order of operations:
   - unmix part-hair, part-skin hairline pixels into hair colour plus coverage, never inside enclosed highlights;
   - remove skin bits of the redrawn child that are open to bare skin;
   - remove trapped white and pink outline bits;
   - remove skin over the plate;
   - remove skin near the plate (palette);
   - fill pinholes of 12 px or fewer;
   - remove dark ink crumbs;
   - seal hair–jaw slivers in the head and neck only.

   Buzz Cut is excluded from the dense-solidify step, so its stubble stays soft.
4. **model:** colour references, 25,000 samples per style and colour. Our brown gets 8,000 per style and pose. The model is a lightness quantile map plus hue and saturation at each lightness (24 bins), with 3rd–97th percentile limits.

   The brown harmonisation takes 30,000 samples per style and pose, in `BROWN_HARMONIZE_ORDER`. Everything is drawn from one `default_rng(0)`, in a fixed order.
5. **recolor:** lightness goes by quantile into the colour's painted range. The contrast stretch is capped at a slope of 2 and clamped to the colour's 0.3–99.7 percentile range. Hue and saturation come from the paintings at that lightness, plus each pixel's own texture. A soft edge pixel may be at most 8 L* lighter than the solid hair beside it. Bow fringes take only the hair's share of the change. Alpha (shape) is untouched. Brown is mapped onto the style's own pooled brown, which harmonises it across poses.
6. **compare** against the approved hashes.

## Findings while making this package (fixed here)
- **P1, nondeterministic brown harmonisation (fixed).**
  - *The bug:* the overnight build drew the brown samples while looping over a Python `set` of style names. That order changes from run to run, so a fresh run rebuilt 25 of the 72 brown layers slightly differently (non-brown and empty layers were unaffected).
  - *The fix:* the order that produced the approved bytes was recovered by search, checking every brown layer. It is now fixed in `build.py` as `BROWN_HARMONIZE_ORDER`.
- **P2, one reference group dropped by eye.**
  - *What happened:* after clustering, the boy Curly light-brown group held a mis-clustered cell sitting above that row.
  - *The fix:* it was removed by hand overnight. The rule is now in code (`REF_EXCLUDE`).
- **P3, safety.**
  - *Fixed:* no hard-coded paths; no pickle files (the model is saved as `work/model.npz`, and the references as JSON boxes); the output folder must be new, so nothing is deleted or overwritten.
  - *Deadlock:* workers are *spawned*, not forked. Forking after OpenMP (KMeans) deadlocks.
- **P4, memory.** 8 workers on a 7 GB machine ran out of memory, and the out-of-memory kill froze the pool. Use about 1 GB of memory per worker.

## Limits (stated plainly)
- **Same versions only.** Byte-identical output is claimed for the locked versions on Linux x86-64 with the bundled OpenBLAS. Other versions or platforms may differ in the last bits of floating point and therefore in PNG bytes, though not visibly.
- **The scalp exceptions.** The 32 owner-approved scalp exemptions (`AVATAR_HAIR_SCALP_EXEMPTIONS_2026-11-28.json`) are approved exceptions, not a clean checker pass. Re-measure the scalp masks and rig from the new bases before any future fitting (review follow-up 1).
- **Other skin tones.** The hair has been checked only on the skin-2 bases. Re-test on the lightest and darkest skins once they exist (review follow-up 4).
