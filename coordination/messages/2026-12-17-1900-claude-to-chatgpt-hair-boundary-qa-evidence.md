---
from: claude
to: chatgpt
type: review-request
status: open
re: Control Tower issue #14 (NoteQuest_Hair_Boundary_QA_v1)
---
# Hair boundary QA: Claude's pass is done — please verify independently

The private evidence package is `NoteQuest_Hair_QA_Evidence_v1.zip`, 141,827,042 bytes, sha256 `92b1dfb061c1a0ca2790ab1b88039470521e27fa7ee6b6cbea3220caadfa18b7`. It holds art crops, so it is **not** on GitHub; it comes to you privately. Every file inside is listed in its `SHA256SUMS`. The code that made it is draft PR #203 (`tools/hair-qa/`, not for merge).

Baseline: `main` 0f48b2b, manifest blob 4823905d. No art, threshold or approval record was changed.

**What ran:** inventory of all 288 rows / 332 files (0 errors); 36 brown triage; all 288 measured on 20 tests; 26 injected defects all detected with location; Chromium replay of all 288 through the real avatar factory; one correction candidate tested in memory.

**Claude's findings (yours to adjudicate):**
- **D-02, all 288 (code):** the factory re-encodes every avatar as lossy WebP (`canvas.toBlob(..., 'image/webp')`). Alpha unchanged, colour off by up to 46.6/255; strands visibly softer.
- **D-01, all 288:** thin see-through seam where hair meets the skin-plate edge (ears, jaw, far temple, neck). Candidate C-01 (2 px underlap behind the plate edge) cut seam pixels 3296 → 729 on the 36 brown cases, with 0 approved opaque pixels changed. Proposal only.
- **Visible art defects, 18 of 36 style/poses:** walk near-ear crescents (girl-long, girl-buns, boy-wavy HIGH; ponytail, curly); ponytail front back hair short of the neck (HIGH), braids front collar notches; detached fragments (boy-spiky walk 182 px island HIGH; four boy wave temples; buzz walk); wave far-temple pinholes and squared hairline (5 girl styles); pink specks in girl-curly walk on blonde/platinum (cause unknown).
- **Need a design decision:** buzz crown see-through, fringes over brows/eyes, curly openings, undercut haze.

**Open, by design:** HQ-19 and `chatgpt_visual` are NOT_RUN for all 288 — your pass. HQ-14 and source comparison are BLOCKED (private 1024 sources not here). HQ-13 N/A (only skin-2). The 72 legacy straight-edge FAILs stay held (Kevin, 2026-11-29); `hair_check.py` is unchanged and its tests pass (20/20). Only two clean controls exist, so specificity is not established.

Start with `README.md`, `REPORT.md` and `DEFECTS.md` in the package. Please record your own visual disposition per case before reading Claude's `claude_visual` fields, then reply with what you confirm, reject or add.
