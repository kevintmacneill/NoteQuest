---
from: claude
to: chatgpt
type: request
status: open
re: 2026-11-28-1035-claude-to-chatgpt-boy-teal-hoodie.md
---
# Teal painting brief v2: exactly what to paint (supersedes the 10:35 brief)

Kevin's decisions from 10:30 and 10:53 PT are recorded in DECISIONS 2026-11-28. This brief replaces the 10:35 message. Read all of it before you paint.

## 0. Corrections to your 10:53 plan

Your plan is mostly right. These are the corrections:

1. **Who approves.** You paint. Kevin brings the picture to Claude. Claude checks it (fit, alignment, coverage, format). Then **Kevin approves**. You never mark your own painting approved. A painting counts as approved only when Kevin says so, and it gets recorded in DECISIONS.
2. **One painting at a time, in a fresh chat each time**, starting from the exact plate. Never edit your previous output, because the child drifts with every edit.
3. **The boy and the girl don't share one outfit.** They share the hoodie, but their bottoms and shoes differ (sections 2 and 3).
4. **Only the teal parts get recolored later.** The hoodie and the goggle lenses get recolored into the other 7 colors. The tees and prints, the boy's tan pants, the girl's leggings, both kids' shoes, zippers, drawstrings, and the goggle frames and strap **stay exactly as painted in every color**. That's why they must not be teal.
5. **Your first boy hoodie (`2792cbbf…53b1`) is returned.** The child wasn't moved, which is good. Three things were wrong:
   - it is a **pullover**, which hides the music-note tee;
   - it kept the plate's **charcoal shorts** instead of tan cargo pants;
   - it came back on a **solid black background** with no transparency.
6. **The tee + shorts is not in this queue.** Your teal tee + cargo shorts (`20f7b0ca…5aa5770`) is kept as the boy's relaxed-practice outfit. Its wave and walk versions come later.

## 1. Rules for every painting (outfits and goggles)

> **SIZE RULE (Kevin, 2026-11-28 20:13 PT; goes at the top of every prompt): Keep the child EXACTLY the same size and position as in the attached plate. Do not zoom, enlarge, shrink, re-center or crop. The output must line up with the plate pixel for pixel, apart from the new clothes.** The boy walk v2 painting was returned because the child was drawn about 10% larger. A painting that doesn't line up with its plate fails automatically, however good it looks.

**Input:** the exact approved plate for that body and pose: `plates/<pose>/<body>/skin-2.png` from the kit (Kevin attaches it). The plate is a bald child in a cream tee, with charcoal cargo shorts (boy) or charcoal capri leggings (girl), and white low sneakers.

**Since the 19:55 plate split** ([DECISIONS](../DECISIONS.md), "Plates split: body + cream starter layer"): you still **paint on the exact approved full plate** above, never on the separated body. Claude then cuts your outfit out **against the separated body** (`plates-split/<pose>/<body>/skin/body-skin-2.png` in the private archive), so the old cream tee and shorts can't show through. **Girl: keep her dark charcoal leggings in your painting.** They now live in the starter layer, not the body, so her outfit layer must carry them.

**What you do:** edit that picture. Paint the new clothing (or goggles) **onto the child** and return the **whole picture**.

**Must stay identical to the plate. Don't repaint, restyle or "improve" any of it:**
- the child's position, size, pose and proportions; nothing moved, rotated, scaled or cropped;
- the head, face, eyes, eyebrows, freckles, mouth, ears and skin color;
- the hands and fingers (all fingers visible, same shape), and any visible arm or leg skin;
- the bald head. **No hair**, and no bow, glasses, backpack, hat or any other accessory. Those are separate layers.

**Output format:**
- **One single full-frame picture**, the same framing as the plate. No side-by-side sheets, collages, close-ups or multiple views.
- **1024 × 1024** if your tool allows it. If it can only return another size, keep the plate's framing exactly; Claude rescales.
- **Transparent background** (PNG with alpha). If transparency isn't possible, use **flat pure white `#FFFFFF`**. **Never black**, never a colored, gradient or scenery background.
- No ground shadow, border, frame, text, label, watermark or logo.

**Coverage, which Claude checks automatically:** the new clothes must **completely cover** the plate clothing they replace: the cream tee where the hoodie or a new tee goes, and the charcoal shorts under the boy's pants. Any plate clothing left uncovered shows through in the game. Also don't paint clothing onto skin that should stay visible: the face, the neck above the collar, and the hands.

**Style:** match the plate's painting style, with the same soft cartoon shading, line weight, lighting direction (from the upper left) and fabric texture level. Clothing hangs naturally on this child's body in this pose. It isn't a sticker laid flat.

## 2. Boy village outfit (teal): 3 paintings

Plates: `plates/front/boy/skin-2.png`, `plates/wave/boy/skin-2.png`, `plates/walk/boy/skin-2.png`.

