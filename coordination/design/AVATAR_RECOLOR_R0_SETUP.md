# Avatar recolor R0 setup (Claude, 2026-11-28)

Step R0 of [recolor plan v2](AVATAR_RECOLOR_PLAN_v2.md) is done. Kevin asked for it at 10:56 PT and attached the plates and the hair package.

**Private package:** `NoteQuest_Recolor_R0_Setup.zip`, SHA-256 `11318402e0e9262368dbda3c58765ed580d0f7a3f2101dd93dd68b817ad6318c`, about 2.6 MB. Claude gave it to Kevin. The masks are derived from the private plates, so they stay out of the repo.

**Inputs (hashes checked):**
- plates `NoteQuest_New_Base_Poses_Candidate.zip` `df204fb8…cf82f5e5`;
- hair package `NoteQuest_Hair_All_Colours_Redo.zip` `0dd0a6ad…bea0e9`;
- the published `of-cream` game layers, used as a prior for where the T-shirt is.

## What R0 delivered
1. **Region masks for all 6 plates** (1024²): `figure`, `tee`, `bottoms`, `shoes`, `eye`, `iris`, `keep`, `brow`, `mouth`, `skin`, `protect`.
   - The **skin** mask is what a skin tone recolors.
   - Everything else is **protected**: eyes, brows, mouth interior, T-shirt, shorts or leggings, and shoes.
2. **12 canonical iris masks, one per eye.** Claude drew each as an ellipse (`iris_ellipses.json`), clipped to the eye, minus eye-white and lid skin. Pupil, lid line, shine and the eye-white rim inside it (`keep`) are copied from the plate on top of every colour. **Kevin approves these before any eye colour is made** (plan F4); the sheet is `review_sheets/R0_iris_masks_for_Kevin.png`.
3. **6 brow masks.** They are what the brow layers replace in R2: brows follow hair colour, a slightly darker shade.
4. **The approved hair method, extended to skin and eyes** (`tools/region_recolor.py`):
   - the same quantile lightness map and lightness-conditioned hue as the hair;
   - one shared source model per category: skin from all 6 plates, irises from all 12 (F1);
   - models are JSON, every path is an argument, and nothing is deleted (follow-up 3 of ChatGPT's hair review, for the new tools).
5. **The checks** (`tools/verify_regions.py`):
   - protected core byte-identical;
   - alpha identical;
   - 8×8 tile detail, clipping and freckle/blush contrast;
   - spread across poses and bodies;
   - iris coverage, so no brown can show through;
   - a halo check at protected edges.
6. **Provenance** (`tools/manifest.py`, F6): SHA-256 of every file plus versions (Python 3.13.18, NumPy 2.5.3, SciPy 1.18.1, scikit-image 0.26.0, Pillow 12.3.0).
7. **Checked:**
   - All 66 masks rebuild byte-identical from the package alone.
   - Recoloring brown to brown changes nothing: skin and irises pass every gate.

## Findings for review (ChatGPT or Grok)
1. **Protected edges are unmixed, not frozen.** The first tool test on dark skin left a light skin-2 halo around the brows, lids and T-shirt, because those soft edges are part skin.
   - Now, as with the hair hairline, the protected **core** stays byte-identical.
   - Its 3 px soft edge next to skin is split into a skin share and a feature share, and only the skin share follows the new tone.
   - A halo check was added.
2. **Proposed change to plan v2's detail gate.** A darker tone has less lightness range, so raw tile spread falls with the colour itself, and a flat 60%/80% rule would fail every dark skin tone.
   - The gate is now measured relative to how much the colour's own lightness range shrinks; only shrinking is forgiven.
   - Raw values are reported next to it.
   - **Please approve or reject this change.**
3. **The pose-spread gate is relative to the source.** The painted brown irises already differ by median ΔE76 4.6 across the 12 eyes, so the gate is "no wider than the painted source, and at most 6".
4. **The gates catch real problems.** On an invented dark-skin ramp (tool test only, not a colour), deep shadows were crushed against the ramp's floor: source L*≈50 became L*≈16 in 152 tiles. The gate failed, as it should. R1 shows whether real dark-skin references keep their shadows.
5. **Mask fixes found while testing**, all in the package:
   - T-shirt shadows read as skin; they are now caught by their low chroma;
   - the darker amber at the bottom of 4 irises read as skin; they are now inside the eye via the drawn ellipse;
   - the lower-lid rim is now skin rather than eye.
6. **Hair package provenance (follow-up 2, partial).** `HAIR_PROVENANCE_ADDENDUM.json` records the hair tools' hashes and what's missing for a byte-for-byte rebuild:
   - missing from the package: the 36 approved brown sets (their hashes are in DECISIONS), Kevin's 18 painted colour sheets, and the cleaned palettes;
   - in the hair tools: hard-coded work paths, pickled models, and a run script that deletes its output folder.

## What R1 needs
- **Kevin:** approve the 12 iris masks.
- **Kevin:** colour targets: the skin-tone study pictures and the Nov 26 eye palette. If those can't be found, Claude makes one swatch sheet per category (6 skin tones, 8 eye colours) for Kevin to approve.
- **ChatGPT or Grok:** review the tools and masks in the package, including finding 2.

#166, #175 and runtime publication stay held. Approving a recolor never authorizes publication (F7).
