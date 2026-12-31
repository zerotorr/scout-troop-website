"""Internal-only auth check for the Scout Portal (2026-11-11, Unit Leader): leader-portal usernames/passwords also open /scouts.
Reachable only from the docker network: needs the shared T456_INTERNAL_KEY header, a private client address and no proxy
headers (Caddy/Cloudflare always add X-Forwarded-For / CF-Connecting-IP, so public requests get a 404).
Uses the leader portal's own PBKDF2 check and the same in-memory lockout counters (5 per username / 20 per network per 15 min)."""
import hmac, ipaddress, json, os, time
import app as A
def _key():
    k = os.environ.get("T456_INTERNAL_KEY", "")
    if not k:
        try: k = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "secrets", "internal.key")).read().strip()
        except Exception: k = ""
    return k
KEY = _key()
def _info(c, r):
    kids = []
    try:  # parent links, if the troop ever records them; otherwise the portal shows the troop-wide view
        kids = [x[0] for x in c.execute("SELECT u.display FROM parent_links p JOIN users u ON u.id=p.scout_id WHERE p.parent_id=?", (r["id"],))]
    except Exception: pass
    return {"ok": True, "uid": str(r["id"]), "display": r["display"] or r["username"], "role": r["role"], "kids": kids}
def handle(s, method):
    def out(d): s.send(200, json.dumps(d), "application/json", hdr=[("Cache-Control", "no-store"), ("X-Robots-Tag", "noindex")]); return True
    try: ip = ipaddress.ip_address(s.client_address[0]); priv = ip.is_private or ip.is_loopback
    except Exception: priv = False
    if (method != "POST" or not KEY or not priv or s.headers.get("X-Forwarded-For") or s.headers.get("CF-Connecting-IP")
            or not hmac.compare_digest(str(s.headers.get("X-T456-Internal", "")), KEY)):
        return s.send(404, A.G["page"]("Not found", "<h2>Not found</h2>")) or True
    f = A.form(s, 8192) or {}; mode = f.get("mode"); now = int(time.time())
    un = str(f.get("username", "")).strip().lower(); keys = ["ip:" + (str(f.get("ip", ""))[:64] or "unknown"), "u:" + un]
    with A.db() as c:
        if mode == "lock": return out({"locked": bool(A.ratelimited(keys))})
        if mode == "sess":
            t = str(f.get("tok", ""))
            r = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.th=? AND s.expires>? AND u.active=1", (A._th(t), now)).fetchone() if t else None
            return out(_info(c, r) if r and not r["must_change"] else {"ok": False})
        if mode == "uid":
            u = str(f.get("uid", ""))
            r = c.execute("SELECT * FROM users WHERE id=? AND active=1", (int(u),)).fetchone() if u.isdigit() else None
            return out(_info(c, r) if r and not r["must_change"] else {"ok": False})
        if mode == "pw":
            if A.ratelimited(keys): return out({"ok": False, "err": "locked"})
            r = c.execute("SELECT * FROM users WHERE username=? AND active=1", (un,)).fetchone()
            if not r or not r["pw"] or not A.check_pw(str(f.get("password", "")), r["pw"]):
                A.fail(keys); A.audit(c, r["id"] if r else None, "login_failed", ("scout portal: " + un)[:60]); time.sleep(1); return out({"ok": False, "err": "bad"})
            if r["must_change"]: return out({"ok": False, "err": "must_change"})
            A.audit(c, r["id"], "login", "scout portal"); return out(_info(c, r))
    return out({"ok": False})
