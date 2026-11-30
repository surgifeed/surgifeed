#!/usr/bin/env python3
"""Checks the Firestore security rules against the live project. Creates two throwaway users, then deletes them."""
import json, os, random, sys, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fb = json.load(open(f"{ROOT}/site/config/site.json"))["firebase"]; K = fb["apiKey"]
D = f"https://firestore.googleapis.com/v1/projects/{fb['projectId']}/databases/(default)/documents"
def call(url, data=None, tok=None, method=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(url, json.dumps(data).encode() if data is not None else None, h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, {}
def signup(tag):
    s, j = call(f"https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={K}", {"email": f"rules.{tag}{random.randint(10**5,10**6)}@surgifeed.example.com", "password": "Tmp-" + str(random.random()), "returnSecureToken": True}); return j["idToken"], j["localId"]
fails = 0
def check(name, got, want):
    global fails; ok = got == want; fails += (not ok); print(("PASS" if ok else "FAIL"), name, got)
ta, ua = signup("a"); tb, ub = signup("b")
doc = {"fields": {"email": {"stringValue": "a@x.com"}, "follows": {"arrayValue": {"values": [{"stringValue": "colorectal"}]}}, "notifyEmail": {"booleanValue": True}}}
check("owner can create own profile", call(f"{D}/users/{ua}?currentDocument.exists=false", doc, ta, "PATCH")[0], 200)
check("owner can read own profile", call(f"{D}/users/{ua}", None, ta)[0], 200)
check("other user CANNOT read it", call(f"{D}/users/{ua}", None, tb)[0], 403)
check("other user CANNOT overwrite it", call(f"{D}/users/{ua}", doc, tb, "PATCH")[0], 403)
check("anonymous (no login) CANNOT read it", call(f"{D}/users/{ua}")[0], 403)
check("anonymous CANNOT list users", call(f"{D}/users")[0], 403)
check("other user CANNOT list users", call(f"{D}/users", None, tb)[0], 403)
check("anonymous CANNOT write", call(f"{D}/users/zzz", doc, None, "PATCH")[0], 403)
check("user cannot write another's reading list", call(f"{D}/users/{ua}/reading/1", {"fields": {"pmid": {"stringValue": "1"}}}, tb, "PATCH")[0], 403)
check("owner can write own reading list", call(f"{D}/users/{ua}/reading/1", {"fields": {"pmid": {"stringValue": "1"}}}, ta, "PATCH")[0], 200)
call(f"{D}/users/{ua}/reading/1", None, ta, "DELETE"); call(f"{D}/users/{ua}", None, ta, "DELETE")
for t in (ta, tb): call(f"https://identitytoolkit.googleapis.com/v1/accounts:delete?key={K}", {"idToken": t})
print("FAILED" if fails else "ALL RULES CHECKS PASSED"); sys.exit(1 if fails else 0)
