"""End-to-end tests with a real browser. Usage: python3 tests/e2e.py [BASE_URL]
Starts nothing: pass a URL (live site or local server)."""
import sys, json, os, zipfile, re, time
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8123/"
DL = "/tmp/e2e-dl"; os.makedirs(DL, exist_ok=True)
R = []; errs = []
def ok(name, cond, detail=""):
    R.append((name, bool(cond), detail)); print(("PASS " if cond else "FAIL ") + name + (" :: " + str(detail) if detail else ""))
import urllib.request
def jget(p): return json.load(urllib.request.urlopen(BASE + p))
search = jget("data/search.json"); idx = jget("data/index.json")
# pick real test articles from the data: one open-licence with full text, one paywalled
oa_key = pw_key = None
for e in search:
    j = jget("data/j/%s.json" % e["k"]) if True else None
    for a in j["articles"]:
        if a.get("fulltext_ok") and not oa_key and a["abstract"]: oa_key = (e["k"], a)
        if (not a["oa"]) and not a.get("fulltext_ok") and not pw_key and a["abstract"] and a["study_type"] != "Article": pw_key = (e["k"], a)
    if oa_key and pw_key: break
print("open-licence test paper:", oa_key[1]["pmid"], oa_key[1]["license"], "|", oa_key[1]["title"][:70])
print("paywalled test paper:", pw_key[1]["pmid"], "oa=", pw_key[1]["oa"], "|", pw_key[1]["title"][:70])
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1100, "height": 900}, accept_downloads=True); pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e))); pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)
    pg.goto(BASE); pg.wait_for_selector(".spec")
    ok("home loads, specialty cards", pg.locator(".spec").count() == 5, pg.locator(".spec").count())
    ok("all five specialties enabled (no 'Coming soon')", pg.locator("a.spec").count() == 5 and pg.locator(".spec.soon").count() == 0)
    hrefs = [a.get_attribute("href") for a in pg.locator("a.spec").all()]
    for h in hrefs:
        pg.goto(BASE.rstrip("/") + "/" + h.lstrip("./")); pg.wait_for_selector(".card", timeout=15000)
        ok("specialty page loads with papers: " + h, pg.locator(".card").count() >= 10, pg.locator(".card").count())
    pg.goto(BASE); pg.wait_for_selector(".spec")
    ok("home feed shows 12 latest", pg.locator("#feed .card").count() == 12)
    # site search box (header)
    pg.fill("#q", "rectal cancer"); pg.press("#q", "Enter"); pg.wait_for_selector("#res .card")
    n1 = pg.locator("#res .card").count(); ok("header search returns results", n1 > 0, pg.inner_text("#s-count"))
    pg.check("#s-oa"); time.sleep(.3); ok("search OA-only filter", pg.locator("#res .tag.oa").count() == pg.locator("#res .card").count() or pg.locator("#res .card").count() == 0)
    pg.fill("#sq", "zzzzqqq"); pg.press("#sq", "Enter"); time.sleep(.3); ok("search no results message", "No matches" in pg.inner_text("#res"))
    # specialty page
    pg.goto(BASE + "#/s/colorectal"); pg.wait_for_selector("#list .card")
    total = int(pg.inner_text("#f-count").split()[0]); ok("specialty lists papers", total >= 100, total)
    pg.check("#f-oa"); time.sleep(.3); t2 = int(pg.inner_text("#f-count").split()[0]); ok("OA-only filter reduces list", 0 < t2 < total, "%d -> %d" % (total, t2))
    pg.select_option("#f-j", index=1); time.sleep(.3); t3 = int(pg.inner_text("#f-count").split()[0]); ok("journal filter", t3 <= t2, t3)
    pg.click("#f-reset"); time.sleep(.3); ok("reset button", int(pg.inner_text("#f-count").split()[0]) == total)
    pg.select_option("#f-per", "365"); time.sleep(.3); ok("period filter", int(pg.inner_text("#f-count").split()[0]) <= total)
    pg.select_option("#f-per", "all")
    st = pg.eval_on_selector_all("#f-st option", "o=>o.map(x=>x.textContent)"); pg.select_option("#f-st", label=[s for s in st if s.startswith("RCT")][0] if any(s.startswith("RCT") for s in st) else st[1]); time.sleep(.3)
    ok("study type filter", int(pg.inner_text("#f-count").split()[0]) < total); pg.click("#f-reset")
    ok("show more button pages the list", pg.locator("#list .card").count() == 20 and not pg.locator("#more").is_hidden())
    pg.click("#more"); ok("show more adds 20", pg.locator("#list .card").count() == 40)
    pg.click("#follow"); ok("follow button toggles", "Following" in pg.inner_text("#follow"))
    pg.goto(BASE); pg.wait_for_selector(".spec"); ok("home reflects followed specialty", "you follow" in pg.inner_text("main"))
    # journal page + journal chips
    pg.goto(BASE + "#/s/colorectal"); pg.wait_for_selector(".chip"); pg.click(".chip >> nth=0"); pg.wait_for_selector("text=All papers on PubMed")
    ok("journal page lists up to 20 papers", 0 < pg.locator("#list .card").count() <= 20, pg.locator("#list .card").count())
    ok("journal page has PubMed link", pg.locator("a:has-text('All papers on PubMed')").count() == 1)
    # card buttons
    pg.goto(BASE + "#/s/colorectal"); pg.wait_for_selector("#f-count"); time.sleep(.3)
    c = pg.locator("#list .card").first
    c.locator("button[data-act=abs]").click(); pg.wait_for_selector(".abs"); ok("card: Show abstract", c.locator(".abs").count() == 1)
    c.locator("button[data-act=abs]").click(); ok("card: Hide abstract", c.locator(".abs").count() == 0)
    c.locator("button[data-act=compare]").click(); ok("card: + Compare", "In compare" in c.locator("button[data-act=compare]").inner_text() and pg.inner_text("#b-compare") == "1")
    c.locator("button[data-act=slides]").click(); ok("card: + Slides", pg.inner_text("#b-slides") == "1")
    c.locator("button[data-act=save]").click(); time.sleep(.8); ok("card: Save offline", pg.inner_text("#b-library") == "1")
    c.locator("button[data-act=compare]").click(); c.locator("button[data-act=slides]").click(); ok("card: toggles off", pg.locator("#b-compare").is_hidden())
    pg.goto(BASE + "#/slides"); pg.wait_for_selector("h1"); pg.goto(BASE + "#/library"); pg.wait_for_selector("#lib")
    # clean: remove all in library for a fresh run
    pg.evaluate("localStorage.clear()"); pg.evaluate("""new Promise(r=>{const q=indexedDB.deleteDatabase('surgifeed');q.onsuccess=q.onerror=q.onblocked=()=>r()})"""); pg.goto(BASE + "#/"); pg.reload(); pg.wait_for_selector(".spec")
    
    # ----- open-licence paper end to end
    k, a = oa_key
    pg.goto(BASE + "#/a/%s/%s" % (k, a["pmid"])); pg.wait_for_selector("h1")
    ok("OA article: abstract shown", pg.locator(".abs").count() == 1)
    ok("OA article: 'Read full text here' present", pg.locator("#b-ft").count() == 1)
    pg.click("#b-ft"); pg.wait_for_selector(".ft h2", timeout=75000); paras = pg.locator(".ft p").count()
    ok("OA article: full text fetched from Europe PMC", paras > 10, "%d paragraphs" % paras)
    ok("OA article: licence + source shown", a["license"].upper() in pg.inner_text(".ft .box") and "PubMed Central" in pg.inner_text(".ft .box"))
    with pg.expect_download() as d: pg.click("#ft-txt")
    f = DL + "/ft.txt"; d.value.save_as(f); sz = os.path.getsize(f); ok("OA article: download full text .txt", sz > 5000, sz)
    pg.click("#ft-save"); pg.wait_for_function("document.querySelector('#toast').textContent.startsWith('Saved with open full text') || document.querySelector('#toast').textContent.startsWith('Full text not saved')", timeout=75000); ok("OA article: save full text offline", pg.inner_text("#toast").startswith("Saved with open"), pg.inner_text("#toast"))
    pg.click("#b-sum"); pg.wait_for_selector("#sum li"); ok("OA article: Quick summary (no-AI) labelled", "No-AI summary" in pg.inner_text("#sum"))
    pg.click("#b-cite"); ok("OA article: Copy citation (no crash)", True)
    pg.click("#b-cmp"); pg.click("#b-sl"); ok("OA article: add to compare+slides", pg.inner_text("#b-compare") == "1" and pg.inner_text("#b-slides") == "1")
    ok("OA article: journal-site link", pg.locator("a:has-text('Open on journal site')").get_attribute("href").startswith("https://doi.org/") or "pubmed" in pg.locator("a:has-text('Open on journal site')").get_attribute("href"))
    # ----- paywalled paper
    k2, a2 = pw_key
    pg.goto(BASE + "#/a/%s/%s" % (k2, a2["pmid"])); pg.wait_for_selector("h1")
    ok("PAYWALLED: no 'Read full text here' button", pg.locator("#b-ft").count() == 0)
    ok("PAYWALLED: says subscription + points to journal site", "subscription" in pg.inner_text("main").lower() and pg.locator("a:has-text('Open on journal site')").count() == 1)
    # direct attempt to force full text fetch for paywalled paper must fail safely
    r = pg.evaluate("""async (a) => { try { await window.SF.fetchFullText(a); return 'FETCHED'; } catch (e) { return 'refused: ' + e.message; } }""", a2)
    ok("PAYWALLED: forced full-text fetch is refused", r.startswith("refused"), r)
    pg.click("#b-cmp"); pg.click("#b-sl"); pg.click("#b-save"); time.sleep(1); ok("PAYWALLED: add to compare, slides, save (abstract only)", pg.inner_text("#b-compare") == "2" and pg.inner_text("#b-library") == "2")
    # ----- compare page
    pg.goto(BASE + "#/compare"); pg.wait_for_selector("table.cmp")
    txt = pg.inner_text("table.cmp"); ok("COMPARE: table with both papers", a["title"][:30] in txt and a2["title"][:30] in txt)
    ok("COMPARE: abstract-only notice", "abstracts only" in pg.inner_text("main").lower())
    ok("COMPARE: rows (design, sample, result, conclusion)", all(w in txt for w in ["Design", "Sample size", "Key result", "Conclusion", "Access"]))
    ok("COMPARE: access row differs open vs subscription", "Open licence" in txt and "Subscription" in txt)
    pg.click("#c-diff"); pg.wait_for_selector("#diff li"); ok("COMPARE: Highlight differences", "rule-based" in pg.inner_text("#diff"))
    with pg.expect_download() as d: pg.click("#c-csv")
    d.value.save_as(DL + "/c.csv"); ok("COMPARE: CSV download", os.path.getsize(DL + "/c.csv") > 200)
    pg.click("#c-copy"); ok("COMPARE: copy", True)
    # ----- slides
    pg.goto(BASE + "#/slides"); pg.wait_for_selector(".slide-prev")
    n = pg.locator(".slide-prev").count(); ok("SLIDES: outline preview", n >= 4, n)
    pg.fill("#s-name", "Dr Test"); pg.select_option("#s-style", "evidence"); pg.select_option("#s-len", "long"); pg.click("#s-build"); time.sleep(.3)
    ok("SLIDES: style+length rebuild outline", pg.locator(".slide-prev").count() >= 5, pg.locator(".slide-prev").count())
    pg.fill("[data-t='1']", "My edited slide title")
    with pg.expect_download() as d: pg.click("#s-dl")
    path = DL + "/deck.pptx"; d.value.save_as(path); sz = os.path.getsize(path)
    z = zipfile.ZipFile(path); sl = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml", n)]
    alltext = " ".join(re.sub(r"<[^>]+>", " ", z.read(n).decode()) for n in sl)
    ok("SLIDES: valid .pptx downloaded", z.testzip() is None and len(sl) >= 5, "%d bytes, %d slides" % (sz, len(sl)))
    ok("SLIDES: edited title in file + presenter", "My edited slide title" in alltext and "Dr Test" in alltext)
    ok("SLIDES: citations of both papers (PMIDs)", a["pmid"] in alltext and a2["pmid"] in alltext)
    ok("SLIDES: labelled abstract-only, no invented full-text", "Source: PubMed abstracts" in alltext)
    shutil = __import__("shutil"); shutil.copy(path, "/tmp/deck-test.pptx")
    pg.click("[data-rm]:first-of-type"); time.sleep(.4); ok("SLIDES: remove paper", pg.locator(".card.row").count() == 1)
    pg.click("#s-clear"); pg.wait_for_selector("text=Add one or more papers"); ok("SLIDES: clear", True)
    # ----- library + offline
    pg.goto(BASE + "#/library"); pg.wait_for_selector("#lib .card"); ok("LIBRARY: shows saved papers", pg.locator("#lib .card").count() == 2)
    ok("LIBRARY: full text tag on OA paper", "full text saved" in pg.inner_text("#lib").lower())
    with pg.expect_download() as d: pg.click("[data-dl] >> nth=0")
    d.value.save_as(DL + "/p.txt"); ok("LIBRARY: download .txt", os.path.getsize(DL + "/p.txt") > 300)
    with pg.expect_download() as d: pg.click("#l-export")
    d.value.save_as(DL + "/all.txt"); ok("LIBRARY: export all", os.path.getsize(DL + "/all.txt") > 3000)
    # offline: wait for service worker, go offline, reload
    pg.goto(BASE); pg.wait_for_selector(".spec"); pg.evaluate("navigator.serviceWorker.ready"); time.sleep(1.5); pg.reload(); time.sleep(1)
    ctx.set_offline(True); pg.goto(BASE + "#/a/%s/%s" % (k, a["pmid"])); time.sleep(.5); pg.reload(); pg.wait_for_selector("h1", timeout=15000)
    ok("OFFLINE: app loads without internet", pg.locator("h1").count() > 0)
    ok("OFFLINE: saved paper opens", a["title"][:25] in pg.inner_text("h1"))
    pg.click("#b-ft"); time.sleep(1.2); ok("OFFLINE: saved open full text readable", pg.locator(".ft p").count() > 10)
    pg.goto(BASE + "#/a/%s/%s" % (k2, a2["pmid"])); pg.reload(); pg.wait_for_selector("h1", timeout=15000); ok("OFFLINE: saved paywalled paper shows abstract only", pg.locator(".abs").count() == 1 and pg.locator(".ft").count() == 0)
    ctx.set_offline(False)
    pg.goto(BASE + "#/library"); pg.wait_for_selector("#lib .card"); pg.click("[data-rm] >> nth=0"); time.sleep(.6); ok("LIBRARY: remove", pg.locator("#lib .card").count() == 1)
    pg.once("dialog", lambda d: d.accept()); pg.click("#l-clear"); time.sleep(.6); ok("LIBRARY: remove all", "Nothing saved" in pg.inner_text("#lib"))
    pg.goto(BASE + "#/about"); pg.wait_for_selector("h1"); ok("ABOUT page", "Funding" in pg.inner_text("main"))
    pg.goto(BASE + "#/compare"); pg.wait_for_selector("table.cmp"); pg.click("#c-clear"); pg.wait_for_selector("text=Pick 2 or 3"); ok("COMPARE clear + empty state", "Pick 2 or 3" in pg.inner_text("main"))
    pg.goto(BASE + "#/nonsense"); ok("404 route handled", "not found" in pg.inner_text("main").lower())
    b.close()
bad = [e for e in errs if "Failed to load resource" not in e]
ok("no JavaScript errors in console", not bad, bad[:3])
f = [r for r in R if not r[1]]
print("\nSUMMARY: %d passed, %d failed" % (len(R) - len(f), len(f)))
json.dump(R, open("/tmp/e2e-results.json", "w"))
sys.exit(1 if f else 0)
