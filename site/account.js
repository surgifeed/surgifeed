/* SurgiFeed accounts (Firebase Auth + Firestore, free Spark plan). Loaded only when features.accounts is true.
   Stores: users/{uid} {email, follows[], notifyEmail, lastSeen, lastDigestAt}, users/{uid}/reading/{pmid}. Guests keep using localStorage. */
const V = "10.12.2", B = "https://www.gstatic.com/firebasejs/" + V + "/";
const A = { user: null, doc: null, reading: {}, ready: false, listeners: [] };
let fb = {};
const on = f => A.listeners.push(f), emit = () => A.listeners.forEach(f => { try { f(); } catch (e) { } });
const LSg = (k, d) => { try { return JSON.parse(localStorage.getItem("sf_" + k)) ?? d; } catch (e) { return d; } };
const LSs = (k, v) => localStorage.setItem("sf_" + k, JSON.stringify(v));

async function init(cfg) {
  const [app, auth, fs] = await Promise.all([import(B + "firebase-app.js"), import(B + "firebase-auth.js"), import(B + "firebase-firestore.js")]);
  fb = { ...auth, ...fs };
  const a = app.initializeApp(cfg);
  fb.auth = auth.getAuth(a); fb.db = fs.getFirestore(a);
  if (fb.isSignInWithEmailLink(fb.auth, location.href)) {
    let em = localStorage.getItem("sf_emailForSignIn") || prompt("Confirm your email address to finish signing in");
    try { await fb.signInWithEmailLink(fb.auth, em, location.href); localStorage.removeItem("sf_emailForSignIn"); history.replaceState(null, "", location.pathname + "#/account"); } catch (e) { A.error = e.message; }
  }
  await new Promise(res => { let first = true; fb.onAuthStateChanged(fb.auth, async u => { A.user = u; if (u) await load(); else { A.doc = null; A.reading = {}; } A.ready = true; emit(); if (first) { first = false; res(); } }); });
}
const uref = () => fb.doc(fb.db, "users", A.user.uid);
async function load() {
  const r = uref(); let s = await fb.getDoc(r);
  const local = { follows: LSg("follow", null) || [], notifyEmail: true };
  if (!s.exists()) {                       // first login: merge the guest's data into the new account
    A.doc = { email: A.user.email || "", follows: local.follows, notifyEmail: true, lastSeen: LSg("lastSeen", 0), created: Date.now() };
    await fb.setDoc(r, A.doc);
  } else {
    A.doc = s.data();
    const merged = Array.from(new Set([...(A.doc.follows || []), ...local.follows]));
    if (merged.length !== (A.doc.follows || []).length) { A.doc.follows = merged; await fb.updateDoc(r, { follows: merged }); }
  }
  LSs("follow", A.doc.follows || []);
  const col = await fb.getDocs(fb.collection(fb.db, "users", A.user.uid, "reading"));
  A.reading = {}; col.forEach(d => A.reading[d.id] = d.data());
  const lr = LSg("reading", {});                      // guest reading marks merge in
  for (const p of Object.keys(lr)) if (!A.reading[p]) { A.reading[p] = lr[p]; await fb.setDoc(fb.doc(fb.db, "users", A.user.uid, "reading", p), lr[p]); }
}
async function setDocFields(o) { if (!A.user) return; Object.assign(A.doc, o); await fb.updateDoc(uref(), o); }
async function setFollows(fl) { if (A.user) await setDocFields({ follows: fl }); }
async function setNotify(v) { await setDocFields({ notifyEmail: !!v }); }
async function mark(a, key, status) {      // status: "read" | "unread" | "saved"
  const rec = { pmid: String(a.pmid), key, title: a.title, journal: a.journal_abbr || a.journal || "", date: a.date || "", status, savedAt: Date.now() };
  if (A.user) { A.reading[rec.pmid] = rec; await fb.setDoc(fb.doc(fb.db, "users", A.user.uid, "reading", rec.pmid), rec); }
  else { const l = LSg("reading", {}); l[rec.pmid] = rec; LSs("reading", l); }
  emit();
}
async function unmark(pmid) {
  if (A.user) { delete A.reading[pmid]; await fb.deleteDoc(fb.doc(fb.db, "users", A.user.uid, "reading", pmid)); }
  else { const l = LSg("reading", {}); delete l[pmid]; LSs("reading", l); }
  emit();
}
const readingList = () => Object.values(A.user ? A.reading : LSg("reading", {})).sort((a, b) => b.savedAt - a.savedAt);
async function setSeen(ts) { LSs("lastSeen", ts); if (A.user) await setDocFields({ lastSeen: ts }); }
const lastSeen = () => (A.user && A.doc && A.doc.lastSeen) || LSg("lastSeen", 0);
async function google() { await fb.signInWithPopup(fb.auth, new fb.GoogleAuthProvider()); }
async function emailLink(email) {
  await fb.sendSignInLinkToEmail(fb.auth, email, { url: location.origin + location.pathname, handleCodeInApp: true });
  localStorage.setItem("sf_emailForSignIn", email);
}
async function out() { await fb.signOut(fb.auth); }
async function del() { // delete account data, then the account
  const col = await fb.getDocs(fb.collection(fb.db, "users", A.user.uid, "reading")); for (const d of col.docs) await fb.deleteDoc(d.ref);
  await fb.deleteDoc(uref()); await fb.deleteUser(A.user);
}
window.SFAcct = { _fb: () => fb, A, init, on, google, emailLink, out, del, setFollows, setNotify, mark, unmark, readingList, setSeen, lastSeen };
window.dispatchEvent(new Event("sfacct-loaded"));
