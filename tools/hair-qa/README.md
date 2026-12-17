# tools/hair-qa — hair boundary QA suite

Automated triage for the 288 published hairstyle combinations (12 styles × 3 poses × 8 colours, skin-2, cream outfit), written for the Hair Boundary QA v1 contract (Control Tower issue #14). Read-only on `assets/`; it never changes art, thresholds or approval records. Results are triage for visual review, not approval.

`tools/avatar-art/hair_check.py` (the existing checker) is not touched; this suite sits beside it.

| Script | Does |
|---|---|
| `hq_run.py` | inventory + hashes, frozen plate-only masks, composites in runtime order, per-region measurements, HQ-00…HQ-19 statuses, panels and contact sheets |
| `hq_fixtures.py` | injects known defects (ear leak, offset, halo, brow/eye cover, neck seam, blur, matte, island, rear loss, order swap, bad files, pose fallback, recolour shift) and checks each is detected with location; clean controls must stay clean |
| `hq_browser.cjs`, `hq_browser_compare.py` | replays every case through the real runtime factory in Chromium (desktop/tablet/phone) and compares with the offline composite |
| `hq_proposal_underlap.py` | correction candidate C-01, applied in memory only, with before/after numbers |
| `hq_recolor_invariant.py`, `hq_hue_specks.py` | supplementary colour checks |
| `hq_legacy.py` | straight-edge proxy using the legacy checker's settings (proxy only) |
| `hq_finalize.py`, `hq_package.py` | merge results with a reviewer record and build a hashed evidence package |
| `hq_c01_diagnose.py`, `hq_c01_cases.py` | C-01 regression attribution against a reference render (registration shift, alpha contamination, silhouette split, background energy) |
| `hq_v2.py`, `hq_v2_controls.py`, `hq_v2_held.py` | v2 boundary attribution and edge fuzz beside v1; explicit-oracle controls; fixed-coordinate crop sheets for HELD cases |
| `hq_proto_d03.py` | D-03 near-ear correction PROTOTYPE: builds a local hair patch as a new back layer in an output folder (never in `assets/`), with before/after QA and comparison sheets; `--site` wires it into a private copy of the site for the browser compositor |
| `hq_proto_d03_r2.py`, `proto_d03_sites_r2.json` | D-03 walk prototypes r2: per-case repair sites (gap or contact seam) chosen by inspection, masks derived per site from that look's own art; patches never form the outline; anatomical crops centred on visible hair/skin junctions (hairline, eyebrows, temples, ear, jaw, chin, neck, nape, collar) |
| `plate_landmarks_v1.json` | hand-calibrated ear boxes on the six skin plates |

v2 is fail-safe triage. A v2 PASS under a threshold is thresholded triage, never intent clearance: it does not clear a v1 flag, approve a case or say a shape is intended (`clears_v1` is always false). A v1 FAIL with a v2 PASS is HELD until a person adjudicates it.

Output folders must not already exist. Evidence packages contain crops of avatar art: keep them out of this repository.

```bash
python3 -I tools/hair-qa/hq_run.py --matrix NoteQuest_Hair_QA_Matrix_v1.json --out /tmp/hq/run
```
```bash
python3 -I tools/hair-qa/hq_fixtures.py --out /tmp/hq/fx
```
Requires numpy, scipy, scikit-image, pillow; the browser step needs Node + Playwright.
