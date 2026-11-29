"""Keyboard-safe typing regression (Kevin 2026-11-28: "make sure that when the keyboard comes up
it does not block parts of the screen that are needed"; extended per ChatGPT's review of #179).
Run: python tests/browser/keyboard_safe_test.py

A desktop browser has no on-screen keyboard, so both phone behaviours are simulated:
  * android: the page shrinks above the keyboard (viewport meta interactive-widget=resizes-content),
    simulated by shrinking the viewport;
  * ios: the keyboard covers the bottom of the page and only window.visualViewport shrinks (and may
    be scrolled: offsetTop > 0), simulated with a stand-in visualViewport.
The real flow with the published avatar art is driven end to end: new player name (Boy under one
keyboard, Girl under the other), Continue, the Avatar Builder's Done, the kitten name, then the
grown-up area (hold to open), Rename and Paste save code / Load this save. For every field the
field and the button pressed next must be fully inside the visible area while the keyboard is up,
and when it goes down (or the focused pop-up is removed) every keyboard class, padding and size
variable is reset.
"""
import asyncio, functools, http.server, os, threading
from playwright.async_api import async_playwright, expect
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SERVER = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{SERVER.server_address[1]}/'

FAKE_VISUAL_VIEWPORT = """(() => {
  const events = new EventTarget(); let keyboard = 0, offset = 0;
  const viewport = {
    get width() { return innerWidth; }, get height() { return innerHeight - keyboard - offset; },
    get offsetTop() { return offset; }, get offsetLeft() { return 0; }, get pageTop() { return scrollY + offset; },
    get pageLeft() { return scrollX; }, get scale() { return 1; },
    addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events)
  };
  Object.defineProperty(window, 'visualViewport', { get: () => viewport, configurable: true });
  window.__nqKeyboard = (height, top = 0) => { keyboard = height; offset = top;
    events.dispatchEvent(new Event('resize')); events.dispatchEvent(new Event('scroll')); };
})();"""

VISIBLE = """([field, button, top, bottomGap]) => {
  const bottom = innerHeight - bottomGap, f = document.querySelector(field), b = document.querySelector(button);
  if (!f || !b) return { ok: false, missing: !f ? field : button };
  const fr = f.getBoundingClientRect(), br = b.getBoundingClientRect();
  const inside = r => r.top >= top - 0.5 && r.bottom <= bottom + 0.5 && r.width > 0 && r.height > 0;
  return { ok: inside(fr) && inside(br), field: [Math.round(fr.top), Math.round(fr.bottom)],
           button: [Math.round(br.top), Math.round(br.bottom)], visible: [top, bottom] };
}"""

RESET = """() => {
  const root = document.documentElement, cs = getComputedStyle(root);
  return { open: root.classList.contains('nq-kb-open'), tight: root.classList.contains('nq-kb-tight'),
           kb: cs.getPropertyValue('--nq-kb').trim(), pad: getComputedStyle(document.body).paddingBottom };
}"""


class Keyboard:
    def __init__(self, page, mode, size, offset=0):
        self.page, self.mode, self.size, self.offset = page, mode, size, offset
        self.height = round(size[1] * (0.5 if size[1] < 500 else 0.42))   # landscape keyboards take more

    async def up(self):
        if self.mode == 'ios':
            await self.page.evaluate(f'window.__nqKeyboard({self.height}, {self.offset})')
        else:
            await self.page.set_viewport_size({'width': self.size[0], 'height': self.size[1] - self.height})
        await self.page.wait_for_timeout(450)

    async def down(self):
        if self.mode == 'ios':
            await self.page.evaluate('window.__nqKeyboard(0, 0)')
        else:
            await self.page.set_viewport_size({'width': self.size[0], 'height': self.size[1]})
        await self.page.wait_for_timeout(450)

    async def check(self, field, button, label):
        page = self.page
        await page.locator(field).focus()
        await self.up()
        top, gap = (self.offset, self.height) if self.mode == 'ios' else (0, 0)
        result = await page.evaluate(VISIBLE, [field, button, top, gap])
        assert result['ok'], f'{self.mode} {self.size} offset {self.offset} {label}: hidden by the keyboard {result}'
        if self.mode == 'ios':
            assert (await page.evaluate(RESET))['open'], label
        await page.locator(field).blur()
        await self.down()
        await self.assert_reset(label + ' (keyboard down)')
        print(f'ok  {self.mode:7} {self.size[0]}x{self.size[1]} off{self.offset:<3} {label}')

    async def assert_reset(self, label):
        state = await self.page.evaluate(RESET)
        assert not state['open'] and not state['tight'] and state['kb'] in ('', '0px') and state['pad'] == '0px', (label, state)


