import sys, json
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8123/"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True); pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(BASE); pg.wait_for_selector(".spec"); print("home ok:", pg.inner_text("h1"))
    pg.screenshot(path="/tmp/s-home.png", full_page=False)
    pg.click("a.spec"); pg.wait_for_selector("#list .card"); print("specialty ok cards:", pg.locator("#list .card").count())
    pg.screenshot(path="/tmp/s-spec.png")
    b.close()
print("errors:", errs)
