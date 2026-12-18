#!/usr/bin/env node
// Independent answer oracle for A5 reference designs (reviewer-written; not author code).
// Recomputes each expected answer from the public stimulus where the kind is deterministic,
// and reports mismatches and kinds left unchecked. Read-only: argv[2] = A5 JSON path.
'use strict';
const fs = require('node:fs');
const data = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const PC = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
const LET = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
const isWhite = n => [0, 2, 4, 5, 7, 9, 11].includes(((n % 12) + 12) % 12);
const WHITE = Array.from({ length: 88 }, (_, i) => 21 + i).filter(isWhite);
const letter = n => LET[n % 12];
const dia = (staff, n) => WHITE.indexOf(n) - WHITE.indexOf(staff === 'bass' ? 43 : 64);
const nameToMidi = s => { const m = /^([A-G])(-?\d)$/.exec(s); return m ? 12 * (+m[2] + 1) + PC[m[1]] : NaN; };
const range = (lo, hi) => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
const whiteSteps = (a, b) => WHITE.indexOf(b) - WHITE.indexOf(a);
const FINGERS = ['thumb', 'index', 'middle', 'ring', 'little'];
const GLYPH = { whole: 4, dotted_half: 3, half: 2, quarter: 1 };
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const sameDir = (got, want) => got === want || (want === 'repeat' && ['same', 'repeat'].includes(got));
const sameSet = (a, b) => a.length === b.length && new Set(a).size === a.length && a.every(x => b.includes(x));
const blackGroup = n => { const p = n % 12; return [1, 3].includes(p) ? 2 : [6, 8, 10].includes(p) ? 3 : 0; };
const cls = (a, b, staff) => { const d = Math.abs(WHITE.indexOf(b) - WHITE.indexOf(a)); return d === 0 ? 'repeat' : d === 1 ? 'step' : 'skip'; };
const dir = (a, b) => (b > a ? 'up' : b < a ? 'down' : 'repeat');

