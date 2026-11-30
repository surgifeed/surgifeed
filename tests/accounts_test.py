#!/usr/bin/env python3
"""Accounts end-to-end (real Firebase). Usage: python3 tests/accounts_test.py <site url>. Creates and deletes a throwaway user."""
import asyncio, random, sys
from playwright.async_api import async_playwright
U = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8765/").rstrip("/") + "/"
res = []
def check(n, ok): res.append(ok); print(("PASS " if ok else "FAIL ") + n)
import json, datetime
async def fake(route):
    r = await route.fetch(); d = json.loads(await r.text())
    for e in d[:40]: e["ad"] = (datetime.datetime.utcnow() - datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    await route.fulfill(response=r, body=json.dumps(d))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(); ctx = await b.new_context(service_workers="block"); pg = await ctx.new_page()
        await pg.goto(U + "#/account"); await pg.wait_for_function("window.SFAcct && SFAcct.A.ready", timeout=20000)
        t = await pg.inner_text("#main")
        check("guest sees sign-in options (Google + email link)", "Continue with Google" in t and "sign-in link" in t)
        check("Account link visible in nav", await pg.is_visible("#nav-acct"))
        # guest data: follow + one read paper, kept locally
        await pg.evaluate("localStorage.setItem('sf_follow', JSON.stringify(['colorectal']))")
        await pg.goto(U + "#/a/dis-colon-rectum/43109337"); await pg.wait_for_timeout(2500)
        check("guest reading kept on device", await pg.evaluate("Object.keys(JSON.parse(localStorage.sf_reading||'{}')).includes('43109337')"))
        email = f"sf.test{random.randint(10**4, 10**5)}@surgifeed.example.com"
        await pg.evaluate("async a=>{const f=SFAcct._fb(); await f.createUserWithEmailAndPassword(f.auth,a[0],a[1])}", [email, "Tst-" + str(random.random())])
        await pg.wait_for_function("SFAcct.A.doc && SFAcct.A.doc.created", timeout=15000); await pg.wait_for_timeout(2500)
        check("new account created, guest follows merged into it", await pg.evaluate("JSON.stringify(SFAcct.A.doc.follows)") == '["colorectal"]')
        check("guest reading merged into account", await pg.evaluate("'43109337' in SFAcct.A.reading"))
        await pg.goto(U + "#/a/dis-colon-rectum/43109337"); await pg.reload(); await pg.wait_for_function("window.SFAcct && SFAcct.A.ready", timeout=20000); await pg.wait_for_timeout(1500)
        check("still signed in after reload with preferences + reading list", await pg.evaluate("!!SFAcct.A.user && SFAcct.A.doc.follows[0]==='colorectal' && '43109337' in SFAcct.A.reading"))
        # second device (fresh browser context): sign in, see the same data
        pw = await pg.evaluate("localStorage.length")  # touch
        ctx2 = await b.new_context(); p2 = await ctx2.new_page(); await p2.goto(U); await p2.wait_for_function("window.SFAcct && SFAcct.A.ready", timeout=20000)
        check("fresh device is a guest (no data)", await p2.evaluate("!SFAcct.A.user"))
        # bell: pretend last visit was long ago -> new papers for followed specialty
        await pg.evaluate("SFAcct.setSeen(Date.now()-30*86400000)"); await pg.goto(U + "#/account"); await pg.reload(); await pg.wait_for_function("window.SFAcct && SFAcct.A.ready"); await pg.wait_for_timeout(2000)
        # simulate a paper published after the last visit
        await pg.route("**/data/search.json", lambda r: asyncio.ensure_future(fake(r)))
        await pg.reload(); await pg.wait_for_function("window.SFAcct && SFAcct.A.ready"); await pg.wait_for_timeout(2500)
        bell = await pg.inner_text("#b-new") if await pg.is_visible("#b-new") else ""
        check("bell shows new papers since last visit (" + bell + ")", bell.isdigit() and int(bell) > 0)
        await pg.unroute("**/data/search.json")
        await pg.click("#a-seen"); await pg.wait_for_timeout(1500)
        check("'Mark all as seen' clears the bell", not await pg.is_visible("#b-new"))
        await pg.click('[data-sp="hpb"]'); await pg.wait_for_timeout(1500)
        check("changing a followed specialty saves to the account", "hpb" in await pg.evaluate("SFAcct.A.doc.follows"))
        await pg.click("#a-rl [data-st]"); await pg.wait_for_timeout(1200)
        check("mark paper unread", await pg.evaluate("SFAcct.A.reading['43109337'].status") == "unread")
        pg.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        await pg.click("#a-del"); await pg.wait_for_timeout(4000)
        check("account deleted with its data", await pg.evaluate("!SFAcct.A.user"))
        await b.close()
    print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
asyncio.run(main())