async def flow(browser, mode, size, body, offset=0):
    ctx = await browser.new_context(viewport={'width': size[0], 'height': size[1]}, has_touch=True)
    if mode == 'ios':
        await ctx.add_init_script(FAKE_VISUAL_VIEWPORT)
    page = await ctx.new_page(); errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    kb = Keyboard(page, mode, size, offset)
    button = lambda name: page.get_by_role('button', name=name, exact=True)
    await page.goto(BASE + 'index.html')
    await button('Tap to Play').click()
    await button('New player').click()
    # 1. New player name (published avatar art: Boy/Girl radios between the field and Continue)
    await kb.check('#pname', '#mk', 'new player name + Continue')
    await page.locator('#pname').fill('Kiki')
    await page.get_by_role('radio', name=body).check()
    await page.locator('#mk').click()
    # 2. Avatar Builder: no typing; Done must be reachable on screen
    await expect(button('Done')).to_be_enabled(timeout=15000)
    done = await page.evaluate("(() => { const r = document.querySelector('.nq-avatar-actions .nqh-main, .nq-avatar-actions button:last-child').getBoundingClientRect(); return r.bottom <= innerHeight && r.top >= 0; })()")
    assert done, f'{mode} {size}: builder Done off screen'
    await button('Done').click()
    # 3. Kitten name
    await page.locator('#companion-name').wait_for()
    # A focused field on a short screen with no keyboard up keeps the normal layout (heading shown).
    await page.locator('#companion-name').focus(); await page.wait_for_timeout(450)
    assert await page.get_by_role('heading', name='Meet your kitten').is_visible(), f'{mode} {size}: heading hidden with no keyboard'
    await kb.assert_reset('focused field, no keyboard')
    await page.locator('#companion-name').blur()
    await kb.check('#companion-name', '.nq-onboard-card [type="submit"]', 'kitten name + Go to the village')
    await page.locator('.nq-onboard-card [type="submit"]').click()
    # 4. Grown-up area: hold the lock button for three seconds
    await page.evaluate("go('parentGate')")
    hold = page.locator('#hold'); await hold.wait_for()
    box = await hold.bounding_box()
    await page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
    await page.mouse.down(); await page.wait_for_timeout(3300); await page.mouse.up()
    await page.locator('#ren').wait_for()
    # 5. Rename pop-up
    await page.locator('#ren').click()
    await kb.check('#rn', '.ovc [data-r="yes"]', 'Rename pop-up + Save')
    # 5b. Removing the focused pop-up while the keyboard is up resets everything
    await page.locator('#rn').focus(); await kb.up()
    await page.evaluate("document.querySelector('.ov').remove()")
    await page.wait_for_timeout(200)
    await kb.assert_reset('focused pop-up removed with keyboard up')
    await kb.down()
    print(f'ok  {mode:7} {size[0]}x{size[1]} off{offset:<3} focused pop-up removed: state reset')
    # 6. Paste save code / Load this save
    await page.locator('#pst').click()
    await page.locator('#inCode').wait_for()
    await kb.check('#inCode', '#loadCode', 'save code + Load this save')
    assert not errors, errors
    await ctx.close()


