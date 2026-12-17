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
| `plate_landmarks_v1.json` | hand-calibrated ear boxes on the six skin plates |

Output folders must not already exist. Evidence packages contain crops of avatar art: keep them out of this repository.

```bash
python3 -I tools/hair-qa/hq_run.py --matrix NoteQuest_Hair_QA_Matrix_v1.json --out /tmp/hq/run
```
```bash
python3 -I tools/hair-qa/hq_fixtures.py --out /tmp/hq/fx
```
Requires numpy, scipy, scikit-image, pillow; the browser step needs Node + Playwright.
