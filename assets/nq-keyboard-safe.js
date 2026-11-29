/* Keyboard-safe typing (Kevin 2026-11-28): when a phone or tablet's on-screen keyboard opens,
   it must not hide what the player needs: the box they are typing in and the button they press
   next (Continue, Go to the village, Done, Save, Load this save).

   - Android / Chrome: the viewport meta asks for `interactive-widget=resizes-content`, so the
     page itself shrinks above the keyboard and centred layouts stay centred in what's visible.
   - iPhone / iPad Safari: the keyboard slides over the page instead. This script watches the
     visual viewport and, while a text field has focus,
       * publishes the keyboard's height and the visible area as CSS variables
         (--nq-kb, --nq-vv-top, --nq-vv-h) and the classes `nq-kb-open` / `nq-kb-tight` on <html>,
         so pop-ups re-centre above the keyboard and the page gets room to scroll;
       * scrolls the page so the field and its next button are both in view (or, if they can't
         both fit, at least the field).
   No-ops where there is no on-screen keyboard. */
(function () {
  'use strict';
  var doc = document, root = doc.documentElement, vv = window.visualViewport;
  var TEXT = 'input:not([type]),input[type="text"],input[type="search"],input[type="email"],' +
    'input[type="number"],input[type="tel"],input[type="url"],input[type="password"],textarea,[contenteditable="true"]';
  var focused = null, pending = 0, settle = 0;
  // Android-style keyboards (interactive-widget=resizes-content) show up as the page getting
  // shorter than its height with no keyboard. That baseline is remembered per page width (so a
  // rotation while typing has one) and is never lowered while a keyboard may still be up: focus
  // can leave a field (a screen change) before the keyboard has gone away (ChatGPT #201).
  // Only touch devices count: resizing a desktop window is never a keyboard.
  var touch = (navigator.maxTouchPoints || 0) > 0 ||
    !!(window.matchMedia && window.matchMedia('(any-pointer: coarse)').matches);
  var resting = {};               // page width -> page height with no keyboard
  var awaitingRecovery = false;   // focus left while an Android-style keyboard was up
  function restingHeight() {
    var w = window.innerWidth;
    if (resting[w]) return resting[w];
    // Rotated while typing: the new width is the old height, so the new resting height is the old width.
    for (var k in resting) if (Math.abs(resting[k] - w) <= Math.max(24, w * 0.04)) return Number(k);
    return 0;                     // unknown: no Android-style evidence
  }
  function rememberResting() {
    var w = window.innerWidth, h = window.innerHeight, known = resting[w];
    if (awaitingRecovery) {
      if (!known || h >= known - 80) awaitingRecovery = false; else return;   // still shrunk: keep the baseline
    }
    resting[w] = h;
  }
  rememberResting();

  function keyboardHeight() {
    if (!vv) return 0;
    return Math.max(0, Math.round(window.innerHeight - vv.height - vv.offsetTop));
  }
  function visibleBox() {
    return vv ? { top: vv.offsetTop, bottom: vv.offsetTop + vv.height, height: vv.height }
      : { top: 0, bottom: window.innerHeight, height: window.innerHeight };
  }
  // The button the player presses after typing: the first button after the field in its form or pop-up.
  function nextButton(field) {
    var scope = field.closest('.ovc, form, .nq-onboard-card, #codeArea') || field.parentElement;
    if (!scope) return null;
    // In a form, the button that matters is the one that submits it (Continue, Go to the village);
    // picture or option buttons between the field and it are kept in view along the way when they fit.
    var form = field.form || field.closest('form');
    var submit = form && form.querySelector('[type="submit"]');
    if (submit && (field.compareDocumentPosition(submit) & Node.DOCUMENT_POSITION_FOLLOWING)) return submit;
    var buttons = scope.querySelectorAll('button, [type="submit"]');
    for (var i = 0; i < buttons.length; i++) {
      if (field.compareDocumentPosition(buttons[i]) & Node.DOCUMENT_POSITION_FOLLOWING) return buttons[i];
    }
    return null;
  }
  function reveal(field) {
    if (!field.isConnected) return;
    var box = visibleBox(), margin = 10;
    var top = box.top + margin, bottom = box.bottom - margin;
    var a = field.getBoundingClientRect();
    var next = nextButton(field), b = next ? next.getBoundingClientRect() : a;
    // getBoundingClientRect is relative to the layout viewport; the visual viewport may be offset.
    var lo = Math.min(a.top, b.top), hi = Math.max(a.bottom, b.bottom);
    if (hi - lo > bottom - top) { lo = a.top; hi = a.bottom; }   // both can't fit: keep the field itself
    var dy = 0;
    if (hi > bottom) dy = hi - bottom;
    if (lo - dy < top) dy = lo - top;
    if (Math.abs(dy) < 2) return;
    // Pop-ups are fixed and sized to the visible area by CSS; when even that is too short, scroll
    // inside the pop-up. Everything else scrolls the page.
    var overlay = field.closest('.ov');
    if (overlay) overlay.scrollTop += dy; else window.scrollBy(0, dy);
  }
  // A field can disappear without a focusout (a pop-up removed, a screen re-rendered with
  // innerHTML): forget it as soon as it is detached or no longer the focused element, so the
  // keyboard classes, padding and pop-up sizing never outlive it (ChatGPT review of #179).
  function stillFocused() {
    if (focused && (!focused.isConnected || doc.activeElement !== focused)) focused = null;
    return focused;
  }
  function update() {
    pending = 0;
    var had = focused;
    stillFocused();
    var androidUp = touch && restingHeight() - window.innerHeight > 80;
    // The field vanished without a focusout while an Android-style keyboard was up: same as leaving it.
    if (had && !focused && androidUp) awaitingRecovery = true;
    if (!focused) rememberResting();
    var kb = focused ? keyboardHeight() : 0, box = visibleBox();
    // iPhone-style: the visible area shrank over the page (ignoring pinch-zoom, which also shrinks it).
    var open = kb > 80 && (!vv || !vv.scale || Math.abs(vv.scale - 1) < 0.05);
    // A keyboard is really up: iPhone-style, or Android-style (page shorter than its resting height).
    var keyboardUp = !!focused && (open || androidUp);
    root.style.setProperty('--nq-kb', (open ? kb : 0) + 'px');
    root.style.setProperty('--nq-vv-top', (open ? box.top : 0) + 'px');
    root.style.setProperty('--nq-vv-h', (open ? box.height : window.innerHeight) + 'px');
    root.classList.toggle('nq-kb-open', open);
    // A short visible area while typing (keyboard up, or Android's shrunken page): drop decoration.
    // Only with a keyboard actually up: a short window with no on-screen keyboard keeps its
    // headings and layout when a field is focused.
    root.classList.toggle('nq-kb-tight', keyboardUp && box.height < 520);
    if (focused) reveal(focused);
  }
  function schedule() {
    if (!pending) pending = requestAnimationFrame(update);
    // Keyboards animate in; check again once they have settled.
    clearTimeout(settle);
    settle = setTimeout(update, 350);
  }
  doc.addEventListener('focusin', function (event) {
    var target = event.target;
    if (target && target.matches && target.matches(TEXT)) { focused = target; schedule(); }
  });
  doc.addEventListener('focusout', function (event) {
    if (event.target === focused) {
      // Leaving a field with an Android-style keyboard still up: don't take the shrunken page as
      // the new resting height until it has grown back.
      if (touch && restingHeight() - window.innerHeight > 80) awaitingRecovery = true;
      focused = null; schedule();
    }
  });
  // iOS moves the visual viewport (offsetTop) as well as resizing it: follow both.
  if (vv) { vv.addEventListener('resize', schedule); vv.addEventListener('scroll', schedule); }
  // Removal of the focused field (or its pop-up) without focusout: re-check on DOM changes.
  if (window.MutationObserver) new MutationObserver(function () { if (focused && !stillFocused()) schedule(); })
    .observe(doc.documentElement, { childList: true, subtree: true });
  window.addEventListener('resize', schedule);
  window.NoteQuestKeyboardSafe = { update: update, nextButton: nextButton };
})();
