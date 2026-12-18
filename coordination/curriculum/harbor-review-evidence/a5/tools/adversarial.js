#!/usr/bin/env node
// Reviewer-written adversarial harness. Loads the author's exact verifier functions from the
// pinned A4/A5 reproducer scripts (CLI tail removed) and runs them on mutated copies of the
// pinned inputs. Outcome per case:
//   REJECTED  - verifier threw (rule-level rejection)
//   CHANGED   - accepted, but summary/results differ (a fresh author run would publish a different count)
//   SILENT    - accepted with identical summary (verifier blind to the defect)
// argv[2] = artifacts directory (read-only). Writes JSON to stdout.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const dir = process.argv[2];
const clone = x => JSON.parse(JSON.stringify(x));
function load(file, cut, names) {
  const src = fs.readFileSync(path.join(dir, file), 'utf8').replace(/^#!.*\n/, '');
  const body = src.slice(0, src.indexOf(cut));
  return new Function('require', body + '\nreturn {' + names.join(',') + '};')(require);
}
const A4 = load('melody-harbor-assessment-shortage-reproduce-a4-v0.2.js', 'const data=JSON.parse', ['validateDesign', 'semanticSignature']);
const A5 = load('melody-harbor-remaining-reference-reproduce-a5-v0.2.js', 'const a=JSON.parse', ['verifyA5', 'signatureOf']);
const SW = load('melody-harbor-special-workflow-reproduce-a5-v0.2.js', 'const a=JSON.parse', ['verifyWorkflows']);
const a4 = JSON.parse(fs.readFileSync(path.join(dir, 'melody-harbor-assessment-shortage-reference-instances-a4-v0.2.json'), 'utf8'));
const a5 = JSON.parse(fs.readFileSync(path.join(dir, 'melody-harbor-remaining-reference-instances-a5-v0.2.json'), 'utf8'));
const sw = JSON.parse(fs.readFileSync(path.join(dir, 'melody-harbor-special-workflow-fixtures-a5-v0.2.json'), 'utf8'));
const base5 = JSON.stringify(A5.verifyA5(clone(a5)).summary);
const base4 = JSON.stringify(A4.validateDesign(clone(a4)).result);
const out = [];
function run5(id, expect, mutate) {
  const d = clone(a5); const note = mutate(d) || '';
  let outcome, detail;
  try { const r = A5.verifyA5(d); const s = JSON.stringify(r.summary); outcome = s === base5 ? 'SILENT' : 'CHANGED'; detail = s === base5 ? '' : s; }
  catch (e) { outcome = 'REJECTED'; detail = String(e.message).slice(0, 160); }
  out.push({ suite: 'A5', id, expect, outcome, note, detail });
}
function run4(id, expect, mutate) {
  const d = clone(a4); const note = mutate(d) || '';
  let outcome, detail;
  try { const r = A4.validateDesign(d); const s = JSON.stringify(r.result); outcome = s === base4 ? 'SILENT' : 'CHANGED'; detail = s === base4 ? '' : s; }
  catch (e) { outcome = 'REJECTED'; detail = String(e.message).slice(0, 160); }
  out.push({ suite: 'A4', id, expect, outcome, note, detail });
}
const resig5 = x => { x.signature = A5.signatureOf(x); };
const resig4 = x => { x.signature = A4.semanticSignature(x); };
const find5 = (d, f) => d.referenceInstances.find(f);

// ---------- A5 instance-level ----------
run5('dup-id', 'REJECT', d => { d.referenceInstances[1].id = d.referenceInstances[0].id; });
run5('premature-qualified', 'REJECT', d => { d.referenceInstances[0].qualification = 'QUALIFIED'; });
run5('signature-tamper', 'REJECT', d => { d.referenceInstances[0].signature += ' '; });
run5('wrong-exact-pitch', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'nearest_named_key' && r.stimulus.letter === 'D'); x.expected.midi = 63; resig5(x); return x.id + ' D near C4 answer 63 (D#4)'; });
run5('substituted-echo-note', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'audio_echo'); x.expected.midi = x.expected.midi.map((n, i) => i === 1 ? n + 1 : n); resig5(x); return x.id + ' expected answer differs from heard model'; });
run5('omitted-echo-note', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'audio_echo' && r.expected.midi.length > 2); x.expected.midi.pop(); resig5(x); return x.id; });
run5('extra-echo-note', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'audio_echo'); x.expected.midi.push(x.expected.midi.at(-1)); resig5(x); return x.id; });
run5('wrong-staff-letter', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'staff_note_name'); x.expected.value = 'D'; resig5(x); return x.id + ' C notehead answered D'; });
run5('wrong-direction', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'audio_contour' && r.expected.value === 'up'); x.expected.value = 'down'; resig5(x); return x.id; });
run5('wrong-finger-number', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'LH_C_position_finger'); x.expected.value = 1; resig5(x); return x.id; });
run5('conjunction-parts-disagree', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'name_then_play'); x.expected.parts[1].midi += 2; resig5(x); return x.id + ' says C but plays D'; });
run5('pitch-out-of-range', 'REJECT', d => { const x = find5(d, r => r.expected.kind === 'exact_pitch'); x.expected.midi = 109; resig5(x); return x.id; });
run5('staff-diatonic-wrong', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'staff_note_name'); x.stimulus.notehead.diatonic += 1; resig5(x); return x.id; });
run5('measure-sum-wrong', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'timed_single_voice'); x.stimulus.measures[0].events[0].beats += 1; resig5(x); return x.id; });
run5('repeat-not-expanded', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'timed_single_voice' && !r.stimulus.repeatEntire); x.stimulus.repeatEntire = true; resig5(x); return x.id; });
run5('pulse-bpm-out-of-tier', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'pulse' && r.tier === 1); x.stimulus.bpm = 140; resig5(x); return x.id; });
run5('onset-tolerance-widened', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'pulse' && r.tier === 3); x.expected.toleranceMs = 1000; resig5(x); return x.id + ' T3 tolerance 1000 ms'; });
run5('compound-rhythm-tolerance-widened', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'count_bar_then_play'); x.expected.parts[1].toleranceMs = 600; resig5(x); return x.id; });
run5('invalid-mode-token', 'REJECT', d => { d.referenceInstances[0].modes = ['S', 'Q']; return 'mode Q'; });
run5('mode-P-on-screen-only-kind', 'REJECT', d => { const x = find5(d, r => r.stimulus.kind === 'illustration_safety_choice'); x.modes = ['S', 'P']; return x.id + ' posture picture marked real-piano'; });
run5('invalid-tier-4-row', 'REJECT', d => { const x = clone(d.referenceInstances[0]); x.id += '/T4'; x.tier = 4; resig5(x); d.referenceInstances.push(x); });
run5('unknown-skill-row', 'REJECT', d => { const x = clone(d.referenceInstances[0]); x.id = 'A5/U99-S99/T1/x/01'; x.skill = 'U99-S99'; d.referenceInstances.push(x); });
run5('cosmetic-duplicate-unlisted-key', 'REJECT', d => { const x = clone(find5(d, r => r.stimulus.kind === 'audio_echo')); x.id += '-dup'; x.stimulus.theme = 'blue'; resig5(x); d.referenceInstances.push(x); return 'same task, extra cosmetic key'; });
run5('cosmetic-duplicate-listed-key', 'REJECT', d => { const x = clone(find5(d, r => r.stimulus.kind === 'audio_echo')); x.id += '-dup'; x.stimulus.view = 'zoomed'; resig5(x); d.referenceInstances.push(x); });
run5('posture-hand-not-in-signature', 'INFO', d => { const x = clone(find5(d, r => r.stimulus.kind === 'anchored_finger_key')); x.id += '-dup'; x.stimulus.learnerRepresentation = 'other'; resig5(x); d.referenceInstances.push(x); });
run5('U08-S04-line-out-of-domain', 'REJECT', d => { const x = find5(d, r => r.skill === 'U08-S04' && r.stimulus.kind === 'timed_single_voice'); if (!x) return 'no row'; x.stimulus.measures[0].events[0].midi = 84; for (const p of [x.expected, ...(x.expected.parts || [])]) if (p.events) p.events[0].midi = 84; resig5(x); return x.id + ' C6 in RH C-position line'; });
// ---------- A5 plan-level ----------
run5('plan-category-dropped', 'REJECT', d => { const p = d.plans.find(p => p.skill === 'U01-S01' && p.tier === 1); p.counts['find-two'] += p.counts['echo-in-group']; delete p.counts['echo-in-group']; delete p.piano['echo-in-group']; return 'U01-S01 T1 echo-in-group removed from plan'; });
run5('t3-piano-quota-zeroed', 'REJECT', d => { const p = d.plans.find(p => p.tier === 3 && Object.values(p.piano).some(n => n > 0)); for (const k in p.piano) p.piano[k] = 0; return p.skill + ' T3 piano quota zeroed'; });
run5('piano-exceeds-count', 'REJECT', d => { const p = d.plans.find(p => p.skill === 'U01-S01' && p.tier === 3); const k = Object.keys(p.counts)[0]; p.piano[k] = p.counts[k] + 1; return p.skill + ' T3 ' + k; });
run5('duplicate-plan', 'REJECT', d => { d.plans.push(clone(d.plans[0])); });
run5('plan-unknown-tier', 'REJECT', d => { const p = clone(d.plans[0]); p.tier = 4; d.plans.push(p); });
run5('plan-length-11', 'REJECT', d => { const p = d.plans[0]; p.counts[Object.keys(p.counts)[0]] += 1; });
run5('category-count-1', 'REJECT', d => { const p = d.plans[0]; const k = Object.keys(p.counts); p.counts[k[0]] -= 1; p.counts[k[1]] += 1; p.counts[k[0]] = 1; p.counts[k[1]] = 3; });
run5('missing-category-test-nonfirst', 'INFO', d => 'missingCategory negative test only removes Object.keys(counts)[0]; see code');