// Returns true (pass), false (mismatch) or null (kind not independently checkable here).
function check(s, e, x) {
  const pair = s.pair;
  switch (s.kind) {
    case 'keyboard_group_find': {
      const want = range(s.region[0], s.region[1]).filter(n => blackGroup(n) === s.groupSize);
      return ['membership', 'unordered_distinct_set'].includes(e.kind) && sameSet(e.midi, want);
    }
    case 'keyboard_group_place': return null; // request vocabulary is free text
    case 'group_position': return e.midi === s.group[s.position - 1];
    case 'group_audio_echo': case 'audio_echo': case 'audio_group_echo': case 'black_group_dot_path':
    case 'letter_pattern': case 'spoken_letters':
      if (s.kind === 'black_group_dot_path' && !eq(s.positions.map(i => s.anchorGroup[i]), s.notes)) return false;
      return e.kind === 'ordered_pitch' && eq(e.midi, s.notes);
    case 'finger_pattern': {
      const mapped = s.fingerNumbers.map(f => (s.hand === 'RH' ? s.anchor[f - 1] : s.anchor[5 - f]));
      return eq(mapped, s.notes) && eq(e.midi, s.notes);
    }
    case 'audio_pair_relative': {
      const hi = pair[1] > pair[0] ? 1 : 0; const want = s.request === 'higher' ? hi : 1 - hi;
      return pair[0] !== pair[1] && e.index === want;
    }
    case 'audio_pair_classify_then_play': {
      const hi = pair[1] > pair[0] ? 1 : 0; const want = s.request === 'higher' ? hi : 1 - hi;
      return e.parts[0].index === want && e.parts[1].midi === pair[want];
    }
    case 'relative_pitch_production': return e.relation === (s.request === 'higher' ? '>' : '<') && e.anchor === s.anchor;
    case 'direction_from_pair': return e.value === (pair[1] < pair[0] ? 'left' : 'right');
    case 'direction_classify_then_reproduce': return e.parts[0].value === (pair[1] < pair[0] ? 'left' : 'right') && e.parts[1].midi === pair[1];
    case 'keyboard_side_find': return e.strictSide === s.request && e.anchor === s.reference && e.feature === s.feature;
    case 'ordered_side': return eq(e.order, s.order) && e.anchor === s.anchor;
    case 'audio_contour': return sameDir(e.value, dir(pair[0], pair[1]));
    case 'audio_contour_classify_echo': return sameDir(e.parts[0].value, dir(pair[0], pair[1])) && eq(e.parts[1].midi, pair);
    case 'contour_from_anchor': return e.direction === s.request && e.anchor === s.anchor;
    case 'anchored_finger_key': {
      const want = s.hand === 'RH' ? s.anchorKeys[s.number - 1] : s.anchorKeys[5 - s.number];
      return e.midi === want;
    }
    case 'hand_touch': return e.hand === s.hand && e.finger === FINGERS[s.number - 1];
    case 'finger_number': return e.value === FINGERS.indexOf(s.highlightedFinger) + 1;
    case 'two_hand_touch': return e.regions.length === 2 && e.regions.every(r => r.finger === FINGERS[s.number - 1]);
    case 'nearest_named_key': {
      const c = range(21, 108).filter(n => n % 12 === PC[s.letter]);
      const best = Math.min(...c.map(n => Math.abs(n - s.anchor)));
      const want = c.filter(n => Math.abs(n - s.anchor) === best);
      return want.length === 1 && e.midi === want[0];
    }
    case 'key_name': case 'key_letter': return e.value === letter(s.highlightedKey);
    case 'find_pitch_class': return sameSet(e.midi, range(s.range[0], s.range[1]).filter(n => n % 12 === PC[s.letter]));
    case 'all_letter_sweep': {
      const all = range(s.range[0], s.range[1]).filter(n => n % 12 === PC[s.letter]);
      if (s.order === 'ascending') return eq(e.midi, all);
      if (s.order === 'descending') return eq(e.midi, all.slice().reverse());
      return sameSet(e.midi, all) ? null : false; // other orders: set checked, order convention unverified
    }
    case 'alphabet_next': return e.value === 'ABCDEFG'[('ABCDEFG'.indexOf(s.letter) + 1) % 7];
    case 'alphabet_previous': return e.value === 'ABCDEFG'[('ABCDEFG'.indexOf(s.letter) + 6) % 7];
    case 'alphabet_sequence': return eq(e.letters, range(0, s.length - 1).map(i => 'ABCDEFG'[(('ABCDEFG'.indexOf(s.start) + i * s.direction) % 7 + 7) % 7]));
    case 'letter_step_skip_repeat': {
      const d = Math.abs('ABCDEFG'.indexOf(s.to) - 'ABCDEFG'.indexOf(s.from)); const dd = Math.min(d, 7 - d);
      return e.value === (dd === 0 ? 'repeat' : dd === 1 ? 'step' : 'skip');
    }
    case 'anchored_white_key_sequence': {
      const want = range(0, s.notes.length - 1).map(i => WHITE[WHITE.indexOf(s.anchorMidi) + i * s.direction]);
      return eq(want, s.notes) && eq(e.midi, s.notes) && letter(s.anchorMidi) === s.start;
    }
    case 'classify_then_play_white_keys': {
      const up = range(1, 2).map(i => WHITE[WHITE.indexOf(s.anchorMidi) + i]).find(n => letter(n) === s.targetLetter);
      if (up === undefined) return null;
      return e.parts[1].midi === up && e.parts[0].value === cls(s.anchorMidi, up);
    }
    case 'LH_middle_C_key': return e.midi === nameToMidi(s.note);
    case 'LH_finger_mapping': return e.value === 1 + whiteSteps(nameToMidi(s.note), s.anchor);
    case 'LH_finger_map_then_key': return e.parts[0].value === 1 + whiteSteps(nameToMidi(s.note), s.anchor) && e.parts[1].midi === nameToMidi(s.note);
    case 'LH_C_position_finger': return e.value === 5 - whiteSteps(s.anchor, nameToMidi(s.note));
    case 'LH_C_position_anchored_play': return e.midi === WHITE[WHITE.indexOf(s.anchor) + 5 - s.number];
    case 'duration_symbol_beats': return e.value === GLYPH[s.glyph];
    case 'beats_to_symbol': return GLYPH[e.value] === s.beats;
    case 'compare_note_values': {
      const b = s.glyphs.map(g => GLYPH[g]); const want = s.request === 'longer' ? b.indexOf(Math.max(...b)) : b.indexOf(Math.min(...b));
      return b[0] !== b[1] && e.index === want;
    }
    case 'count_bar': return e.value === s.glyphs.reduce((n, g) => n + GLYPH[g], 0);
    case 'choose_meter': return e.value === s.glyphs.reduce((n, g) => n + GLYPH[g], 0);
    case 'duration_compare': { const want = s.request === 'longer' ? s.beats.indexOf(Math.max(...s.beats)) : s.beats.indexOf(Math.min(...s.beats)); return s.beats[0] !== s.beats[1] && e.index === want; }
    case 'staff_note_name': case 'grand_note_name': case 'staff_landmark_read': case 'grand_landmark_target': {
      const n = s.notehead || s.target; return n.diatonic === dia(n.staff, n.midi) && e.value === letter(n.midi);
    }
    case 'place_staff_note': return e.diatonic === dia(e.staff, e.midi) && letter(e.midi) === s.requestedLetter && e.staff === s.staff;
    case 'staff_direction': case 'grand_direction': { const [a, b] = s.noteheads; return [a, b].every(n => n.diatonic === dia(n.staff, n.midi)) && e.value === dir(a.midi, b.midi); }
    case 'staff_step_skip': case 'grand_step_skip': { const [a, b] = s.noteheads; return e.value === cls(a.midi, b.midi); }
    case 'grand_intended_hand': return e.value === (s.notehead.staff === 'bass' ? 'LH' : 'RH');
    case 'middle_C_staff_location': return e.midi === 60 && e.staff === s.staff && e.diatonic === dia(s.staff, 60);
    case 'grand_C_relationship': return null;
    case 'name_then_play': case 'grand_name_then_play': case 'landmark_name_then_play': case 'grand_landmark_then_play':
      return e.parts[0].value === letter(s.notehead.midi) && e.parts[1].midi === s.notehead.midi;
    case 'place_then_play': return letter(e.parts[0].midi) === s.requestedLetter && e.parts[1].midi === e.parts[0].midi;
    case 'staff_direction_then_play': case 'grand_direction_then_play': { const [a, b] = s.noteheads; return e.parts[0].value === dir(a.midi, b.midi) && eq(e.parts[1].midi, [a.midi, b.midi]); }
    case 'staff_step_skip_then_play': case 'grand_step_skip_then_play': { const [a, b] = s.noteheads; return e.parts[0].value === cls(a.midi, b.midi) && eq(e.parts[1].midi, [a.midi, b.midi]); }
    case 'pulse': {
      const n = s.audibleBeats + s.silentBeats; return eq(e.beats, range(0, n - 1)) || null;
    }
    default: return null;
  }
}

const res = { checked: 0, pass: 0, mismatch: [], unchecked: {}, uncheckedRows: 0 };
for (const x of data.referenceInstances) {
  let r;
  try { r = check(x.stimulus, x.expected, x); } catch (err) { r = false; }
  if (r === null) { res.unchecked[x.stimulus.kind] = (res.unchecked[x.stimulus.kind] || 0) + 1; res.uncheckedRows++; continue; }
  res.checked++;
  if (r) res.pass++; else res.mismatch.push({ id: x.id, stimulus: x.stimulus, expected: x.expected });
}
process.stdout.write(JSON.stringify({ rows: data.referenceInstances.length, checked: res.checked, pass: res.pass, mismatches: res.mismatch.length, uncheckedRows: res.uncheckedRows, uncheckedKinds: res.unchecked, mismatchDetail: res.mismatch }, null, 1) + '\n');
process.exitCode = res.mismatch.length ? 2 : 0;
