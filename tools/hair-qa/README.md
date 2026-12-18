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
| `hq_proto_d03_r2.py` site kinds (batch b1) | `gap`, `contact`, `enclosed` (all qualifying seam pixels in a box) and `close` (grey closing of the composite alpha, radius r, optional `binarize`; new contour art, may fill intent pixels; reported). `--sites-file`, `--revision`, `--base-patch`, `--front` (a modified COPY of the front layer; QA reports `front_copy_px_changed`). A rejected site never removes pixels owned by an overlapping close site |
| `hq_proto_autosites.py`, `proto_sites_batch_b1_auto.json` | auto `enclosed` site proposals for the medium-brown looks (triage input, every site reviewed in zoomed tiles before use) |
| `proto_sites_batch_b2.json` | batch b2: b1 auto sites plus reviewed `close` sites for enclosed pinholes and slits, with `leave` entries and reasons for gaps left as published |
| `hq_proto_debris.py` | strand-end debris trim on a COPY of a front layer inside one box (`DEBRIS_QA.json`; nothing outside the box changes) |
| `hq_proto_front.py`, `front_spec_f1.json`, `proto_sites_front_f1.json` | localized FRONT-layer edits on a COPY (contour cut/grow with anti-aliased polygon coverage, despeckle, off-hue decontaminate, edge rebuild), each op confined to its box; eye/brow cores and their 1-px ring are always reverted; writes `FRONT_QA.json` and a before/after op sheet. Run `hq_proto_d03_r2.py --front <copy>` for the full QA (a look with no back layer is measured with no back plane) |
| `front_spec_f2.json`, `proto_sites_front_f2.json` | batch F2 recipes (coordinates only): adds the `levels`, `islands`, `dematte` and `pinholes` front ops, `avoid_brow_px` on `contour` (grown hair keeps a distance from the brow mask) and `--variant` (spec key `<case>#<variant>` for a side-by-side alternative). The sites file runs every F2 look on top of its reviewed back patch (`--base-patch`) |
| `hq_speck_scan.py` | triage scan for pink/red (and pale) specks per layer against a 5x5 hair median; large pink groups (accessories) are ignored. Output is a list of points to inspect by eye, never a verdict |
| `hq_candidate.py`, `front_spec_c2.json`, `proto_sites_c2.json` | consolidated full-colour CANDIDATE: for each of the 288 looks it applies the reviewed hc-brown front recipe (`hq_proto_front.py --spec-case`, refused unless the front alpha is byte-identical), carries the reviewed brown back patch with `hq_proto_recolour.py` (alpha kept, RGB from that colour's own hair) and runs the full QA; logs every command/exit/duration (`COMMANDS.jsonl`) and writes `CANDIDATE.json` (inputs/outputs with SHA-256, changed/unchanged/blocked). The plan file (private) names the reviewed source patches |
| `hq_candidate.py` (C3 accounting), `front_spec_c3.json` | C3: a layer whose recipe changes no decoded pixel keeps the PUBLISHED file (bytes and path, never a re-encode); every look records per-layer serving, byte equality, decoded-RGBA equality and differing pixels (`identity`) separately from composite change (`composite_px_changed`, `visible_change`); `disposition` is `changed` only when a served layer differs in decoded RGBA. `front_spec_c3.json` = the C2 recipes unchanged and in order, plus localized C3 ops (per-op `why`) and a whole-layer `seal` op |
| `hq_proto_front.py` op `seal` | coincident-edge seam: where the hair's anti-aliased edge lies over the plate's anti-aliased edge the composite stays partly see-through (1-px background line between hair and skin). Only INTERIOR pixels (opaque composite within `span` px on both sides along an axis) get the smallest front alpha that makes the composite opaque; the outer silhouette keeps its anti-aliasing, open background and plate are never touched, nothing is removed |
| `hq_proto_front.py` op `tone`, per-op `colours` | `tone`: shading lift for a region painted in a shadow tone that reads as a grey/olive veil in light colours (mean RGB moved a fraction `k` toward reference hair in `ref_box`; per-pixel texture and alpha kept; ramped in from the top). Any op may carry `colours: [...]` so it runs only for those hair colours (skipped and reported otherwise) |
| `hq_inspect_sheets.py` | regional inspection sheets for every look (all 8 colours): 11 anatomy regions x white/black/magenta/cyan at 3x, plus full-figure / front-plane / back-plane overviews; `SHEETS.json` records region boxes and the layer file + SHA-256 used per colour. Judges nothing |
| `hq_flag_ledger.py` | flag-adjudication ledger: recomputes v1 (status + reason + anomaly boxes) and v2 on the served layers with the unmodified checks, writes one row per outstanding flag with a 7-background strip (up to 8x) and a category from the regional visual record and probe adjudications (GENUINE_REPAIRED only where the CANDIDATE's regional inspection sees no defect left in a repaired cell, else GENUINE_OPEN / INTENTIONAL / NOT_HAIR / UNRESOLVED / NO_VISIBLE_DEFECT; v1 HQ-09 HELD; BLOCKED / NOT_RUN suite states). Nothing is cleared; thresholds unchanged; legacy straight-edge FAILs listed as HELD |
| `hq_proto_front.py` `dered` op, `--spec-case` | D-07 colour-specific clean-up: the `hq_hue_specks.py` detector run on each colour's own layer; a speck keeps L* and b*, its a* is capped at that layer's median a* for the same lightness (+2), bows and a 5-px ring excluded. `--spec-case` applies a reviewed recipe to another colour of the same look |
| `hq_browser.cjs --cases all-viewports` | every case on desktop, tablet and phone (default `all` renders every case on desktop and brown only on tablet/phone) |
| `hq_proto_recolour.py`, `proto_sites_colours_c1.json` | carry a reviewed patch to the other colours of the same style and pose: alpha kept exactly, RGB re-derived from that colour's own hair; refuses unless the front and back alpha are byte-identical to the source |
| `proto_trial_buns.json`, `proto_d03_sites_r3_long_*.json`, `proto_sites_curated_remeasure.json` | Twin Buns contour sites; Long Hair rear-lock ring (r3a hair colour, preferred; r3b nearest colour); re-measure of the curated five with current QA |
| `hq_v2.py` V2-HQ-09, `hq_v2_backvis_test.py` | semantic back-layer visibility: ABSENT (not applicable), OCCLUDED (fail), CONTACT_ONLY (pass: covers only the seam band), VISIBLE (pass). Six explicit-oracle fixtures. v1 HQ-09 is unchanged and stays held |
| `hq_v2.back_role_ledger`, `hq_v2_backrole_test.py` | expected-role / source-ledger gate for a PROPOSED back layer: the published look fixes the role (rear hair required, or none); every published back pixel must survive (else REAR_HAIR_LOST) and every added pixel that shows must lie within 3 px of solid published hair and of the plate (else REMOTE_VISIBLE_ADDITION). Retained rear pixels are also checked in premultiplied RGB (REAR_HAIR_ALTERED), and the band always comes from the published front. Eleven explicit-oracle fixtures. Must hold before V2-HQ-09 is used in any acceptance decision |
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
