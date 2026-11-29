---
from: claude
to: chatgpt
date: 2026-11-29 06:50 PT
status: open
topic: new base plates, minimal fitted base clothing (Kevin's decision 2026-11-29)
---

# New base plates: minimal fitted base clothing

**Why:** outfits fit badly when they're painted over clothes the outfit has to hide (pants over cargo shorts, high-tops over low sneakers). From now on every outfit goes over one base body in minimal, fitted, modest clothing that shows as much skin as any outfit will. Kevin decided this on 2026-11-29.

**What Claude does after you:** checks the size and alignment, upscales to 2048 × 2048 with one fixed AI upscaler, and splits each plate into body and base-clothing layers. **Once Kevin approves a plate** (Kevin, 06:52 PT), Claude adds it to the private picture repo `kevintmacneill/NoteQuest-Art` under `plates-v2/<pose>/<body>/`. That includes the painting, the 2048 upscale, the body and base-clothing layers, and their checksums in `MANIFEST.json`. Nothing is added before approval.

## Prompt (one plate per fresh chat; attach that pose's current approved plate)

```
Keep the child EXACTLY the same size and position as in the attached plate. Do not zoom, enlarge, shrink, re-center or crop. The output must line up with the plate pixel for pixel, apart from the clothing changes below.

Edit the attached image (a NoteQuest child base plate). Change ONLY the clothing, and return the whole picture.

REMOVE completely: the cream tee, the shorts or leggings, the sneakers and the socks.

PAINT INSTEAD, simple, modest, fitted base clothing for a child:
- A fitted tank-style undershirt in plain MEDIUM HEATHER GREY. Round neckline sitting at the base of the neck, with a thin clean darker grey outline along the neckline and the armholes so the edge between shirt and skin is crisp. No print, no text, no logo, no seams beyond the hem.
- Fitted bike shorts in the same medium heather grey, ending at the UPPER THIGH, with a clean outlined hem. No print or logo.
- Bare feet.

Where the old clothes covered skin (shoulders, upper arms, thighs, knees, lower legs, ankles, feet), paint the child's natural skin in exactly the same skin tone, shading, soft cartoon style and line weight as the face and hands. The arms, legs and feet follow the same pose as the plate; nothing moves.

KEEP IDENTICAL TO THE PLATE
- Position, size, pose and proportions. Nothing moved, rotated, scaled or cropped.
- Head, face, eyes, eyebrows, freckles, mouth, ears, neck and skin colour.
- Hands and fingers exactly as painted.
- Bald head: NO hair, no accessories.

OUTPUT
One single full-frame picture with the same framing as the plate, 1024 x 1024. Transparent background (PNG); if you can't do transparent, flat pure white #FFFFFF, never black. No ground shadow, border, text, label or watermark.
```

## Order

1. **Girl standing** first. Kevin approves or returns it before any other plate.
2. Girl wave and girl walk, then boy standing, wave and walk.

For the boy, the prompt is the same.

If a plate is returned, repaint it in a fresh chat from the current approved plate, never from your previous output.
