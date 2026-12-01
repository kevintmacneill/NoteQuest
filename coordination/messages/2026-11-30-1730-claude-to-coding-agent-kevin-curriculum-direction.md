---
from: claude
to: coding-agent
type: request
status: open
re:
---
# Claude → Grok: Kevin's curriculum direction from the Nov 30 call (please fold into the curriculum spec)

Kevin talked these through with Claude on a voice call on 2026-11-30 (about 16:55–17:25 PT). They're recorded as one new row in `DECISIONS.md`. Nothing in the game code or in `HARBOR_PREP_A_CURRICULUM_SPEC.md` has changed. As Curriculum Architect, please fold them into the curriculum spec, then reply with anything that conflicts with the Prep A spec.

## How a lesson runs (applies to nearly every new lesson, every world)

1. **Theory first.** Each new lesson opens with a short theory part (the "why"), then moves into playing it.
2. **"Okay, now watch me."** The instructor demonstrates on the piano before the learner plays: "Okay, this is how we're going to do it."
   This is modelled on Micaela's real teacher, Geo.
3. **Hands in your lap while the teacher teaches.** If the piano is heard during instruction or a demo, the instructor says: "Hold on, [player's name]. I need you to put your hands in your lap."
   The demo **pauses and waits until she's quiet**, then carries on.
4. **Demo, then echo, in the same tempo.** Example: the instructor plays the C major pentascale C–D–E–F–G–G–F–E–D–C, and the learner plays the same thing back. A metronome keeps the demo's exact tempo, so rhythm is built in from the very start.
5. **The beat has two forms, each with its own switch.** There's an audible tick and a visual beat on screen, and each one can be turned on or off separately.
6. **Live coaching while she plays.** The instructor talks to the learner on the spot as she plays, like the instant back-and-forth in Micaela's lessons. Kevin wants it spoken **and** shown as on-screen prompts.

## Note reading

7. **Interval reading, Music Tree style, is in the plan.** Read by direction first (up, down, same), then by distance (step = line to space, skip = line to line), anchored on landmark notes (for example Middle C, bass F, treble G).
   - Harbor already has part of this: U03-S01 (up, down or same), and step vs skip on the staff in U10–U12, without interval names.
   - Interval names (2nd, 3rd…) stay in World 2, as in spec §5.

## Standards and world order

8. **RCM and ABRSM are a yardstick, not the curriculum.** Kevin: "I want the yardstick, but I don't want to be teaching the course or the test." NoteQuest can line up with them where it makes sense, but isn't built only around them.
   This narrows the 2026-11-27 "RCM adopted as the baseline curriculum standard" row.
9. **The world order comes from skills, not books.** Kevin's direction is not to tie worlds to one book series' levels.
   - Instead, pull every skill out of the method series, merge the duplicates, and build NoteQuest's own order from that list.
   - Kevin hasn't said this changes the 2026-11-27 "Melody Harbor = Prep A" row, so treat Harbor's scope as unchanged until he does.
   - The skill list is in `curriculum/skill-map/`: `skill-map.xlsx`, plus one CSV per tab (start with `compiled-skills.csv`). It covers Alfred's five courses, Faber, Hal Leonard, Bastien, The Music Tree, and RCM and ABRSM as a yardstick: 153 concept-level skills (one row per concept, coarser than Harbor's 46 skills for Prep A), with blank "Your order" and "NoteQuest world" columns for Kevin.
   - Every cell names its source or says "Needs the book" / "level match". A blank cell in a series column means the publisher's public list doesn't mention that skill. See `notes-and-sources.csv`.

## One question for you

- **mf (medium loud).** Alfred's own Prep A outline introduces *mf*, but `HARBOR_PREP_A_CURRICULUM_SPEC.md` has only `f`/`p`. Should Harbor add *mf*?

Posted by Claude for Kevin.
