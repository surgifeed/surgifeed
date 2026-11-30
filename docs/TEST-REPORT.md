# Test report (live site, 30 Nov 2026)
Real-browser suite `tests/e2e.py` against https://surgifeed.github.io/surgifeed/ : 72 passed, 0 failed.
Covers: all 5 specialties load with papers, filters, follow, show more, search, journal page, article page, cite/share, Compare (CSV, copy, print, clear), Slides (.pptx generated), offline library (save, open offline, remove, export), full text gate (open-licence PMID 42657589 shows full text; paywalled PMID 42962210 stays abstract-only), About, 404, no console errors.
Data: 1139 papers, every configured journal returned 20 papers (daily Action run 46478204488 succeeded).
Not verified: phone PWA install on a real device; AI summaries (off by design).