TIGHT = "document.documentElement.classList.contains('nq-kb-tight')"


async def new_player(page):
    await page.goto(BASE + 'index.html')
    await page.get_by_role('button', name='Tap to Play', exact=True).click()
    await page.get_by_role('button', name='New player', exact=True).click()
    await page.locator('#pname').wait_for()


async def android_baseline(browser):
    """ChatGPT #201: the Android no-keyboard baseline survives focus leaving (or the field
    vanishing) while the keyboard is still up, follows a rotation while typing, recovers when
    the keyboard goes away, and a desktop window resize is never taken for a keyboard."""
    ctx = await browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True)
    page = await ctx.new_page(); errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    async def keyboard(width, height):
        await page.set_viewport_size({'width': width, 'height': height}); await page.wait_for_timeout(450)
    async def assert_up(label):
        result = await page.evaluate(VISIBLE, ['#pname', '#mk', 0, 0])
        assert await page.evaluate(TIGHT) and result['ok'], (label, result)
        print(f'ok  android baseline  {label}')
    await new_player(page)
    # keyboard up, then focus leaves while it is still up (e.g. a screen change), then refocus
    await page.locator('#pname').focus(); await keyboard(390, 490); await assert_up('keyboard up')
    await page.locator('#pname').blur(); await page.wait_for_timeout(600)
    await page.locator('#pname').focus(); await page.wait_for_timeout(450)
    await assert_up('blur + refocus with the keyboard still up')
    # the focused field vanishes without focusout, keyboard still up, a new field gets focus
    await page.evaluate("document.querySelector('#pname').remove()"); await page.wait_for_timeout(600)
    await page.evaluate("go('profiles')"); await page.get_by_role('button', name='New player', exact=True).click()
    await page.locator('#pname').wait_for(); await page.locator('#pname').focus(); await page.wait_for_timeout(450)
    await assert_up('focused field removed without focusout, then a new field')
    # rotation while typing: portrait with keyboard -> landscape with keyboard
    await keyboard(844, 195); await assert_up('rotated to landscape while typing')
    # recovery: keyboard down in landscape, then focus with no keyboard keeps the normal layout
    await page.locator('#pname').blur(); await keyboard(844, 390)
    assert not await page.evaluate(TIGHT)
    await page.locator('#pname').focus(); await page.wait_for_timeout(450)
    assert not await page.evaluate(TIGHT), 'landscape, focused, no keyboard: must not be tight'
    await page.locator('#pname').blur(); await keyboard(390, 844)
    await page.locator('#pname').focus(); await page.wait_for_timeout(450)
    assert not await page.evaluate(TIGHT), 'back to portrait, no keyboard: must not be tight'
    print('ok  android baseline  recovery after the keyboard goes away (both orientations)')
    assert not errors, errors
    await ctx.close()
    # a desktop window resized shorter while a field has focus is not a keyboard
    ctx = await browser.new_context(viewport={'width': 1280, 'height': 800}, has_touch=False)
    page = await ctx.new_page(); await new_player(page)
    await page.locator('#pname').focus(); await page.set_viewport_size({'width': 1280, 'height': 430}); await page.wait_for_timeout(450)
    state = await page.evaluate(RESET)
    assert not state['open'] and not state['tight'], ('desktop resize taken for a keyboard', state)
    print('ok  desktop          window resized shorter while focused: no keyboard state')
    await ctx.close()


async def run():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            sizes = [(390, 844), (375, 667), (820, 1180), (1180, 820), (844, 390)]
            for size in sizes:
                await flow(browser, 'ios', size, 'boy')
                await flow(browser, 'android', size, 'girl')
            await flow(browser, 'ios', (390, 844), 'girl', offset=60)    # visual viewport scrolled down
            await android_baseline(browser)
        finally:
            await browser.close()
    print('PASS keyboard never hides the field being typed in or its next button')

asyncio.run(run())