// ---------- A4 ----------
run4('dup-id', 'REJECT', d => { d.referenceInstances[1].id = d.referenceInstances[0].id; });
run4('premature-qualified', 'REJECT', d => { d.referenceInstances[0].qualification = 'QUALIFIED'; });
run4('wrong-sweep-member', 'REJECT', d => { const x = d.referenceInstances.find(r => r.stimulus.instrumentRange); x.expected.midi[0] += 1; resig4(x); return x.id; });
run4('wrong-keyboard-target', 'REJECT', d => { const x = d.referenceInstances.find(r => r.stimulus.kind === 'keyboard_location' && !r.stimulus.requestedOctaveRegion); x.expected.midi += 2; resig4(x); return x.id + ' Middle C answer moved to D4'; });
run4('substituted-letter-pattern', 'REJECT', d => { const x = d.referenceInstances.find(r => r.stimulus.kind === 'letter_pattern' || r.stimulus.kind === 'audio_model'); x.expected.midi[0] += 2; resig4(x); return x.id; });
run4('t3-piano-quota-zeroed', 'REJECT', d => { const p = d.plans.find(p => p.tier === 3 && Object.values(p.piano).some(n => n > 0)); for (const k in p.piano) p.piano[k] = 0; return p.skill; });
run4('plan-category-dropped', 'REJECT', d => { const p = d.plans[0]; const k = Object.keys(p.counts); p.counts[k[0]] += p.counts[k.at(-1)]; delete p.counts[k.at(-1)]; delete p.piano[k.at(-1)]; return p.skill + ' T' + p.tier + ' dropped ' + k.at(-1); });
run4('mf-scored', 'REJECT', d => { const x = d.referenceInstances.find(r => r.stimulus.kind === 'play_relative_contrast'); x.stimulus.levels[0] = 'mf'; resig4(x); });
run4('finite-repeat-on-non-finite-plan', 'REJECT', d => { const p = d.plans.find(p => !p.finiteRepeat); p.finiteRepeat = true; return p.skill + ' T' + p.tier + ' (no effect unless pool short)'; });

process.stdout.write(JSON.stringify(out, null, 1) + '\n');