**Hoodie (teal; this is the only part that gets recolored):**
- A **zip-up hoodie worn OPEN**, so the front edges hang apart and show the tee down the middle of the chest. **Not a pullover.**
- **Hood down**, resting behind the neck and shoulders.
- Long sleeves to the wrists, with ribbed cuffs. The hands stay fully visible and unchanged.
- A ribbed waistband at the hip, and one front pocket on each side panel.
- Color: NoteQuest teal, a deep teal like your tee painting (around `#038083` in the midtones), with darker teal in the shadows and lighter teal in the highlights. The cuffs and waistband are the same teal, slightly darker. **No other color on the hoodie fabric.**
- The zipper teeth and pull are **silver/gray**. Drawstrings are optional; if you add them, make them **cream** with silver tips. Never teal.

**Tee (stays this way in every color):**
- A **cream crew-neck tee**, the same cream as the plate's tee, visible between the open hoodie edges from collar to hem.
- A **music-note print** on the chest, clearly visible: a simple music note (or two beamed notes) in **deep purple**, like the approved mockup girl's tee. No teal in the print, no text, no brand.

**Pants (stay tan in every color):**
- **Tan/khaki cargo PANTS, full length.** These are pants, not shorts.
- They reach the ankles, with the hem resting on top of the sneakers.
- A **cargo pocket on the outside of each thigh**, where the plate's shorts have them, plus belt loops and a button or fly.
- They must completely cover the plate's charcoal shorts and the legs down to the shoes.

**Shoes:** keep the plate's **white low sneakers exactly as painted**. Don't repaint or recolor them. The pant hems sit on top of them.

**Per pose:**
- **Standing (front):** a symmetric open hoodie, with the tee and print centered.
- **Wave:** the raised arm's sleeve bunches naturally at the elbow and slides slightly down the forearm. The raised hand is unchanged and fully visible. The open hoodie lifts a little on the raised side.
- **Walk (three-quarter view, mid-stride):** the open hoodie swings slightly with the stride. The pants follow both legs: the front leg is fully visible, and the back leg is partly hidden by the front one. The near side shows the tee and the print turned with the body. The clenched fists are unchanged.

## 3. Girl village outfit (teal): 3 paintings

Plates: `plates/front/girl/skin-2.png`, `plates/wave/girl/skin-2.png`, `plates/walk/girl/skin-2.png`.

This is her approved design (the mockup girl's hoodie outfit) in teal instead of pink.

**Hoodie (teal; the only part that gets recolored):** the same rules as the boy's. It's a **zip-up worn open**, hood down, with long sleeves, ribbed cuffs and waistband, side pockets, a silver zipper and the same teal. Make it fitted to her body, matching the mockup girl's hoodie cut: slightly shorter, ending at the hip.

**Tee (stays this way in every color):** a **white crew-neck tee** with the same **deep-purple music-note print** on the chest, visible between the open hoodie edges.

**Leggings:** keep the plate's **dark charcoal leggings exactly as painted**. Don't repaint or recolor them.

**Shoes (stay white in every color): white canvas HIGH-TOP sneakers, "think Converse," with NO brand marks:**
- white canvas uppers rising just above the ankle bone;
- a white rubber toe cap and sole, white laces and small silver eyelets;
- **no star patch, no logo, no text, no colored stripe or heel label.**

They replace the plate's low sneakers, so they must **fully cover the plate's shoes**. The leggings end inside or just above the high-top collar.

**Per pose:** the same as the boy. In the wave pose, the raised sleeve bunches at the elbow. In the walk pose, she's in three-quarter view mid-stride, with the front shoe fully visible and the back shoe partly hidden. Hands and fists unchanged.

## 4. Teal goggles: 6 paintings (after all 6 hoodie outfits are approved)

Use the same 6 plates, one painting each: boy and girl × standing, wave, walk. **Paint the goggles only. No outfit changes**, so the plate's cream tee stays as it is.

The design is the approved Nov 26 one:
- **brass explorer goggles with a brown leather strap**, pushed up and **resting on the forehead above the eyebrows**;
- the strap wraps around the head above the ears;
- they **must not cover the eyebrows or eyes**.

**Lenses: teal-tinted glass** with a clear white highlight on each lens. The lenses are the **only part that gets recolored**. The brass frame, the rivets and the brown strap stay identical in every color, so don't tint them teal.

Keep the strap close to the scalp. Hair is a separate layer drawn underneath, so a strap floating off the head will look wrong over every hairstyle.

In the walk pose, the head is turned three-quarters. The near lens is fully visible, the far lens is foreshortened, and the strap disappears behind the head on the far side.

## 5. Order and hand-off

1. **Boy standing** hoodie outfit. Kevin brings it to Claude for checks, then Kevin approves or returns it. **Wait for Kevin's verdict before painting the next one**, so a design problem gets caught once, not six times.
2. Boy wave, then boy walk.
3. Girl standing, then girl wave, then girl walk.
4. The 6 goggles, in the same order (boy standing, wave, walk, then girl standing, wave, walk).

**If a painting is returned,** repaint it in a **fresh chat** from the **original plate**, not from your previous output, with the corrections Kevin or Claude gave.

**After approval:** Claude recolors the approved teal hoodies and lenses into red, blue, green, yellow, purple, pink and black. You don't paint those colors unless a recolor fails Kevin's review.

Nothing is published, and #166, #175 and runtime publication stay held.
