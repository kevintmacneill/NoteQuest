"""Keyboard-safe typing regression (Kevin 2026-11-28: "make sure that when the keyboard comes up
it does not block parts of the screen that are needed"). Run: python tests/browser/keyboard_safe_test.py

A desktop browser has no on-screen keyboard, so both phone behaviours are simulated:
  * android: the page shrinks above the keyboard (viewport meta interactive-widget=resizes-content),
    simulated by shrinking the viewport;
  * ios: the keyboard covers the bottom of the page and only window.visualViewport shrinks,
    simulated with a stand-in visualViewport.
For each text field a player types in (new player name, kitten name, the naming pop-up), the
field and the button pressed next must be fully visible above the keyboard.
"""
import asyncio, functools, http.server, os, threading
from playwright.async_api import async_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SERVER = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT))
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{SERVER.server_address[1]}/'

FAKE_VISUAL_VIEWPORT = """(() => {
  const events = new EventTarget(); let keyboard = 0;
  const viewport = {
    get width() { return innerWidth; }, get height() { return innerHeight - keyboard; },
    get offsetTop() { return 0; }, get offsetLeft() { return 0; }, get pageTop() { return scrollY; },
    get pageLeft() { return scrollX; }, get scale() { return 1; },
    addEventListener: events.addEventListener.bind(events), removeEventListener: events.removeEventListener.bind(events)
  };
  Object.defineProperty(window, 'visualViewport', { get: () => viewport, configurable: true });
  window.__nqKeyboard = height => { keyboard = height; events.dispatchEvent(new Event('resize')); };
})();"""

VISIBLE = """([field, button, keyboard]) => {
  const bottom = innerHeight - keyboard, f = document.querySelector(field).getBoundingClientRect();
  const b = (button ? document.querySelector(button) : document.querySelector(field)).getBoundingClientRect();
  return { ok: f.top >= 0 && f.bottom <= bottom && b.top >= 0 && b.bottom <= bottom,
           field: [Math.round(f.top), Math.round(f.bottom)], button: [Math.round(b.top), Math.round(b.bottom)], bottom };
}"""


async def check(page, mode, size, field, button, label):
    width, height = size
    keyboard = round(height * 0.42)          # a typical phone keyboard with its suggestion bar
    await page.locator(field).focus()
    if mode == 'ios':
        await page.evaluate(f'window.__nqKeyboard({keyboard})')
    else:
        await page.set_viewport_size({'width': width, 'height': height - keyboard})
    await page.wait_for_timeout(500)
    result = await page.evaluate(VISIBLE, [field, button, keyboard if mode == 'ios' else 0])
    assert result['ok'], f'{mode} {width}x{height} {label}: hidden by the keyboard {result}'
    if mode == 'ios':
        assert await page.evaluate("document.documentElement.classList.contains('nq-kb-open')"), label
    # keyboard down again
    await page.locator(field).blur()
    if mode == 'ios':
        await page.evaluate('window.__nqKeyboard(0)')
    else:
        await page.set_viewport_size({'width': width, 'height': height})
    await page.wait_for_timeout(450)
    assert not await page.evaluate("document.documentElement.classList.contains('nq-kb-open')"), label
    print(f'ok  {mode:7} {width}x{height}  {label}')


async def run():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            for mode in ['ios', 'android']:
                for size in [(390, 844), (375, 667), (820, 1180)]:
                    ctx = await browser.new_context(viewport={'width': size[0], 'height': size[1]})
                    if mode == 'ios':
                        await ctx.add_init_script(FAKE_VISUAL_VIEWPORT)
                    page = await ctx.new_page(); errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    # Pre-art new-player flow (the painted builder is covered by avatar_builder_test).
                    await page.route('**/assets/avatars/avatar-art-manifest.json',
                                     lambda route: route.fulfill(json={'status': 'draft', 'approvedBy': None}))
                    await page.goto(BASE + 'index.html')
                    await page.get_by_role('button', name='Tap to Play').click()
                    await page.get_by_role('button', name='New player').click()
                    await check(page, mode, size, '#pname', '#mk', 'new player name + Continue')
                    await page.locator('#pname').fill('Kiki')
                    await page.locator('#mk').click()
                    await page.locator('#companion-name').wait_for()
                    await check(page, mode, size, '#companion-name', '.nq-onboard-card [type="submit"]', 'kitten name + Go to the village')
                    await page.evaluate("namePrompt('Rex', 'Name your new dog', () => {})")
                    await check(page, mode, size, '#pn', '.ovc [data-r="ok"]', 'naming pop-up + Done')
                    assert not errors, errors
                    await ctx.close()
        finally:
            await browser.close()
    print('PASS keyboard never hides the field being typed in or its next button')

asyncio.run(run())
