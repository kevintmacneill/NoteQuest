#!/usr/bin/env node
// Reviewer-written adversarial probes of the author's A5 special-workflow predicates.
// Exposes the author's own inner score()/review()/nextDue()/worldGate() by hoisting
// (a return statement is inserted at the top of verifyWorkflows; no logic is changed).
// argv[2] = artifacts dir, argv[3] = pinned NoteQuest index.html (for song cross-check).
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const dir = process.argv[2];
let src = fs.readFileSync(path.join(dir, 'melody-harbor-special-workflow-reproduce-a5-v0.2.js'), 'utf8').replace(/^#!.*\n/, '');
src = src.slice(0, src.indexOf('const a=JSON.parse'));
src = src.replace('function verifyWorkflows(d){', 'function verifyWorkflows(d){if(d.__expose)return {score,review,nextDue,worldGate};');
const { verifyWorkflows } = new Function('require', src + '\nreturn {verifyWorkflows};')(require);
const fx = JSON.parse(fs.readFileSync(path.join(dir, 'melody-harbor-special-workflow-fixtures-a5-v0.2.json'), 'utf8'));
const d = JSON.parse(JSON.stringify(fx.workflows)); d.__expose = true;
const { score, review, nextDue, worldGate } = verifyWorkflows(d);
const B = d.constraints.syntheticBeatMs;
const out = { songs: {}, recital: [], review: [], coverage: {} };
const perfect = song => song.events.map(e => ({ id: e.id, midi: e.midi, ms: e.startBeat * B, confident: true }));
const opt = { completeObservation: true, syntheticDynamicsPass: true };
const brief = r => ({ status: r.status, correct: r.correct, substitutions: r.substitutions, extras: r.extras, omissions: r.omissions, denominator: r.denominator });

// 1. Cross-check fixture songs against pinned SONGS catalogue.
const html = fs.readFileSync(process.argv[3], 'utf8');
const PC = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
for (const id of ['hcb', 'mary', 'ode']) {
  const m = new RegExp("\\{id:'" + id + "'[^}]*notes:'([^']+)'").exec(html);
  let t = 0; const ev = m[1].split(' ').map(tok => { const [n, b] = tok.split(':'); const midi = 12 * (+n.slice(-1) + 1) + PC[n[0]]; const e = { midi, startBeat: t, beats: +b }; t += +b; return e; });
  const f = d.songs[id].events.map(e => ({ midi: e.midi, startBeat: e.startBeat, beats: e.beats ?? e.durationBeats }));
  out.songs[id] = { pinnedEvents: ev.length, fixtureEvents: f.length, identical: JSON.stringify(ev) === JSON.stringify(f) };
}
out.songs['hcb-black'] = { fixtureEvents: d.songs['hcb-black'].events.length, inPinnedCatalogue: /\{id:'hcb-black'/.test(html) };

// 2. Recital alignment probes.
for (const [id, song] of Object.entries(d.songs)) {
  const ob = perfect(song), N = ob.length;
  const row = (probe, events, note) => out.recital.push({ song: id, N, probe, note, ...brief(score(song, events, opt)) });
  for (const k of [0.95, 1.05, 1.10]) row('tempo x' + k, ob.map(x => ({ ...x, ms: x.ms * k })), 'whole performance uniformly ' + (k < 1 ? 'faster' : 'slower') + ' than synthetic grid');
  row('constant +120 ms (uncompensated latency)', ob.map(x => ({ ...x, ms: x.ms + 120 })), 'every note 120 ms after grid');
  row('one wrong pitch on time', ob.map((x, i) => (i === 3 ? { ...x, midi: x.midi + 2 } : x)), 'substitution');
  row('one wrong pitch 109 ms late', ob.map((x, i) => (i === 3 ? { ...x, midi: x.midi + 2, ms: x.ms + 109 } : x)), '');
  row('one wrong pitch 111 ms late', ob.map((x, i) => (i === 3 ? { ...x, midi: x.midi + 2, ms: x.ms + 111 } : x)), '');
  row('one correct pitch 111 ms late', ob.map((x, i) => (i === 3 ? { ...x, ms: x.ms + 111 } : x)), 'rhythm error only');
  row('one correct pitch 111 ms early', ob.map((x, i) => (i === 3 ? { ...x, ms: x.ms - 111 } : x)), 'rhythm error only');
  row('one skipped note', ob.filter((_, i) => i !== 3), 'omission');
}

// 3. Review / retention probes using the author's U12-S04 spec.
const skill = 'U12-S04', spec = d.reviews[skill];
const base = { profile: 'SYNTHETIC', version: 'DESIGN_FIXTURE', highWater: 1, consumed: [], coverage: [], mastery: Object.fromEntries(spec.requiredSources.map(s => [s, [1, null, null]])) };
const mk = (id, day, srcs = spec.windows[0], tier = 3) => ({ id, kind: 'formal_review', tier, day, profile: base.profile, version: base.version, items: srcs.flatMap(s => [1, 2].map(n => ({ id: `${id}/${s}/${n}`, source: s, profile: base.profile, firstCorrect: true, eligible: true, sourceTier: tier, sourceEvidenceModeValid: true }))) });
const r1 = review(spec, mk('R1', 3), base);
const replayNewId = review(spec, { ...mk('R1', 3), id: 'R1-copy' }, r1.state);
out.review.push({ probe: 'same item evidence resubmitted under new round id', status: replayNewId.status, coverage: replayNewId.coverage.length, due: replayNewId.due.length, note: 'replay keyed only on caller-supplied round id; item ids not consumed globally' });
const sameItems = mk('R2', 6); sameItems.items = mk('R1', 6).items;
const r2 = review(spec, sameItems, r1.state);
out.review.push({ probe: 'round R2 reuses R1 item ids', status: r2.status, due: r2.due.map(x => x.slot + '@' + x.day).slice(0, 2), note: 'item-level replay not detected' });
// Forward clock: d1 on real day 1, then device clock jumped forward within one sitting.
let st = base; const seq = [];
for (const [id, day] of [['F1', 3], ['F2', 6]]) { const q = review(spec, mk(id, day), st); seq.push({ id, claimedDay: day, status: q.status, due: q.due.map(x => x.source + ':d' + (x.slot + 1) + '@' + x.day).slice(0, 1) }); st = q.state; }
out.review.push({ probe: 'device clock moved forward (real elapsed time ~minutes)', steps: seq, finalMasteryExample: st.mastery[spec.windows[0][0]], note: 'high-water blocks rollback only; forward jumps award d2/d3 in one sitting' });
const lowConf = mk('L1', 3); lowConf.items[0].firstCorrect = null;
out.review.push({ probe: 'technical failure (firstCorrect=null)', status: review(spec, lowConf, base).status, note: 'no unscored/technical-failure path inside review(); must be filtered upstream' });
out.review.push({ probe: 'nextDue days 1,2,3,6', d2_on_day2: nextDue([1, null, null], 2), d2_on_day3: nextDue([1, null, null], 3), d3_on_day6_given_d2_3: nextDue([1, 3, null], 6), d3_on_day5: nextDue([1, 3, null], 5) });
out.review.push({ probe: 'worldGate ignores placement flag and posture', placementOnly: worldGate({ placement: true }), allTrue: worldGate({ coverageComplete: true, designatedReadinessPassed: true, reviewTier: 1, recitalTier: 1, runtimeCapabilityQualified: true }) });
// Coverage structure.
for (const [k, s] of Object.entries(d.reviews)) {
  const flat = s.windows.flat(); const uniq = [...new Set(flat)];
  out.coverage[k] = { windows: s.windows.length, slots: flat.length, distinctInWindows: uniq.length, required: s.requiredSources.length, allRequiredCovered: s.requiredSources.every(x => uniq.includes(x)), extrasOutsideRequired: uniq.filter(x => !s.requiredSources.includes(x)), repeatedInWindows: flat.filter((x, i) => flat.indexOf(x) !== i), posture: s.requiredSources.filter(x => x.startsWith('U02')), recitalOrReview: s.requiredSources.filter(x => ['U03-S05', 'U06-S04', 'U08-S05', 'U12-S06', 'U05-S04', 'U12-S04'].includes(x)) };
}
process.stdout.write(JSON.stringify(out, null, 1) + '\n');
