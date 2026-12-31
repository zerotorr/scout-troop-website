"""Troop 456 members app: individual accounts, YPT-compliant messaging, calendar, RSVP, ICS.
Stdlib only (sqlite3). Installed into site.py via install(globals()).
Youth Protection rules enforced server-side (see ypt_check / can_read / can_post)."""
import calendar as _cal, datetime as dt, hashlib, hmac, html, json, os, re, secrets, sqlite3, threading, time, urllib.parse
esc=lambda v: html.escape("" if v is None else str(v), quote=True)
G={}  # site globals
ROLES=["admin","leader","committee"]; ADULT={"admin","leader","committee"}; LEADER={"admin","leader","committee"}
CATS=["meeting","campout","service","PLC","other"]
EMAIL_NOTIFY=os.environ.get("T456_EMAIL_NOTIFY","off")  # placeholder; this app never sends email
SESSION_DAYS=14; PWA_DAYS=90; PENDING_DAYS=90; _fails={}; _flock=threading.Lock(); _db_lock=threading.Lock()
SCHEMA="""
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL COLLATE NOCASE, display TEXT NOT NULL, email TEXT,
 role TEXT NOT NULL CHECK(role IN ('admin','leader','committee')), pw TEXT, must_change INTEGER DEFAULT 1, active INTEGER DEFAULT 1,
 patrol TEXT, plc INTEGER DEFAULT 0, ics_token TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS sessions(th TEXT PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, csrf TEXT, expires INTEGER);
CREATE TABLE IF NOT EXISTS channels(id INTEGER PRIMARY KEY, name TEXT, kind TEXT CHECK(kind IN ('announce','everyone','parents','leaders','plc','patrol','group')), patrol TEXT, created_by INTEGER, created INTEGER);
CREATE TABLE IF NOT EXISTS channel_members(channel_id INTEGER REFERENCES channels(id) ON DELETE CASCADE, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, PRIMARY KEY(channel_id,user_id));
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, channel_id INTEGER REFERENCES channels(id), user_id INTEGER REFERENCES users(id), body TEXT, created INTEGER, hidden INTEGER DEFAULT 0, hidden_by INTEGER, hidden_at INTEGER);
CREATE TABLE IF NOT EXISTS reads(user_id INTEGER, channel_id INTEGER, last_id INTEGER, PRIMARY KEY(user_id,channel_id));
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, title TEXT, start TEXT, end TEXT, allday INTEGER DEFAULT 0, location TEXT, description TEXT, category TEXT, created_by INTEGER, updated INTEGER);
CREATE TABLE IF NOT EXISTS account_requests(id INTEGER PRIMARY KEY, ts INTEGER, name TEXT, email TEXT, role TEXT, scout_name TEXT, note TEXT, status TEXT DEFAULT 'pending', decided_by INTEGER, decided_at INTEGER, user_id INTEGER);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts INTEGER, user_id INTEGER, action TEXT, detail TEXT);
"""
SEED_EVENTS=[("Example District Fall Camporee","2026-10-16","2026-10-18",1,"Example Park, Example City","campout"),
("Troop Meeting","2026-10-20T19:30","2026-10-20T21:00",0,"Community Hall","meeting"),("Troop Meeting","2026-10-27T19:30","2026-10-27T21:00",0,"Community Hall","meeting"),
("Scouting for Food tagging (with Pack 123)","2026-11-07T09:00","2026-11-07T12:00",0,"Lion's Park","service"),
("Troop Meeting — Pack 123 visit","2026-11-10T19:30","2026-11-10T21:00",0,"Community Hall","meeting"),("Popcorn Celebration","2026-11-11T18:00","2026-11-11T21:00",0,"Cavalier Skating Rink","other"),("Scouting for Food pickup (with Pack 123)","2026-11-14T09:00","2026-11-14T12:00",0,"Lion's Park","service"),("Day Hike","2026-11-15T10:00","2026-11-15T10:00",0,"Crow's Nest","other"),("Patrol Leaders' Council","2026-11-17T19:30","2026-11-17T21:00",0,"207 Bosun Cove","PLC"),("Troop Meeting","2026-11-24T19:30","2026-11-24T21:00",0,"Community Hall","meeting"),
("Lock-In","2026-12-04","2026-12-06",1,"Example Community Country Club","campout"),
("First Day Hike","2027-01-01","2027-01-01",1,"Widewater State Park","other"),("Cabin Camping","2027-01-15","2027-01-17",1,"Example Camp, Example Town","campout"),
("Camping","2027-02-05","2027-02-07",1,"Example National Park","campout"),("Troop Elections","2027-03-09T19:30","2027-03-09T21:00",0,"Community Hall","meeting"),
("New Scout Campout","2027-03-19","2027-03-21",1,"Example Camp, Anytown","campout"),("Example District Camporee","2027-04-09","2027-04-11",1,"Example Camp","campout"),
("Court of Honor","2027-04-27T19:30","2027-04-27T21:00",0,"Community Hall","meeting"),("Example National Park","2027-05-07","2027-05-09",1,"Example National Park","campout"),
("Summer Camp","2027-07-11","2027-07-17",1,"Example Camp, Example Reservation USA","campout")]
DBP=None
def DOCS_INIT(c):
    import leaders, phase2; leaders.init_tables(c); phase2.init_tables(c)
def db():
    c=sqlite3.connect(DBP,timeout=10); c.row_factory=sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
def audit(c,uid,action,detail=""): c.execute("INSERT INTO audit(ts,user_id,action,detail) VALUES(?,?,?,?)",(int(time.time()),uid,action,detail[:500]))
# ---------- passwords ----------
PW_MIN=8  # 2026-11-11 (Unit Leader): the only password rule is at least 8 characters (was 10); existing hashes unchanged
def hash_pw(p,it=310000):
    salt=secrets.token_hex(16); return f"pbkdf2_sha256${it}${salt}${hashlib.pbkdf2_hmac('sha256',p.encode(),salt.encode(),it).hex()}"
def check_pw(p,h):
    try: _,it,salt,hx=h.split("$"); return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256",p.encode(),salt.encode(),int(it)).hex(),hx)
    except Exception: return False
def temp_pw(): return "-".join(secrets.token_urlsafe(4) for _ in range(3))
EVERYONE="Troop 456"
def migrate_channels_kind(path):
    """Older DBs have a CHECK on channels.kind without 'everyone': rebuild the table (ids preserved)."""
    if not os.path.exists(path): return
    c=sqlite3.connect(path,isolation_level=None)
    try:
        r=c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='channels'").fetchone()
        if not r or "'everyone'" in r[0]: return
        c.execute("PRAGMA foreign_keys=OFF"); c.execute("BEGIN")
        c.execute("CREATE TABLE channels_new(id INTEGER PRIMARY KEY, name TEXT, kind TEXT CHECK(kind IN ('announce','everyone','parents','leaders','plc','patrol','group')), patrol TEXT, created_by INTEGER, created INTEGER)")
        c.execute("INSERT INTO channels_new SELECT id,name,kind,patrol,created_by,created FROM channels")
        c.execute("DROP TABLE channels"); c.execute("ALTER TABLE channels_new RENAME TO channels"); c.execute("COMMIT")
    finally: c.close()
def migrate_users_roles(path):
    """2026-10-20: adult-only accounts. Rebuild users with the new role CHECK; scout accounts are deleted, parent accounts become inactive committee placeholders for the admin to review."""
    if not os.path.exists(path): return
    c=sqlite3.connect(path,isolation_level=None)
    try:
        r=c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()
        if not r or "'committee'" in r[0]: return
        c.execute("PRAGMA foreign_keys=OFF"); c.execute("BEGIN")
        sc=[x[0] for x in c.execute("SELECT id FROM users WHERE role='scout'")]
        for i in sc:
            c.execute("DELETE FROM sessions WHERE user_id=?",(i,))
            try: c.execute("DELETE FROM parent_links WHERE scout_id=? OR parent_id=?",(i,i))
            except sqlite3.OperationalError: pass
        c.execute("""CREATE TABLE users_new(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL COLLATE NOCASE, display TEXT NOT NULL, email TEXT,
 role TEXT NOT NULL CHECK(role IN ('admin','leader','committee')), pw TEXT, must_change INTEGER DEFAULT 1, active INTEGER DEFAULT 1,
 patrol TEXT, plc INTEGER DEFAULT 0, ics_token TEXT, created INTEGER)""")
        c.execute("INSERT INTO users_new SELECT id,username,display,email,CASE role WHEN 'parent' THEN 'committee' ELSE role END,pw,must_change,CASE role WHEN 'parent' THEN 0 ELSE active END,NULL,0,ics_token,created FROM users WHERE role!='scout'")
        np=c.execute("SELECT COUNT(*) FROM users WHERE role='parent'").fetchone()[0]
        c.execute("DROP TABLE users"); c.execute("ALTER TABLE users_new RENAME TO users")
        c.execute("DROP TABLE IF EXISTS parent_links")
        c.execute("INSERT INTO audit(ts,user_id,action,detail) VALUES(?,?,?,?)",(int(time.time()),None,"migrate_adult_only",f"scout accounts deleted={len(sc)}; parent accounts set inactive committee={np}"))
        c.execute("COMMIT")
    finally: c.close()
def setting(c,k,default=""):
    r=c.execute("SELECT v FROM settings WHERE k=?",(k,)).fetchone(); return r[0] if r else default
def leaders_count(c): return c.execute("SELECT COUNT(*) FROM users WHERE active=1 AND role IN ('admin','leader','committee')").fetchone()[0]
def everyone_scout_block(c):
    """Why scouts can't post in the Everyone channel right now (None = they can)."""
    if setting(c,"everyone_scouts_muted")=="1": return "Leaders have paused Scout posting in this channel for now. You can still read it."
    if leaders_count(c)<2: return "Scouts can post here once at least two adult leaders are active in the troop (Youth Protection). You can still read it."
    return None
TEMP_ADMIN_USER="admin"; _TEMP_PW="admin"+"123"   # Unit Leader 2026-10-20: temporary shared login; never logged or reported
def temp_admin(c):
    """One-time: create (or reset) the shared temporary 'admin' account. Later password changes persist."""
    if setting(c,"temp_admin_v1"): return
    r=c.execute("SELECT id FROM users WHERE username=?",(TEMP_ADMIN_USER,)).fetchone()
    if r: c.execute("UPDATE users SET pw=?,role='admin',active=1,must_change=0 WHERE id=?",(hash_pw(_TEMP_PW),r[0])); uid=r[0]
    else: uid=c.execute("INSERT INTO users(username,display,role,pw,must_change,active,created) VALUES(?,?,?,?,0,1,?)",(TEMP_ADMIN_USER,"Troop Admin (temporary)","admin",hash_pw(_TEMP_PW),int(time.time()))).lastrowid
    c.execute("INSERT OR REPLACE INTO settings VALUES('temp_admin_v1',?)",(str(uid),)); c.execute("INSERT OR REPLACE INTO settings VALUES('temp_pw_uid',?)",(str(uid),))
    audit(c,None,"temp_admin_account","temporary shared admin account provisioned (password not logged)")
def temp_pw_banner(u):
    if u["role"]!="admin": return ""
    with db() as c: uid=setting(c,"temp_pw_uid")
    return f'<div class=tmpban role=alert>&#9888; Temporary default password in use. <a href="{G["BASE"]}/leaders/password">Change it in Settings.</a></div>' if uid and uid==str(u["id"]) else ""
def init(D):
    global DBP
    os.makedirs(os.path.join(D,"data"),exist_ok=True); DBP=os.path.join(D,"data","members.db")
    migrate_channels_kind(DBP); migrate_users_roles(DBP)
    new=not os.path.exists(DBP)
    with db() as c:
        c.executescript(SCHEMA)
        c.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)")
        for t in ("gear_checkouts","gear_items","rsvps","_gone_rsvps","parent_links"): c.execute("DROP TABLE IF EXISTS "+t)  # gear is paper-only; RSVPs live in the Stack App
        DOCS_INIT(c)
        temp_admin(c)
        c.execute("UPDATE channels SET name=? WHERE kind='everyone' AND name='Troop 456 (Everyone)'",(EVERYONE,))
        c.execute("DROP TABLE IF EXISTS push_subs")  # web push removed 2026-10-16
        if 0: c.execute("CREATE TABLE IF NOT EXISTS push_subs(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, endpoint TEXT UNIQUE NOT NULL, p256dh TEXT NOT NULL, auth TEXT NOT NULL, created INTEGER, ua TEXT)")
        for t,col in [("sessions","persist INTEGER DEFAULT 0"),("account_requests","pw TEXT"),("account_requests","want_user TEXT"),("account_requests","dev_th TEXT"),("account_requests","src TEXT"),("account_requests","consumed INTEGER DEFAULT 0")]:
            if col.split()[0] not in [r[1] for r in c.execute(f"PRAGMA table_info({t})")]: c.execute(f"ALTER TABLE {t} ADD COLUMN {col}")
        if new: os.chmod(DBP,0o600)
        if not c.execute("SELECT 1 FROM channels").fetchone():
            now=int(time.time())
            for n,k in [("Troop Announcements","announce"),("Parents","parents"),("Leaders","leaders"),("PLC","plc")]: c.execute("INSERT INTO channels(name,kind,created) VALUES(?,?,?)",(n,k,now))
            for p in ["Fox","Buffalo","Moose","Raccoon"]: c.execute("INSERT INTO channels(name,kind,patrol,created) VALUES(?,?,?,?)",(p+" Patrol","patrol",p,now))
        if not c.execute("SELECT 1 FROM channels WHERE kind='everyone'").fetchone(): c.execute("INSERT INTO channels(name,kind,created) VALUES(?,?,?)",(EVERYONE,"everyone",int(time.time())))
        if not c.execute("SELECT 1 FROM events").fetchone():
            for t,s,e,a,l,cat in SEED_EVENTS: c.execute("INSERT INTO events(title,start,end,allday,location,category,description,updated) VALUES(?,?,?,?,?,?,?,?)",(t,s,e,a,l,cat,"",int(time.time())))
        if not c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            pw=temp_pw()
            c.execute("INSERT INTO users(username,display,role,pw,must_change,active,ics_token,created) VALUES('admin','Unit Admin','admin',?,1,1,?,?)",(hash_pw(pw),secrets.token_urlsafe(24),int(time.time())))
            sp=os.path.join(D,"secrets"); os.makedirs(sp,mode=0o700,exist_ok=True); f=os.path.join(sp,"admin_initial.txt")
            fd=os.open(f,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
            with os.fdopen(fd,"w") as fh: fh.write(f"username=admin\ntemp_password={pw}\n(change required at first login)\n")
            audit(c,None,"seed_admin","admin")
# ---------- sessions / auth ----------
def _th(tok): return hashlib.sha256(tok.encode()).hexdigest()
def current(s):
    if hasattr(s,"_u"): return s._u
    s._u=None; s._csrf=""
    for part in (s.headers.get("Cookie") or "").split(";"):
        k,_,v=part.strip().partition("=")
        if k=="t456s" and v:
            with db() as c:
                now=int(time.time()); r=c.execute("SELECT u.*,s.csrf,s.persist AS s_persist,s.expires AS s_exp FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.th=? AND s.expires>? AND u.active=1",(_th(v),now)).fetchone()
                if r and r["s_persist"] and r["s_exp"]<now+(PWA_DAYS-1)*86400:  # 90-day rolling for installed-app sessions
                    c.execute("UPDATE sessions SET expires=? WHERE th=?",(now+PWA_DAYS*86400,_th(v))); s._roll=v
            if r: s._u=dict(r); s._csrf=r["csrf"]
    return s._u
def new_session(c,uid,persist):
    tok=secrets.token_urlsafe(32); days=PWA_DAYS if persist else SESSION_DAYS
    c.execute("DELETE FROM sessions WHERE expires<?",(int(time.time()),))
    c.execute("INSERT INTO sessions(th,user_id,csrf,expires,persist) VALUES(?,?,?,?,?)",(_th(tok),uid,secrets.token_hex(16),int(time.time())+days*86400,1 if persist else 0))
    return cookie(None,tok,days*86400)
def is_pwa(v): return str(v or "").lower() in ("pwa","standalone")
def cookie(s,val,maxage):
    return ("Set-Cookie",f"t456s={val}; Path={G['BASE'] or '/'}; HttpOnly;{G['SECURE']} SameSite=Lax; Max-Age={maxage}")
def ratelimited(keys):
    now=time.time()
    with _flock:
        return any(len([t for t in _fails.get(k,[]) if now-t<900])>=(20 if k.startswith("ip:") else 5) for k in keys)
def fail(keys):
    with _flock:
        for k in keys: _fails.setdefault(k,[]).append(time.time())
def form(s,limit=65536):
    try: n=int(s.headers.get("Content-Length",0))
    except ValueError: n=0
    if n>limit: return None
    return {k:v[0] if len(v)==1 else v for k,v in urllib.parse.parse_qs(s.rfile.read(n).decode("utf-8","replace"),keep_blank_values=True).items()}
def ok_csrf(s,f): return bool(s._csrf) and hmac.compare_digest(str(f.get("csrf","")),s._csrf)
# ---------- relationships & YPT ----------
def kids(c,uid): return [r[0] for r in c.execute("SELECT scout_id FROM parent_links WHERE parent_id=?",(uid,))]
def parents_of(c,sid): return [r[0] for r in c.execute("SELECT parent_id FROM parent_links WHERE scout_id=?",(sid,))]
def ypt_check(c,member_ids):
    """Return error string or None. Rules: >=2 people; no youth-only conversations; any conversation with a youth must include
    at least two registered adults, OR (family exception) every adult present is a parent/guardian of every youth present."""
    if len(set(member_ids))<2: return "A conversation needs at least two people."
    us=[dict(r) for r in c.execute(f"SELECT id,role,active,display FROM users WHERE id IN ({','.join('?'*len(member_ids))})",list(member_ids))]
    if len(us)!=len(set(member_ids)) or any(not u["active"] for u in us): return "All participants must be active members."
    youth=[u for u in us if u["role"]=="scout"]; adults=[u for u in us if u["role"] in ADULT]
    if not youth: return None
    leaders=[a for a in adults if a["role"] in LEADER]
    fam=lambda a: all(a["id"] in parents_of(c,y["id"]) for y in youth)
    if len(leaders)>=2: return None                                   # two registered adult leaders
    if leaders and any(fam(a) for a in adults if a["role"]=="parent"): return None  # one leader + the Scout's own parent
    if adults and all(fam(a) for a in adults): return None            # family-only conversation (parent/guardian + own Scout)
    if not adults: return "Youth Protection: Scouts can't message each other privately. Use your patrol or PLC channel (leaders can see those)."
    return "Youth Protection: a conversation that includes a Scout must include at least two registered adults (or only that Scout's own parent). No one-on-one adult–youth messaging."
def chan_members(c,ch):
    k=ch["kind"]
    if k=="group": return [r[0] for r in c.execute("SELECT user_id FROM channel_members WHERE channel_id=?",(ch["id"],))]
    return None
def can_read(c,u,ch):
    r,k=u["role"],ch["kind"]
    if r=="admin" or k in ("announce","everyone"): return True
    if k=="leaders": return r=="leader"
    if k=="parents": return r in ("leader","parent")
    if k=="plc": return r=="leader" or (r=="scout" and u["plc"]) or (r=="parent" and any(c.execute("SELECT 1 FROM users WHERE id=? AND plc=1",(k_,)).fetchone() for k_ in kids(c,u["id"])))
    if k=="patrol":
        if r=="leader": return True
        if r=="scout": return u["patrol"]==ch["patrol"]
        if r=="parent": return any(c.execute("SELECT 1 FROM users WHERE id=? AND patrol=?",(k_,ch["patrol"])).fetchone() for k_ in kids(c,u["id"]))
    if k=="group":
        m=chan_members(c,ch)
        if u["id"] in m: return True
        if r=="parent": return any(k_ in m for k_ in kids(c,u["id"]))  # parents may view their own scout's conversations
    return False
def can_post(c,u,ch):
    r,k=u["role"],ch["kind"]
    if not can_read(c,u,ch): return False
    if k=="announce": return r in LEADER
    if k=="everyone": return r in ADULT or (r=="scout" and everyone_scout_block(c) is None)
    if k=="leaders": return r in LEADER
    if k=="parents": return r in ("admin","leader","parent")
    if k=="plc": return r in LEADER or (r=="scout" and u["plc"])
    if k=="patrol": return r in LEADER or (r=="scout" and u["patrol"]==ch["patrol"])
    if k=="group":
        m=chan_members(c,ch)
        return u["id"] in m and ypt_check(c,m) is None  # re-checked on every post (e.g. an adult was deactivated)
    return False
def visible_channels(c,u):
    return [dict(ch) for ch in c.execute("SELECT * FROM channels ORDER BY CASE kind WHEN 'everyone' THEN -1 WHEN 'announce' THEN 0 WHEN 'leaders' THEN 1 WHEN 'parents' THEN 2 WHEN 'plc' THEN 3 WHEN 'patrol' THEN 4 ELSE 5 END,name") if can_read(c,u,ch)]
def unread(c,u,chs=None):
    out={}
    for ch in chs or visible_channels(c,u):
        lr=c.execute("SELECT last_id FROM reads WHERE user_id=? AND channel_id=?",(u["id"],ch["id"])).fetchone()
        out[ch["id"]]=c.execute("SELECT COUNT(*) FROM messages WHERE channel_id=? AND id>? AND user_id!=?",(ch["id"],lr[0] if lr else 0,u["id"])).fetchone()[0]
    return out
def notify_email(c,channel,msg):
    if EMAIL_NOTIFY!="off": audit(c,None,"email_stub","would notify for channel %s (email sending not implemented)"%channel)
# ---------- rendering ----------
CSS=""".ychip{margin:6px 0}.ychip summary{display:inline-block;cursor:pointer;background:#eef4ff;color:#1d5e9e;border:1px solid #1d5e9e;border-radius:14px;padding:4px 10px;font-size:13px;list-style:none}.ychip summary::-webkit-details-marker{display:none}
.chl{padding:0;overflow:hidden}.crow{display:flex;gap:12px;align-items:center;padding:10px 12px;border-bottom:1px solid #eee;text-decoration:none;color:#222;min-height:64px}
.av{flex:0 0 44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center;background:#c8102e;color:#ffd200;font:700 15px system-ui,sans-serif}.av-group{background:#1d5e9e;color:#fff}.av-patrol{background:#3a7d3a;color:#fff}.av-parents{background:#b5651d;color:#fff}.av-leaders,.av-plc{background:#7a0000;color:#fff}.av-announce{background:#ffd200}
.cm{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}.cn,.cp{display:flex;justify-content:space-between;gap:8px;align-items:center}.cn b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.cn small{color:#888;flex:none;font-size:12px}
.cp span:first-child{color:#666;font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.crow.unr .cp span:first-child{color:#222;font-weight:600}.ub{flex:none;background:#c8102e;color:#fff;border-radius:10px;font-size:12px;padding:1px 7px}
.thread{display:flex;flex-direction:column;gap:6px;padding:10px}.thread .msg{border:0;padding:0;max-width:82%;align-self:flex-start}.thread .msg.mine{align-self:flex-end;text-align:right}
.msg .mh{font-size:12px;margin:0 6px 2px}.msg .mh .who{font-size:12px}.bub{display:inline-block;text-align:left;white-space:pre-wrap;overflow-wrap:anywhere;background:#ececec;color:#222;border-radius:18px 18px 18px 4px;padding:8px 12px;font:16px/1.35 -apple-system,system-ui,sans-serif}
.msg.mine .bub{background:#c8102e;color:#fff;border-radius:18px 18px 4px 18px}.msg.hid .bub{background:#f6f6f6;color:#999;font-style:italic}
body.mapp .smallbtn{width:auto!important;min-height:36px!important;font-size:13px!important}.composer{display:flex;gap:8px;align-items:flex-end}.composer textarea{flex:1;resize:none;border-radius:20px!important;padding:10px 14px!important;margin:0!important;max-height:140px}.composer button{border-radius:20px!important;margin:0!important;flex:none}
.dchip{flex:0 0 52px;display:flex;flex-direction:column;align-items:center;background:#fff;border:2px solid #c8102e;border-radius:10px;padding:2px 0;line-height:1.1}.dchip b{font-size:20px;color:#c8102e}.dchip small{font-size:10px;color:#7a0000;font-weight:bold}
@media(max-width:768px){.composer{position:fixed;left:0;right:0;bottom:0;z-index:60;background:#fff;border-top:1px solid #ddd;padding:8px calc(10px + env(safe-area-inset-right)) calc(8px + env(safe-area-inset-bottom)) calc(10px + env(safe-area-inset-left))}
.composer button{width:auto!important;padding:0 18px!important}.thread{box-shadow:none!important;background:transparent!important;padding:4px 0}.chl{margin:0 -12px;border-radius:0!important}
.evl{gap:12px}.cal td{height:56px;font-size:10px}.ro{text-align:center;color:#666}}
.apptabs{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}.apptabs a{padding:8px 14px;border-radius:20px;background:#fff;border:2px solid #c8102e;color:#c8102e;text-decoration:none;font-weight:bold;position:relative}
.apptabs a.on{background:#c8102e;color:#ffd200}.badge{background:#ffd200;color:#7a0000;border-radius:10px;padding:0 6px;font-size:12px;margin-left:4px;border:1px solid #7a0000}
.ypt{background:#eef4ff;border:1px solid #1d5e9e;border-left:6px solid #1d5e9e;padding:8px 12px;border-radius:6px;font-size:.92em;margin:8px 0}
.box{background:#fff;border:1px solid #e5d27a;border-radius:8px;padding:10px 12px;margin:8px 0}.chl a{display:flex;justify-content:space-between;padding:10px;border-bottom:1px solid #eee;text-decoration:none;color:#222}
.msg{padding:8px 10px;border-bottom:1px solid #f0e6b8}.msg .who{font-weight:bold;color:#7a0000}.msg .ts{color:#777;font-size:.82em;margin-left:6px}.msg .rl{font-size:.75em;background:#eee;border-radius:4px;padding:1px 5px;margin-left:4px}.msg.hid{color:#999;font-style:italic}
.f label{display:block;margin:6px 0;font-weight:bold;font-size:.93em}.f input:not([type=checkbox]):not([type=hidden]),.f select,.f textarea{display:block;width:100%;padding:8px;border:1px solid #bbb;border-radius:6px;font:inherit;margin-top:3px}
.f button,.sbtn{background:#c8102e;color:#ffd200;border:2px solid #ffd200;border-radius:6px;padding:8px 16px;font-weight:bold;width:auto;margin-top:6px;cursor:pointer}
.err{background:#fde8e8;border:1px solid #a0001c;padding:8px 10px;border-radius:6px}.ok{background:#e6f4e6;border:1px solid #3a7d3a;padding:8px 10px;border-radius:6px}
.cal{width:100%;border-collapse:collapse;table-layout:fixed}.cal th{background:#ffd200;font-size:13px}.cal td{height:78px;vertical-align:top;border:1px solid #e5d27a;padding:3px;font-size:12px;background:#fff}.cal td.o{background:#f6f1dc}.cal td.t{outline:3px solid #c8102e}
.cal .dn{font-weight:bold;color:#7a0000}.ev{display:block;border-radius:3px;padding:1px 4px;margin:2px 0;color:#fff;text-decoration:none;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.c-meeting{background:#1d5e9e}.c-campout{background:#3a7d3a}.c-service{background:#b5651d}.c-PLC{background:#c8102e}.c-other{background:#666}
.evl{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid #eee}.evd{min-width:84px;font-weight:bold;color:#7a0000}.chip{color:#fff;border-radius:4px;padding:1px 6px;font-size:.78em}
.rs form{display:inline}.rs button{padding:4px 10px;margin:2px;border-radius:14px;border:2px solid #c8102e;background:#fff;color:#c8102e;font-weight:bold;width:auto;font-size:13px}.rs button.on{background:#c8102e;color:#ffd200}
table.ut td,table.ut th{font-size:13px}.inl{display:inline}.inl button{width:auto;padding:3px 8px;font-size:12px;margin:1px;background:#fff;color:#a0001c;border:1px solid #a0001c;border-radius:4px}
@media(max-width:768px){nav.apptabs{flex-direction:row!important;gap:4px}nav.apptabs a{flex:1 1 30%;padding:8px 4px;font-size:14px;text-align:center;box-shadow:none;border-radius:16px}.cal td{height:56px;font-size:10px}.ev{font-size:9px;padding:0 2px}.evd{min-width:64px}}"""
def badge(n): return f"<span class=badge>{n}</span>" if n else ""
def short_ts(t):
    d=dt.datetime.fromtimestamp(t); n=dt.datetime.now()
    return d.strftime("%I:%M %p").lstrip("0") if d.date()==n.date() else (d.strftime("%a") if (n-d).days<6 else d.strftime("%b %d").replace(" 0"," "))
def dchip(e):
    try: d=dt.date.fromisoformat(str(e["start"])[:10])
    except Exception: return ""
    return f'<span class=dchip><small>{d.strftime("%b").upper()}</small><b>{d.day}</b><small>{d.strftime("%a")}</small></span>'
COMPOSER_JS="""<script>(function(){var f=document.querySelector("form.composer"),t=f&&f.querySelector("textarea");if(!t)return;
function g(){t.style.height="auto";t.style.height=Math.min(t.scrollHeight,140)+"px"}t.addEventListener("input",g);
t.addEventListener("keydown",function(e){if(e.key==="Enter"&&!e.shiftKey&&window.matchMedia("(min-width:769px)").matches){e.preventDefault();if(t.value.trim())f.submit()}});
window.addEventListener("load",function(){window.scrollTo(0,document.documentElement.scrollHeight)});window.scrollTo(0,document.documentElement.scrollHeight)})()</script>"""
def fmt_ts(t): return dt.datetime.fromtimestamp(t).strftime("%b %d, %I:%M %p").replace(" 0"," ")
def fmt_ev(e):
    s=e["start"]; en=e["end"] or s
    d=lambda x: dt.date.fromisoformat(x[:10]).strftime("%a %b %d, %Y").replace(" 0"," ")
    if e["allday"]: return d(s)+("" if en[:10]==s[:10] else " – "+d(en))
    t=lambda x: dt.datetime.fromisoformat(x).strftime("%I:%M %p").lstrip("0")
    return d(s)+", "+t(s)+(" – "+t(en) if len(en)>10 else "")
MI={"chart":'<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',"home":'<path d="M3 11l9-8 9 8M5 10v10h14V10"/>',"money":'<path d="M12 2v20M17 6H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',"check":'<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 12l3 3 5-6"/>',"chat":'<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',"calendar":'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',"feed":'<path d="M4 11a9 9 0 0 1 9 9M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="1"/>',"members":'<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6"/>',"more":'<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/>'}
def svg(k): return f'<svg viewBox="0 0 24 24" aria-hidden="true">{MI[k]}</svg>'
TITLES={"home":"Adult Leaders","treasurermail":"Treasurer Webmail","calendar":"Calendar admin","notes":"Notes","admin":"Admin","password":"Account","committee":"Committee docs","smasm":"SM / ASM docs","finance":"Finances","payments":"Payments","tasks":"Tasks","templates":"Templates","privacy":"Privacy FAQ","whoswho":"Who's Who","swimhealth":"Swim & Health","followup":"Follow-up","data":"Scoutbook data","woodbadge":"Wood Badge","training":"Training","mbc":"MB Counselors","reports":"Reports","advancement":"Advancement","recruiting":"Recruiting","succession":"Succession","readiness":"Readiness","my":"My items","meeting":"Meeting kit","planner":"Planner","digest":"Digest","audit":"Audit log","access":"Access","fieldnotes":"Field Notes","help":"Help / FAQ"}
def mtop(title,back=""):
    B=G["BASE"]; b=f'<a class=mb href="{B}{back}" aria-label="Back">‹</a>' if back else f'<img src="{B}/troop-badge.png" alt="">'
    return f'<div class=mtop>{b}<h1>{esc(title)}</h1></div>'
MORE=("training","mbc","committee","smasm","templates","privacy","admin","password")
def mchrome(s,u,tab,un):
    B=G["BASE"]; title=getattr(s,"_mtitle",None) or TITLES.get(tab,"Troop 456")
    aud=('<a href="'+B+'/leaders/audit">Audit log</a>') if u["role"]=="admin" else ""
    def t(k,href,lab,key): return f'<a class="{"on" if tab==key else ""}" href="{B}{href}">{svg(k)}{lab}</a>'
    more=f'<a href="{B}/leaders/committee">Committee docs</a><a href="{B}/leaders/smasm">SM / ASM docs</a><a href="{B}/leaders/training">Training Tracker</a><a href="{B}/leaders/mbc">MB Counselors</a><a href="{B}/leaders/templates">Templates</a><a href="{B}/leaders/privacy">Privacy FAQ</a>'+(f'<a href="{B}/leaders/admin">Admin</a>' if u["role"]=="admin" else "")+f'<a href="{B}/leaders/password">Change password</a><a href="{B}/">Public site</a><a href="{B}/leaders/logout">Sign out</a>'
    tabs=t("home","/leaders","Home","home")+t("calendar","/leaders/calendar?view=list","Calendar","calendar")+t("check","/leaders/training","Training","training")+t("chart","/leaders/reports","Reports","reports")+f'<details><summary class="{"on" if tab not in ("home","calendar","training","reports") else ""}">{svg("more")}More</summary><div class=mmenu><a href="{B}/leaders/my">My action items</a><a href="{B}/leaders/planner">Annual planner</a><a href="{B}/leaders/meeting">Meeting kit</a><a href="{B}/leaders/advancement">Advancement</a><a href="{B}/leaders/recruiting">Recruiting &amp; recharter</a><a href="{B}/leaders/succession">Succession</a><a href="{B}/leaders/digest">Digest preview</a><a href="{B}/leaders/help">Help / FAQ</a><a href="{B}/leaders/fieldnotes">Field Notes</a>{aud}<a href="{B}/leaders/whoswho">Who\'s Who</a><a href="{B}/leaders/mbc">MB Counselors</a><a href="{B}/leaders/swim-health">Swim &amp; Health</a><a href="{B}/leaders/followup">Follow-up</a><a href="{B}/leaders/woodbadge">Wood Badge</a><a href="{B}/leaders/notes">Notes</a><a href="{B}/leaders/finance">Finances</a><a href="{B}/leaders/payments">Payments (who has paid)</a>{more}<a href="{B}/leaders/data">Scoutbook data</a><a href="#" onclick="var t=document.getElementById(\'crittog\');if(t)t.click();else{{localStorage.setItem(\'t456_critters\',localStorage.getItem(\'t456_critters\')===\'off\'?\'on\':\'off\');location.reload()}};return false">Toggle critters</a></div></details>'
    return mtop(title,getattr(s,"_mback","")),f'<div class=mtabs role=navigation aria-label="Adult Leaders">{tabs}</div>'
def shell(s,u,tab,body,c=None):
    import portal_ui
    B=G["BASE"]; top,tabs=mchrome(s,u,tab,0)
    roll=[cookie(s,s._roll,PWA_DAYS*86400)] if getattr(s,"_roll",None) else []
    inner=f'<meta name=t456-csrf content="{esc(s._csrf)}"><style>{CSS}</style>'+portal_ui.wrap(B,u,tab,temp_pw_banner(u)+body,esc)
    return s.send(200,G["page"]("Adult Leaders",inner,True,icon="lock",app=top+tabs,bcls=(getattr(s,"_mcls","")+" lp"+(" lpm" if re.search(r"iPhone|Android.*Mobile|Mobile Safari|Windows Phone",s.headers.get("User-Agent","")) else "")).strip()),hdr=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")]+roll)
YPT='<details class=ychip><summary>ⓘ Youth Protection</summary><div class=ypt> Troop 456 follows Scouting America\'s digital-safety rules. There is no one-on-one messaging between an adult and a Scout. Any conversation that includes a Scout must include at least two registered adults or the Scout\'s parent. Patrol and PLC channels are visible to leaders, and parents can view their own Scout\'s conversations. Messages are kept on record and can\'t be deleted by members.</div></details>'
def safe_next(n):
    n=str(n or "")
    return n if re.fullmatch(r"/leaders(/[A-Za-z0-9_./?=&%-]*)?",n) and "//" not in n and "/leaders/login" not in n and "/leaders/logout" not in n and not n.startswith(("/leaders/messages","/leaders/msg")) else ""
SRC_JS='<script>(function(){var f=document.querySelectorAll("input[name=src]");var sa=(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true;if(sa)for(var i=0;i<f.length;i++)f[i].value="pwa"})()</script>'
def login_page(s,msg="",code=200,nxt="",src=""):
    B=G["BASE"]; src="pwa" if is_pwa(src) or "source=pwa" in str(nxt) else ""; nx=safe_next(nxt) or "/leaders"
    rq=f'{B}/leaders/request'+("?source=pwa" if src else "")
    body=f'<style>{CSS}</style><h2>Adult Leaders Sign-In</h2>{msg}<form class=f method=post action="{B}/leaders/login" style="max-width:380px"><input type=hidden name=next value="{esc(nx)}"><input type=hidden name=src value="{src}"><label>Username <input name=username autocomplete=username required autofocus></label><label>Password <input type=password name=password autocomplete=current-password required></label><button>Sign in</button></form><p><a class=sbtn style="display:inline-block;text-decoration:none;background:#fff8c6;color:#7a0000;border-color:#7a0000" href="{rq}">Request an account</a></p><p style="font-size:.9em">For registered adult leaders and committee members. Scouts and families: everything you need is on the public site. Forgot your password? Ask the troop admin.</p>{SRC_JS}'
    return s.send(code,G["page"]("Members",body,False,icon="lock",app=mtop("Sign in"),bcls="mauth"),hdr=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")])
REQ_ROLES={"leader":"Scoutmaster / Assistant Scoutmaster","committee":"Troop committee member"}
_rq={}
def req_ratelimited(ip):
    now=time.time()
    with _flock:
        l=[t for t in _rq.get(ip,[]) if now-t<3600]; _rq[ip]=l
        return len(l)>=3
def req_token(s):
    for part in (s.headers.get("Cookie") or "").split(";"):
        k,_,v=part.strip().partition("=")
        if k=="t456rq" and re.fullmatch(r"[A-Za-z0-9_-]{20,64}",v): return v,None
    v=secrets.token_urlsafe(24); return v,("Set-Cookie",f"t456rq={v}; Path={G['BASE'] or '/'}; HttpOnly;{G['SECURE']} SameSite=Strict; Max-Age=7200")
def req_csrf(v): return hmac.new(G["KEY"],b"req:"+v.encode(),hashlib.sha256).hexdigest()[:32]
def request_page(s,msg="",code=200,done=False):
    B=G["BASE"]; v,ck=req_token(s)
    srcv="pwa" if is_pwa(urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query).get("source",[""])[0]) else ""
    opts="".join(f'<option value="{k}">{esc(l)}</option>' for k,l in REQ_ROLES.items())
    form="" if done else f"""<form class=f method=post action="{B}/leaders/request" style="max-width:440px"><input type=hidden name=csrf value="{req_csrf(v)}">
<label>Your name <input name=name required maxlength=80 autocomplete=name></label><label>Email (so a leader can follow up; not shown publicly) <input type=email name=email required maxlength=120 autocomplete=email></label>
<label>Choose a username <input name=want_user required maxlength=40 pattern="[A-Za-z0-9._-]{{2,40}}" autocomplete=username autocapitalize=none></label><label>Choose a password (at least 8 characters) <input type=password name=pw required minlength=8 autocomplete=new-password></label><label>Repeat password <input type=password name=pw2 required minlength=10 autocomplete=new-password></label><input type=hidden name=src value="{srcv}">
<label>I am a <select name=role>{opts}</select></label><label>Note (optional) <textarea name=note rows=2 maxlength=500></textarea></label>
<input name=website tabindex=-1 autocomplete=off style="position:absolute;left:-9999px" aria-hidden=true><button>Send request</button></form>"""
    body=f'<style>{CSS}</style><h2>Request an Adult Leaders account</h2>{msg}<p>Accounts are for registered adult leaders and troop committee members only, and each one is approved by the troop admin. Scouts and families don\'t need an account: the calendar, Library and Scribe\'s Corner are public, and RSVPs are in the Stack App.</p>{form}<p><a href="{B}/leaders/login">Already have an account? Sign in</a></p>{SRC_JS}'
    return s.send(code,G["page"]("Members",body,False,icon="lock",app=mtop("Request an account","/leaders/login"),bcls="mauth"),hdr=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")]+([ck] if ck else []))
def pend_sign(rid,tok): return f"{rid}.{tok}."+hmac.new(G["KEY"],f"pend:{rid}.{tok}".encode(),hashlib.sha256).hexdigest()[:32]
def pend_cookie(val,maxage): return ("Set-Cookie",f"t456p={val}; Path={G['BASE'] or '/'}; HttpOnly;{G['SECURE']} SameSite=Lax; Max-Age={maxage}")
def pend_read(s):
    for part in (s.headers.get("Cookie") or "").split(";"):
        k,_,v=part.strip().partition("=")
        if k=="t456p" and v:
            m=re.fullmatch(r"(\d+)\.([A-Za-z0-9_-]{20,64})\.([0-9a-f]{32})",v)
            if m and hmac.compare_digest(pend_sign(m.group(1),m.group(2)),v): return int(m.group(1)),m.group(2)
            return -1,None
    return None
def pending_page(s,state,extra=()):
    B=G["BASE"]
    if state=="rejected":
        inner='<h2>Request not approved</h2><p>Thank you for your interest in Troop 456. A troop leader wasn\'t able to approve this account request. If you think this is a mistake, please talk with a troop leader at a Tuesday meeting.</p><p><a class=sbtn style="display:inline-block;text-decoration:none" href="'+B+'/">Back to the troop site</a></p>'
    else:
        inner=f'<h2>Pending approval</h2><p>Thanks! Your account request was received.</p><p>The troop admin personally verifies every adult leader before an account is turned on. This usually happens within a few days.</p><p>Once you\'re approved, this device will sign you in automatically the next time you open Troop 456.</p><p><a class=sbtn style="display:inline-block;text-decoration:none;font-size:1.05em;padding:10px 22px" href="{B}/leaders/pending">Check again</a></p><p style="font-size:.9em"><a href="{B}/">Browse the public troop site</a></p>'
    body=f'<style>{CSS}</style><div class=pend style="text-align:center;max-width:460px;margin:10px auto"><img src="{B}/troop-badge.png" alt="Troop 456 badge" style="width:180px;max-width:60%;height:auto">{inner}</div>'
    return s.send(200,G["page"]("Members",body,False,icon="lock",app=mtop("Troop 456"),bcls="mauth"),hdr=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")]+list(extra))
def pending_check(s,path,method):
    """Pending-request cookie: approved -> one-time auto sign-in; pending -> pending screen; rejected -> notice."""
    pr=pend_read(s)
    if pr is None or method!="GET": return False
    rid,tok=pr
    with db() as c:
        r=c.execute("SELECT * FROM account_requests WHERE id=?",(rid,)).fetchone() if tok else None
        if not r or not r["dev_th"] or not hmac.compare_digest(r["dev_th"],_th(tok)) or r["consumed"]:
            if path=="/leaders/pending": redirect(s,"/leaders/login",[pend_cookie("",0)]); return True
            return False
        if r["status"]=="approved" and r["user_id"]:
            uu=c.execute("SELECT * FROM users WHERE id=? AND active=1",(r["user_id"],)).fetchone()
            if not uu: return False
            c.execute("UPDATE account_requests SET consumed=1,dev_th=NULL WHERE id=?",(rid,))
            ck=new_session(c,uu["id"],is_pwa(r["src"]))  # 90-day if requested from the installed app
            audit(c,uu["id"],"login_pending_cookie",f"request #{rid}")
        elif r["status"]=="rejected":
            if path.startswith("/leaders") and path not in ("/leaders/login","/leaders/request"):
                c.execute("UPDATE account_requests SET consumed=1,dev_th=NULL WHERE id=?",(rid,))
                pending_page(s,"rejected",[pend_cookie("",0)]); return True
            return False
        else:
            if path.startswith("/leaders") and path not in ("/leaders/login","/leaders/request","/leaders/whoami"): pending_page(s,"pending"); return True
            return False
    redirect(s,"/leaders",[ck,pend_cookie("",0)]); return True
def redirect(s,loc,extra=()): return s.send(303,"",hdr=[("Location",G["BASE"]+loc)]+list(extra))
def hidden_csrf(s): return f'<input type=hidden name=csrf value="{esc(s._csrf)}">'
# ---------- pages ----------
def pg_feed(s,u):
    with db() as c:
        ann=next(ch for ch in c.execute("SELECT * FROM channels WHERE kind='announce'"))
        ms=c.execute("SELECT m.*,u.display,u.role FROM messages m JOIN users u ON u.id=m.user_id WHERE channel_id=? AND hidden=0 ORDER BY m.id DESC LIMIT 8",(ann["id"],)).fetchall()
        evs=c.execute("SELECT * FROM events WHERE substr(COALESCE(end,start),1,10)>=? ORDER BY start LIMIT 5",(dt.date.today().isoformat(),)).fetchall()
        chs=visible_channels(c,u); un=unread(c,u,chs)
        post=""
        if can_post(c,u,ann): post=f'<form class=f method=post action="{G["BASE"]}/leaders/messages/{ann["id"]}">{hidden_csrf(s)}<label>Post an announcement <textarea name=body rows=2 maxlength=4000 required></textarea></label><button>Post</button></form>'
        a="".join(f'<div class=msg><span class=who>{esc(m["display"])}</span><span class=ts>{fmt_ts(m["created"])}</span><div>{esc(m["body"])}</div></div>' for m in ms) or "<p><i>No announcements yet.</i></p>"
        e="".join(f'<div class=evl><span class=evd>{esc(fmt_ev(x).split(",")[0]+","+fmt_ev(x).split(",")[1])}</span><div><b>{esc(x["title"])}</b> <span class="chip c-{esc(x["category"])}">{esc(x["category"])}</span><br><small>{esc(x["location"])}</small></div></div>' for x in evs)
        nu="".join(f'<li><a href="{G["BASE"]}/leaders/messages/{ch["id"]}">{esc(ch["name"])}</a> <span class=badge>{un[ch["id"]]}</span></li>' for ch in chs if un[ch["id"]])
        body=f'{YPT}<div class=box><h3>📣 Announcements</h3>{post}{a}</div><div class=box><h3>📅 Coming up</h3>{e}<p><a href="{G["BASE"]}/leaders/calendar?view=list">Full calendar →</a></p></div>'+(f'<div class=box><h3>💬 Unread</h3><ul>{nu}</ul></div>' if nu else "")
        return shell(s,u,"feed",body,c)
def pg_messages(s,u,cid=None,err=""):
    B=G["BASE"]
    with db() as c:
        chs=visible_channels(c,u); un=unread(c,u,chs)
        def row(ch):
            lm=c.execute("SELECT m.body,m.created,m.hidden,u.display FROM messages m JOIN users u ON u.id=m.user_id WHERE channel_id=? ORDER BY m.id DESC LIMIT 1",(ch["id"],)).fetchone()
            pv=("[hidden]" if lm["hidden"] else (lm["display"].split()[0]+": "+lm["body"].replace("\n"," ")))[:90] if lm else ("Pinned · everyone in the troop" if ch["kind"]=="everyone" else "No messages yet")
            ini="456" if ch["kind"]=="everyone" else ("📣" if ch["kind"]=="announce" else "".join(w[0] for w in ch["name"].split()[:2]).upper())
            tm=short_ts(lm["created"]) if lm else ""
            n=un[ch["id"]]
            return f'<a class="crow{" unr" if n else ""}" href="{B}/leaders/messages/{ch["id"]}"><span class="av av-{esc(ch["kind"])}">{esc(ini)}</span><span class=cm><span class=cn><b>{"📌 " if ch["kind"]=="everyone" else ""}{esc(ch["name"])}</b><small>{tm}</small></span><span class=cp><span>{esc(pv)}</span>{f"<span class=ub>{n}</span>" if n else ""}</span></span></a>'
        lst="".join(row(ch) for ch in chs)
        if cid is None:
            newf=""
            if u["role"] in ADULT:
                people=c.execute("SELECT id,display,role FROM users WHERE active=1 AND id!=? ORDER BY role,display",(u["id"],)).fetchall()
                boxes="".join(f'<label style="font-weight:normal"><input type=checkbox name=m value="{p["id"]}"> {esc(p["display"])} <small>({esc(p["role"])})</small></label>' for p in people)
                newf=f'<details class=box{" open" if err else ""}><summary><b>+ New conversation</b></summary><form class=f method=post action="{B}/leaders/messages/new">{hidden_csrf(s)}<label>Name <input name=name maxlength=80 required placeholder="e.g. Campout drivers"></label>{boxes or "<p>No other members yet.</p>"}<button>Create</button></form></details>'
            newf+=PUSH_UI+YPT
            return shell(s,u,"messages",f'{err}<div class="box chl">{lst or "<p>No channels.</p>"}</div>{newf}',c)
        ch=c.execute("SELECT * FROM channels WHERE id=?",(cid,)).fetchone()
        if not ch or not can_read(c,u,ch): return s.send(404,G["page"]("Not found","<h2>Not found</h2>"))
        ch=dict(ch); s._mtitle=ch["name"]; s._mback="/leaders/messages?list=1"; s._mcls="mthread"
        ms=c.execute("SELECT m.*,u.display,u.role FROM messages m JOIN users u ON u.id=m.user_id WHERE channel_id=? ORDER BY m.id DESC LIMIT 200",(cid,)).fetchall()[::-1]
        if ms: c.execute("INSERT INTO reads(user_id,channel_id,last_id) VALUES(?,?,?) ON CONFLICT(user_id,channel_id) DO UPDATE SET last_id=excluded.last_id",(u["id"],cid,ms[-1]["id"]))
        def one(m):
            if m["hidden"] and u["role"]!="admin": return '<div class="msg hid">[message hidden by an admin]</div>'
            hb=f'<form class=inl method=post action="{B}/leaders/msg/{m["id"]}/hide" onsubmit="return confirm(\'Hide this message? It stays in the audit record.\')">{hidden_csrf(s)}<button>{"Unhide" if m["hidden"] else "Hide"}</button></form>' if u["role"]=="admin" else ""
            mine=m["user_id"]==u["id"]; who="" if mine else '<span class=who>'+esc(m["display"])+'</span><span class=rl>'+esc(m["role"])+'</span>'
            return f'<div class="msg{" hid" if m["hidden"] else ""}{" mine" if mine else ""}"><div class=mh>{who}<span class=ts>{fmt_ts(m["created"])}</span> {hb}</div><div class=bub>{esc(m["body"])}</div></div>'
        th="".join(one(m) for m in ms) or "<p><i>No messages yet.</i></p>"
        mem=""
        if ch["kind"]=="group": mem="<p><small>Members: "+", ".join(esc(r["display"]+" ("+r["role"]+")") for r in c.execute("SELECT u.display,u.role FROM channel_members cm JOIN users u ON u.id=cm.user_id WHERE channel_id=? ORDER BY u.display",(cid,)))+"</small></p>"
        pf=f'<form class="f composer" method=post action="{B}/leaders/messages/{cid}">{hidden_csrf(s)}<textarea name=body rows=1 maxlength=4000 required placeholder="Write a message" enterkeyhint=send></textarea><button aria-label="Send">Send</button></form>'+COMPOSER_JS if can_post(c,u,ch) else "<p class=ro><i>Read-only for you.</i></p>"
        return shell(s,u,"messages",f'<div class=mdesk2><p><a href="{B}/leaders/messages?list=1">← All channels</a></p><h2>{"📌 " if ch["kind"]=="everyone" else ""}{esc(ch["name"])}</h2></div>{ev_info(s,c,u,ch)}{mem}{err}<div class="box thread">{th}</div>{pf}<div class=mdesk>{PUSH_UI if ch["kind"]=="everyone" else ""}</div>',c)
RSVP_NOTE='<p class=rsvpn>&#9989; <b>RSVP in the Stack App.</b> This calendar is for viewing only.</p>'
def cal_html(s,c,q,base,lead,err=""):
    """Calendar body. base='/calendar' (public, read-only) or '/leaders/calendar' (leaders can add/edit)."""
    B=G["BASE"]; today=dt.date.today()
    eid=q.get("event",[None])[0]
    if eid and eid.isdigit():
        e=c.execute("SELECT * FROM events WHERE id=?",(int(eid),)).fetchone()
        if not e: return None
        ed=""
        if lead: ed='<details class=box'+(" open" if err else "")+'><summary><b>Edit event</b></summary>'+evform(s,e)+f'<form class=inl method=post action="{B}/leaders/events/{e["id"]}/delete" onsubmit="return confirm(\'Delete this event?\')">{hidden_csrf(s)}<button>Delete event</button></form></details>'
        return f'<p><a href="{B}{base}">&larr; Calendar</a></p><h2>{esc(e["title"])}</h2>{err}<div class=box><p><b>{esc(fmt_ev(e))}</b> <span class="chip c-{esc(e["category"])}">{esc(e["category"])}</span><br>{esc(e["location"])}</p><p style="white-space:pre-wrap">{esc(e["description"])}</p>{RSVP_NOTE}</div>{ed}'
    view=q.get("view",["month"])[0]
    top=f'<p class=caltop><a class="tab{" on" if view!="list" else ""}" href="{B}{base}">Month</a> <a class="tab{" on" if view=="list" else ""}" href="{B}{base}?view=list">List</a> &middot; <a href="{B}/calendar.ics">&#128229; Subscribe / export (.ics)</a></p>'+RSVP_NOTE
    add=f'<details class=box{" open" if err else ""}><summary><b>+ Add event</b></summary>{evform(s,None)}</details>' if lead else ""
    if view=="list":
        evs=c.execute("SELECT * FROM events WHERE substr(COALESCE(end,start),1,10)>=? ORDER BY start",(today.isoformat(),)).fetchall()
        body="".join(f'<div class=evl>{dchip(e)}<div><span class="chip c-{esc(e["category"])}">{esc(e["category"])}</span> <a href="{B}{base}?event={e["id"]}"><b>{esc(e["title"])}</b></a><br><small>{esc(fmt_ev(e))} &middot; {esc(e["location"])}</small></div></div>' for e in evs)
        return f'{top}{err}{add}<div class=box>{body or "<p>No upcoming events.</p>"}</div>'
    m=q.get("m",[today.strftime("%Y-%m")])[0]
    try: y,mo=map(int,m.split("-")); first=dt.date(y,mo,1)
    except Exception: first=today.replace(day=1); y,mo=first.year,first.month
    prev=(first-dt.timedelta(days=1)).strftime("%Y-%m"); nxt=(first+dt.timedelta(days=32)).strftime("%Y-%m")
    weeks=_cal.Calendar(6).monthdatescalendar(y,mo)
    evs=c.execute("SELECT * FROM events WHERE substr(start,1,10)<=? AND substr(COALESCE(end,start),1,10)>=? ORDER BY start",(weeks[-1][-1].isoformat(),weeks[0][0].isoformat())).fetchall()
    rows=""
    for w in weeks:
        rows+="<tr>"
        for d in w:
            ds=d.isoformat(); es="".join(f'<a class="ev c-{esc(e["category"])}" href="{B}{base}?event={e["id"]}" title="{esc(e["title"])}">{esc(e["title"])}</a>' for e in evs if e["start"][:10]<=ds<=(e["end"] or e["start"])[:10])
            rows+=f'<td class="{"o" if d.month!=mo else ""}{" t" if d==today else ""}"><span class=dn>{d.day}</span>{es}</td>'
        rows+="</tr>"
    grid=f'<h3 style="display:flex;justify-content:space-between"><a href="{B}{base}?m={prev}">&lsaquo;</a>{first.strftime("%B %Y")}<a href="{B}{base}?m={nxt}">&rsaquo;</a></h3><table class=cal><tr>'+"".join(f"<th>{x}</th>" for x in ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"])+f'</tr>{rows}</table>'
    return f'{top}{err}{add}<div class=box>{grid}</div>'
def pg_calendar(s,u,q,err=""):
    with db() as c:
        b=cal_html(s,c,q,"/leaders/calendar",True,err)
        if b is None: return s.send(404,G["page"]("Not found","<h2>Not found</h2>"))
        s._mtitle="Calendar admin"; return shell(s,u,"calendar",'<h2 class=mdesk>Calendar admin</h2><p class=mdesk style="font-size:.9em">Add and edit troop events here. They appear on the <a href="'+G["BASE"]+'/calendar">public calendar</a> and its .ics feed right away, so keep names and personal details out of titles and descriptions.</p>'+b,c)
def pg_public_calendar(s,q):
    s._csrf=""
    with db() as c: b=cal_html(s,c,q,"/calendar",False)
    if b is None: return s.send(404,G["page"]("Not found","<h2>Not found</h2>"))
    return s.send(200,G["page"]("Calendar",f'<style>{CSS}.rsvpn{{background:rgba(255,210,0,.35);border-left:5px solid #ffd200;border-radius:8px;padding:8px 12px;margin:8px 0}}</style><h2>Troop Calendar</h2>'+b,icon="calendar"),hdr=[("Cache-Control","public, max-age=300")])
def evform(s,e):
    B=G["BASE"]; e=dict(e) if e else {"title":"","start":"","end":"","allday":0,"location":"","description":"","category":"meeting"}
    act=f'{B}/leaders/events/{e["id"]}' if e.get("id") else f'{B}/leaders/events/new'
    sd=e["start"][:10]; st=e["start"][11:16] if len(e["start"])>10 else ""; edd=(e["end"] or "")[:10]; et=(e["end"] or "")[11:16]
    opts="".join(f'<option{" selected" if c_==e["category"] else ""}>{c_}</option>' for c_ in CATS)
    return f'''<form class=f method=post action="{act}">{hidden_csrf(s)}<label>Title <input name=title maxlength=120 required value="{esc(e["title"])}"></label>
<label>Category <select name=category>{opts}</select></label><label>Start date <input type=date name=sdate required value="{esc(sd)}"></label><label>Start time (blank = all day) <input type=time name=stime value="{esc(st)}"></label>
<label>End date <input type=date name=edate value="{esc(edd)}"></label><label>End time <input type=time name=etime value="{esc(et)}"></label><label>Location <input name=location maxlength=200 value="{esc(e["location"])}"></label>
<label>Description <textarea name=description rows=3 maxlength=4000>{esc(e["description"])}</textarea></label><button>{"Save changes" if e.get("id") else "Add event"}</button></form>'''
def parse_event(f):
    t=str(f.get("title","")).strip()[:120]; cat=f.get("category"); sd=f.get("sdate",""); st=f.get("stime",""); ed=f.get("edate","") or sd; et=f.get("etime","")
    if not t or cat not in CATS: return None,"Title and category are required."
    try:
        dt.date.fromisoformat(sd); dt.date.fromisoformat(ed)
        if st: dt.time.fromisoformat(st)
        if et: dt.time.fromisoformat(et)
    except Exception: return None,"Invalid date or time."
    allday=0 if st else 1; start=sd+("T"+st if st else ""); end=ed+("T"+(et or st) if st else "")
    if end<start: return None,"End must be after start."
    return dict(title=t,category=cat,start=start,end=end,allday=allday,location=str(f.get("location",""))[:200],description=str(f.get("description",""))[:4000]),None
def ics(c,u):
    def esc_i(v): return str(v or "").replace("\\","\\\\").replace(";","\\;").replace(",","\\,").replace("\n","\\n")
    L=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Troop 456//Calendar//EN","X-WR-CALNAME:Troop 456","X-WR-TIMEZONE:America/New_York",
       "BEGIN:VTIMEZONE","TZID:America/New_York","BEGIN:DAYLIGHT","TZOFFSETFROM:-0500","TZOFFSETTO:-0400","DTSTART:19700308T020000","RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU","TZNAME:EDT","END:DAYLIGHT",
       "BEGIN:STANDARD","TZOFFSETFROM:-0400","TZOFFSETTO:-0500","DTSTART:19701101T020000","RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU","TZNAME:EST","END:STANDARD","END:VTIMEZONE"]
    stamp=dt.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    for e in c.execute("SELECT * FROM events ORDER BY start"):
        L+=["BEGIN:VEVENT",f"UID:t456-event-{e['id']}@troop456",f"DTSTAMP:{stamp}"]
        if e["allday"]:
            L+=[f"DTSTART;VALUE=DATE:{e['start'][:10].replace('-','')}",f"DTEND;VALUE=DATE:{(dt.date.fromisoformat((e['end'] or e['start'])[:10])+dt.timedelta(days=1)).strftime('%Y%m%d')}"]
        else:
            f_=lambda x: x.replace("-","").replace(":","")+"00"
            L+=[f"DTSTART;TZID=America/New_York:{f_(e['start'])}",f"DTEND;TZID=America/New_York:{f_(e['end'] or e['start'])}"]
        L+=[f"SUMMARY:{esc_i(e['title'])}",f"LOCATION:{esc_i(e['location'])}",f"DESCRIPTION:{esc_i(e['description'])}",f"CATEGORIES:{esc_i(e['category'])}","END:VEVENT"]
    return "\r\n".join(L+["END:VCALENDAR"])+"\r\n"
def pg_admin(s,u,msg=""):
    B=G["BASE"]
    with db() as c:
        us=c.execute("SELECT * FROM users ORDER BY active DESC,role,display").fetchall()
        def acts(r):
            h=hidden_csrf(s); a=f'<form class=inl method=post action="{B}/leaders/admin/user/{r["id"]}/reset">{h}<button>Reset password</button></form>'
            if r["id"]!=u["id"]: a+=f'<form class=inl method=post action="{B}/leaders/admin/user/{r["id"]}/toggle">{h}<button>{"Deactivate" if r["active"] else "Activate"}</button></form>'
            if r["id"]!=u["id"] and r["role"]!="admin": a+=f'<form class=inl method=post action="{B}/leaders/admin/user/{r["id"]}/delete" onsubmit="return confirm(\'Permanently delete this account? Messages stay, attributed to the account.\')">{h}<button>Delete</button></form>'
            return a
        kidsmap={}
        rows="".join(f'<tr><td>{esc(r["display"])}<br><small>{esc(r["username"])}</small></td><td>{esc(r["role"])}{" · PLC" if r["plc"] else ""}</td><td>{esc(r["patrol"] or "")}</td><td>{"active" if r["active"] else "inactive"}{"<br><small>must change pw</small>" if r["must_change"] and r["pw"] else ""}{"<br><small>no password yet</small>" if not r["pw"] else ""}{("<br><small>parent of "+esc(", ".join(kidsmap.get(r["display"],[])))+"</small>") if kidsmap.get(r["display"]) else ""}</td><td>{acts(r)}</td></tr>' for r in us)
        ropt="".join(f"<option>{x}</option>" for x in ["leader","committee","admin"]); popt="<option value=''>(none)</option>"+"".join(f"<option>{x}</option>" for x in ["Fox","Buffalo","Moose","Raccoon"])
        par=sco=""
        au="".join(f'<tr><td>{fmt_ts(a["ts"])}</td><td>{esc(a["display"] or "system")}</td><td>{esc(a["action"])}</td><td>{esc(a["detail"])}</td></tr>' for a in c.execute("SELECT a.*,u.display FROM audit a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 60"))
        h=hidden_csrf(s)
        reqs=c.execute("SELECT * FROM account_requests WHERE status='pending' ORDER BY ts").fetchall()
        rq="".join(f'''<div class=box><b>{esc(r["name"])}</b>, {esc(REQ_ROLES.get(r["role"],r["role"]))} · <small>{esc(r["email"])} · {fmt_ts(r["ts"])}</small>{("<br>Scout: "+esc(r["scout_name"])) if r["scout_name"] else ""}{("<br><i>"+esc(r["note"])+"</i>") if r["note"] else ""}{"<br><small>Chose their own password; approval activates it and signs in their device.</small>" if r["pw"] else ""}
<form class="f inl" method=post action="{B}/leaders/admin/request/{r["id"]}/approve">{h}<input name=username required pattern="[a-z0-9._-]{{2,40}}" value="{esc(r["want_user"] or re.sub(r"[^a-z0-9.]","",r["name"].lower().replace(" ",".")) [:40])}" style="display:inline;width:auto"> <select name=role style="display:inline;width:auto"><option value=leader>leader (SM/ASM)</option><option value=committee>committee</option></select> <button>Approve &amp; create account</button></form>
<form class=inl method=post action="{B}/leaders/admin/request/{r["id"]}/reject" onsubmit="return confirm('Reject this request?')">{h}<button>Reject</button></form></div>''' for r in reqs)
        body=f'''{msg}<h2>Account requests{(" <span class=badge>"+str(len(reqs))+"</span>") if reqs else ""}</h2>{rq or "<p><i>No pending requests.</i></p>"}<h2>Accounts</h2><table class=ut><tr><th>Name</th><th>Role</th><th>Patrol</th><th>Status</th><th>Actions</th></tr>{rows}</table>
<details class=box><summary><b>+ Create account</b></summary><form class=f method=post action="{B}/leaders/admin/user/new">{h}<label>Full name <input name=display required maxlength=80></label><label>Username <input name=username required maxlength=40 pattern="[A-Za-z0-9._-]+"></label>
<label>Email (optional) <input type=email name=email maxlength=120></label><label>Role <select name=role>{ropt}</select></label><button>Create (temporary password shown once)</button></form></details>
<h2>Audit log</h2><p><small>Email notifications: {esc(EMAIL_NOTIFY)} (placeholder, no email is ever sent).</small></p><table class=ut><tr><th>When</th><th>Who</th><th>Action</th><th>Detail</th></tr>{au}</table>'''
        return shell(s,u,"admin",body,c)
def pg_password(s,u,msg=""):
    B=G["BASE"]
    note='<p class=err>Please choose a new password before continuing.</p>' if u["must_change"] else ""
    body=f'<style>{CSS}</style><h2>Change password</h2>{note}{msg}<form class=f method=post action="{B}/leaders/password" style="max-width:380px">{hidden_csrf(s)}<label>Current password <input type=password name=old required autocomplete=current-password></label><label>New password (at least 8 characters) <input type=password name=new required minlength=8 autocomplete=new-password></label><label>Repeat new password <input type=password name=new2 required minlength=8 autocomplete=new-password></label><button>Change password</button></form>'
    return s.send(200,G["page"]("Members",body,True,icon="lock"),hdr=[("Cache-Control","no-store")])
# ---------- router ----------
def ev_info(s,c,u,ch):
    if ch["kind"]!="everyone": return ""
    B=G["BASE"]; out='<details class=ychip><summary>ⓘ Everyone in the troop can read this</summary><div class=ypt>Leaders, parents and Scouts can read this channel. All leaders can see every message (Youth Protection).</div></details>'
    blk=everyone_scout_block(c)
    if u["role"]=="scout" and blk: out+=f'<div class=ypt>{esc(blk)}</div>'
    if u["role"] in LEADER:
        muted=setting(c,"everyone_scouts_muted")=="1"
        out+=f'<form class=inl method=post action="{B}/leaders/messages/{ch["id"]}/scoutmute">{hidden_csrf(s)}<input type=hidden name=on value="{0 if muted else 1}"><button class="sbtn smallbtn" style="font-size:.85em;padding:4px 10px">{"Allow Scout posting" if muted else "Pause Scout posting"}</button></form>'
        if leaders_count(c)<2: out+='<p style="font-size:.85em"><i>Scouts are read-only here until two adult leaders are active.</i></p>'
    return out
def public_notes(): return [n for n in G["_load"]() if n.get("type")!="Committee" and not n.get("leaders_only")]
def pg_public_notes(s,q):
    B=G["BASE"]; flt=q.get("type",["All"])[0]; types=[t for t in G["NOTE_TYPES"] if t!="Committee"]
    ns=sorted(public_notes(),key=lambda n:(n["date"],n["created"]),reverse=True)
    if flt in types: ns=[n for n in ns if n["type"]==flt]
    tabs="".join(f'<a class="tab{" on" if (flt if flt in types else "All")==t else ""}" href="{B}/notes?type={urllib.parse.quote(t)}">{t}</a>' for t in ["All"]+types)
    rows=""
    for n in ns:
        f=""
        if n.get("stored"):
            ext=os.path.splitext(n["stored"])[1]
            v=f' <a href="{B}/notes/{n["id"]}/file?inline=1" target=_blank rel=noopener>View</a> ·' if ext in G["INLINE_OK"] else ""
            f=f'<div class=nf>&#128206; {esc(n["filename"])} ·{v} <a href="{B}/notes/{n["id"]}/file">Download</a></div>'
        t=f'<details><summary>Notes</summary><pre class=nt>{esc(n["text"])}</pre></details>' if n.get("text") else ""
        rows+=f'<div class=note><div class=nh><span class="nb nb{G["NOTE_TYPES"].index(n["type"])}">{esc(n["type"])}</span> <b>{esc(n["title"])}</b> <span class=nd>{esc(n["date"])}</span></div>{t}{f}</div>'
    body=f'<style>{G["NOTES_CSS"]}</style><section id=notes><h2>Scribe\'s Notes</h2><p>Notes from Patrol Leaders\' Council and troop meetings, posted by our Scribe. Read-only. Committee notes are kept in the Adult Leaders area.</p><div class=tabs>{tabs}</div>{rows or "<p><i>No notes posted yet.</i></p>"}</section>'
    return s.send(200,G["page"]("Scribe's Notes",body,icon="book"),hdr=[("Cache-Control","public, max-age=120")])
def public_note_file(s,nid,inline):
    n=next((x for x in public_notes() if x["id"]==nid and x.get("stored")),None)
    if not n: return s.send(404,G["page"]("Not found","<h2>Not found</h2>"))
    ext=os.path.splitext(n["stored"])[1]; fp=os.path.join(G["NOTES_DIR"],n["stored"])
    if not os.path.isfile(fp): return s.send(404,"Not found","text/plain")
    disp=("inline" if inline and ext in G["INLINE_OK"] else "attachment")+'; filename="'+n["filename"].replace('"','')+'"'
    return s.send(200,open(fp,"rb").read(),G["NOTE_EXT"][ext],hdr=[("Content-Disposition",disp),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","sandbox"),("Cache-Control","public, max-age=300")])
def route(s,method):
    p=urllib.parse.urlparse(s.path); path=p.path; q=urllib.parse.parse_qs(p.query); B=G["BASE"]
    if path=="/private": return redirect(s,"/leaders") or True
    if path=="/internal/scout-auth":  # 2026-11-11: Scout Portal leader sign-in (docker network only)
        import scout_sso; return scout_sso.handle(s,method)
    if path in ("/logout","/leaders/logout"):
        for part in (s.headers.get("Cookie") or "").split(";"):
            k,_,v=part.strip().partition("=")
            if k=="t456s" and v:
                with db() as c: c.execute("DELETE FROM sessions WHERE th=?",(_th(v),))
        redirect(s,"/",[cookie(s,"",0)]); return True
    if path=="/members" or path.startswith("/members/"):  # renamed to Adult Leaders
        loc=B+"/leaders"+path[len("/members"):]+("?"+p.query if p.query else "")
        return s.send(301 if method=="GET" else 308,"",hdr=[("Location",loc)]) or True
    if path in ("/leaders/calendar.ics","/calendar.ics") and method=="GET":
        if path!="/calendar.ics": return redirect(s,"/calendar.ics") or True
        with db() as c: s.send(200,ics(c,None).encode(),"text/calendar; charset=utf-8",hdr=[("Content-Disposition","inline; filename=troop456.ics"),("Cache-Control","public, max-age=900")]); return True
    if path=="/calendar" and method=="GET": return pg_public_calendar(s,q) or True
    if path in ("/notes","/notes/") and method=="GET": return pg_public_notes(s,q) or True
    m=re.fullmatch(r"/notes/([0-9a-f]{16})/file",path)
    if m and method=="GET": return public_note_file(s,m.group(1),"inline" in q) or True
    if path in ("/events","/events/"): return redirect(s,"/calendar?view=list") or True
    if path=="/leaders/binders" or path.startswith("/leaders/binders/"): return redirect(s,"/binder"+path[len("/leaders/binders"):]) or True
    if path=="/login": return redirect(s,"/leaders/login"+("?"+p.query if p.query else "")) or True
    if path.startswith(("/api/push/","/leaders/messages","/leaders/msg/")):  # chat & push removed; message records retained in DB only
        if path=="/leaders/messages" and method=="GET": return redirect(s,"/leaders/calendar") or True
        return s.send(404,G["page"]("Not found","<h2>Not found</h2>")) or True
    if method=="GET" and path!="/leaders/pending" and not path.startswith(("/leaders/calendar.ics",)) and not current(s) and pending_check(s,path,method): return True
    if not (path=="/leaders" or path.startswith("/leaders/")): return False
    if path=="/leaders/whoami":
        u=current(s); pr=None if u else pend_read(s); s.send(200,json.dumps({"li":bool(u),"pending":bool(pr and pr[1])}),"application/json",hdr=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")]); return True
    if path=="/leaders/request":
        if method=="GET": return request_page(s) or True
        ip=s.headers.get("CF-Connecting-IP") or s.client_address[0]; f=form(s,8192) or {}; v,_=req_token(s)
        if not hmac.compare_digest(str(f.get("csrf","")),req_csrf(v)): return request_page(s,'<p class=err>Form expired. Please try again.</p>',403) or True
        if f.get("website"): return request_page(s,'<p class=ok>Thanks! A troop leader will review your request.</p>',200,True) or True
        if req_ratelimited(ip): return request_page(s,'<p class=err>Too many requests. Please try again later.</p>',429) or True
        name=str(f.get("name","")).strip()[:80]; email=str(f.get("email","")).strip()[:120]; role=f.get("role")
        if not name or role not in REQ_ROLES or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email): return request_page(s,'<p class=err>Please enter your name, a valid email and your role.</p>',400) or True
        wu=str(f.get("want_user","")).strip().lower(); pw=str(f.get("pw",""))
        if not re.fullmatch(r"[a-z0-9._-]{2,40}",wu): return request_page(s,'<p class=err>Usernames are 2 to 40 letters, numbers, dots, dashes or underscores.</p>',400) or True
        if len(pw)<PW_MIN or pw!=f.get("pw2"): return request_page(s,'<p class=err>Passwords must match and be at least 8 characters.</p>',400) or True
        with _flock: _rq.setdefault(ip,[]).append(time.time())
        tok=secrets.token_urlsafe(32)
        with db() as c:
            if c.execute("SELECT 1 FROM users WHERE username=?",(wu,)).fetchone(): return request_page(s,'<p class=err>That username is taken. Please choose another.</p>',400) or True
            cur=c.execute("INSERT INTO account_requests(ts,name,email,role,scout_name,note,pw,want_user,dev_th,src) VALUES(?,?,?,?,?,?,?,?,?,?)",(int(time.time()),name,email,role,str(f.get("scout_name","")).strip()[:80],str(f.get("note","")).strip()[:500],hash_pw(pw),wu,_th(tok),"pwa" if is_pwa(f.get("src")) else "web")); audit(c,None,"account_requested",f"{name} ({role})")
        return pending_page(s,"pending",[pend_cookie(pend_sign(cur.lastrowid,tok),PENDING_DAYS*86400)]) or True
    if path=="/leaders/pending":
        if pending_check(s,path,method): return True
        return redirect(s,"/leaders") or True
    if path=="/leaders/login":
        if method=="GET": return login_page(s,nxt=q.get("next",[""])[0],src=q.get("source",[""])[0]) or True
        f=form(s,8192) or {}; un=str(f.get("username","")).strip().lower(); ip=s.headers.get("CF-Connecting-IP") or s.client_address[0]
        keys=["ip:"+ip,"u:"+un]
        if ratelimited(keys): time.sleep(1); login_page(s,'<p class=err>Too many failed attempts. Please wait 15 minutes and try again.</p>',429); return True
        with db() as c:
            r=c.execute("SELECT * FROM users WHERE username=? AND active=1",(un,)).fetchone()
            if not r or not r["pw"] or not check_pw(str(f.get("password","")),r["pw"]):
                fail(keys); audit(c,r["id"] if r else None,"login_failed",un[:40]); time.sleep(1); login_page(s,'<p class=err>Incorrect username or password.</p>',401,f.get("next",""),f.get("src","")); return True
            pers=is_pwa(f.get("src")) or "source=pwa" in str(f.get("next","")); ck=new_session(c,r["id"],pers); audit(c,r["id"],"login","app (90-day)" if pers else "browser")
        redirect(s,"/leaders/password" if r["must_change"] else (safe_next(f.get("next")) or "/leaders"),[ck]); return True
    u=current(s)
    if not u:
        if method=="GET":
            nx=path+("?"+p.query if p.query else "") if path not in ("/leaders","/leaders/") else "/leaders"+("?source=pwa" if "source=pwa" in p.query else "")
            redirect(s,"/leaders/login?next="+urllib.parse.quote(nx,safe="")+("&source=pwa" if "source=pwa" in p.query else ""))
        else: s.send(403,G["page"]("Members","<h2>Please sign in</h2>"))
        return True
    if not u["must_change"]:
        import leaders as L
        if L.route_pre3(s,u,path,method): return True
    f={}
    if method=="POST" and not path.startswith("/leaders/notes"):
        f=form(s)
        if f is None or not ok_csrf(s,f): s.send(403,G["page"]("Members","<h2>Form expired</h2><p>Please go back, reload the page and try again.</p>")); return True
    if path=="/leaders/password":
        if method=="GET": return pg_password(s,u) or True
        if not check_pw(str(f.get("old","")),u["pw"] or ""): return pg_password(s,u,'<p class=err>Current password is incorrect.</p>') or True
        n=str(f.get("new",""))
        if len(n)<PW_MIN or n!=f.get("new2"): return pg_password(s,u,'<p class=err>New passwords must match and be at least 8 characters.</p>') or True
        with db() as c: c.execute("UPDATE users SET pw=?,must_change=0 WHERE id=?",(hash_pw(n),u["id"])); c.execute("DELETE FROM settings WHERE k='temp_pw_uid' AND v=?",(str(u["id"]),)); c.execute("DELETE FROM sessions WHERE user_id=? AND csrf!=?",(u["id"],s._csrf)); audit(c,u["id"],"password_changed","")
        return redirect(s,"/leaders") or True
    if u["must_change"]: return redirect(s,"/leaders/password") or True
    s._is_admin=u["role"]=="admin"
    if path.startswith("/leaders/notes"): return False  # handled by site.py notes code (auth patched below)
    import leaders as L, phase2
    if phase2.route(s,u,path,method,q,f): return True
    import payments
    if payments.route(s,u,path,method,q,f): return True
    if L.route4(s,u,path,method,q,f): return True
    if path=="/leaders/calendar": return pg_calendar(s,u,q) or True
    m=re.fullmatch(r"/leaders/events/(new|\d+)(/delete)?",path)
    if m and method=="POST":
        if u["role"] not in LEADER: return s.send(403,"Forbidden","text/plain") or True
        with db() as c:
            if m.group(2):
                c.execute("DELETE FROM events WHERE id=?",(int(m.group(1)),)); audit(c,u["id"],"event_deleted",m.group(1)); c.commit(); return redirect(s,"/leaders/calendar") or True
            ev,e=parse_event(f)
            if e: return pg_calendar(s,u,q if m.group(1)=="new" else {"event":[m.group(1)]},f'<p class=err>{esc(e)}</p>') or True
            if m.group(1)=="new":
                cur=c.execute("INSERT INTO events(title,start,end,allday,location,description,category,created_by,updated) VALUES(:title,:start,:end,:allday,:location,:description,:category,%d,%d)"%(u["id"],int(time.time())),ev); eid=cur.lastrowid; audit(c,u["id"],"event_created",f"#{eid} {ev['title']}")
            else:
                eid=int(m.group(1)); c.execute("UPDATE events SET title=:title,start=:start,end=:end,allday=:allday,location=:location,description=:description,category=:category,updated=%d WHERE id=%d"%(int(time.time()),eid),ev); audit(c,u["id"],"event_updated",f"#{eid}")
        return redirect(s,f"/leaders/calendar?event={eid}") or True
    if path.startswith("/leaders/admin"):
        if u["role"]!="admin": return s.send(403,G["page"]("Members","<h2>Admins only</h2>")) or True
        if path=="/leaders/admin" and method=="GET": return pg_admin(s,u) or True
        with db() as c:
            if path=="/leaders/admin/user/new":
                un=str(f.get("username","")).strip().lower(); role=f.get("role"); disp=str(f.get("display","")).strip()[:80]
                if not re.fullmatch(r"[a-z0-9._-]{2,40}",un) or role not in ROLES or not disp: return pg_admin(s,u,'<p class=err>Check the name, username (letters, numbers, . _ -) and role.</p>') or True
                if c.execute("SELECT 1 FROM users WHERE username=?",(un,)).fetchone(): return pg_admin(s,u,'<p class=err>That username is taken.</p>') or True
                pw=temp_pw(); pat=f.get("patrol") or None
                c.execute("INSERT INTO users(username,display,email,role,pw,must_change,active,patrol,plc,ics_token,created) VALUES(?,?,?,?,?,1,1,?,?,?,?)",(un,disp,str(f.get("email",""))[:120] or None,role,hash_pw(pw),pat if pat in ("Fox","Buffalo","Moose","Raccoon") else None,1 if f.get("plc") else 0,secrets.token_urlsafe(24),int(time.time())))
                audit(c,u["id"],"user_created",f"{un} ({role})"); c.commit()
                return pg_admin(s,u,f'<p class=ok>Created <b>{esc(un)}</b>. Temporary password (shown once, give it to them in person): <code>{esc(pw)}</code></p>') or True
            m=re.fullmatch(r"/leaders/admin/user/(\d+)/(reset|toggle|delete)",path)
            if m:
                uid=int(m.group(1)); r=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
                if not r: return pg_admin(s,u,'<p class=err>No such user.</p>') or True
                if m.group(2)=="reset":
                    pw=temp_pw(); c.execute("UPDATE users SET pw=?,must_change=1,active=1 WHERE id=?",(hash_pw(pw),uid)); c.execute("DELETE FROM sessions WHERE user_id=?",(uid,)); audit(c,u["id"],"password_reset",r["username"]); c.commit()
                    return pg_admin(s,u,f'<p class=ok>Temporary password for <b>{esc(r["username"])}</b> (shown once): <code>{esc(pw)}</code></p>') or True
                if uid==u["id"]: return pg_admin(s,u,'<p class=err>You can\'t change your own account here.</p>') or True
                if m.group(2)=="toggle":
                    c.execute("UPDATE users SET active=? WHERE id=?",(0 if r["active"] else 1,uid)); c.execute("DELETE FROM sessions WHERE user_id=?",(uid,)); audit(c,u["id"],"user_deactivated" if r["active"] else "user_activated",r["username"])
                elif r["role"]!="admin":
                    c.execute("DELETE FROM sessions WHERE user_id=?",(uid,)); c.execute("DELETE FROM channel_members WHERE user_id=?",(uid,)); c.execute("DELETE FROM reads WHERE user_id=?",(uid,))
                    if c.execute("SELECT 1 FROM messages WHERE user_id=?",(uid,)).fetchone(): c.execute("UPDATE users SET active=0,pw=NULL WHERE id=?",(uid,)); audit(c,u["id"],"user_deactivated_has_messages",r["username"])
                    else: c.execute("DELETE FROM users WHERE id=?",(uid,)); audit(c,u["id"],"user_deleted",r["username"])
                c.commit(); return redirect(s,"/leaders/admin") or True
            m=re.fullmatch(r"/leaders/admin/request/(\d+)/(approve|reject)",path)
            if m:
                r=c.execute("SELECT * FROM account_requests WHERE id=? AND status='pending'",(int(m.group(1)),)).fetchone()
                if not r: return pg_admin(s,u,'<p class=err>Request not found or already handled.</p>') or True
                if m.group(2)=="reject":
                    c.execute("UPDATE account_requests SET status='rejected',decided_by=?,decided_at=? WHERE id=?",(u["id"],int(time.time()),r["id"])); audit(c,u["id"],"request_rejected",r["name"]); c.commit(); return pg_admin(s,u,'<p class=ok>Request rejected.</p>') or True
                un=str(f.get("username","")).strip().lower()
                if not re.fullmatch(r"[a-z0-9._-]{2,40}",un) or c.execute("SELECT 1 FROM users WHERE username=?",(un,)).fetchone(): return pg_admin(s,u,'<p class=err>Pick a different username (letters, numbers, . _ -; must be unused).</p>') or True
                role=f.get("role") if f.get("role") in ("leader","committee") else None
                if not role: return pg_admin(s,u,'<p class=err>Pick a role (leader or committee).</p>') or True
                own=bool(r["pw"]); pw=None if own else temp_pw()
                cur=c.execute("INSERT INTO users(username,display,email,role,pw,must_change,active,ics_token,created) VALUES(?,?,?,?,?,?,1,?,?)",(un,r["name"],r["email"],role,r["pw"] if own else hash_pw(pw),0 if own else 1,secrets.token_urlsafe(24),int(time.time())))
                c.execute("UPDATE account_requests SET pw=NULL WHERE id=?",(r["id"],))
                c.execute("UPDATE account_requests SET status='approved',decided_by=?,decided_at=?,user_id=? WHERE id=?",(u["id"],int(time.time()),cur.lastrowid,r["id"])); audit(c,u["id"],"request_approved",f"{r['name']} -> {un} ({role})"); c.commit()
                extra=""
                if own: return pg_admin(s,u,f'<p class=ok>Account <b>{esc(un)}</b> approved and active with the password they chose. Their device will sign in automatically on next launch.{extra}</p>') or True
                return pg_admin(s,u,f'<p class=ok>Account <b>{esc(un)}</b> created. Temporary password (shown once, give it to them in person or by phone): <code>{esc(pw)}</code>.{extra}</p>') or True
        return s.send(404,"Not found","text/plain") or True
    return s.send(404,G["page"]("Not found","<h2>Not found</h2>")) or True
# ---------- Web Push (RFC 8291 aes128gcm + RFC 8292 VAPID); payload never contains message text ----------
import base64, struct, urllib.request
def b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def ub64(t): t=str(t); return base64.urlsafe_b64decode(t+"="*(-len(t)%4))
VAPID_PUB=os.environ.get("T456_VAPID_PUBLIC",""); VAPID_PRIV=os.environ.get("T456_VAPID_PRIVATE",""); VAPID_SUB=os.environ.get("T456_VAPID_SUB","https://example.org")
PUSH_HOSTS=(".googleapis.com",".push.apple.com",".push.services.mozilla.com",".notify.windows.com")
def push_endpoint_ok(ep):
    u=urllib.parse.urlparse(str(ep))
    if os.environ.get("T456_PUSH_TEST_ENDPOINT") and str(ep).startswith(os.environ["T456_PUSH_TEST_ENDPOINT"]): return True  # local mock only
    return u.scheme=="https" and bool(u.hostname) and ("."+u.hostname).endswith(PUSH_HOSTS) and len(str(ep))<1024
def _vapid_header(ep):
    from cryptography.hazmat.primitives.asymmetric import ec; from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    u=urllib.parse.urlparse(ep); key=ec.derive_private_key(int.from_bytes(ub64(VAPID_PRIV),"big"),ec.SECP256R1())
    si=b64u(json.dumps({"typ":"JWT","alg":"ES256"},separators=(",",":")).encode())+"."+b64u(json.dumps({"aud":f"{u.scheme}://{u.netloc}","exp":int(time.time())+12*3600,"sub":VAPID_SUB},separators=(",",":")).encode())
    r,sg=decode_dss_signature(key.sign(si.encode(),ec.ECDSA(hashes.SHA256())))
    return f"vapid t={si}.{b64u(r.to_bytes(32,'big')+sg.to_bytes(32,'big'))}, k={VAPID_PUB}"
def push_encrypt(payload,p256dh,auth):
    from cryptography.hazmat.primitives.asymmetric import ec; from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF; from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    ua=ub64(p256dh); au=ub64(auth); eph=ec.generate_private_key(ec.SECP256R1())
    asp=eph.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
    sh=eph.exchange(ec.ECDH(),ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),ua))
    ikm=HKDF(hashes.SHA256(),32,au,b"WebPush: info\x00"+ua+asp).derive(sh); salt=secrets.token_bytes(16)
    cek=HKDF(hashes.SHA256(),16,salt,b"Content-Encoding: aes128gcm\x00").derive(ikm); nonce=HKDF(hashes.SHA256(),12,salt,b"Content-Encoding: nonce\x00").derive(ikm)
    return salt+struct.pack("!IB",4096,65)+asp+AESGCM(cek).encrypt(nonce,payload+b"\x02",None)
def push_send(sub,data):
    """Returns HTTP status (0 on network error)."""
    body=push_encrypt(json.dumps(data,separators=(",",":")).encode(),sub["p256dh"],sub["auth"])
    rq=urllib.request.Request(sub["endpoint"],data=body,method="POST",headers={"TTL":"86400","Urgency":"normal","Content-Encoding":"aes128gcm","Content-Type":"application/octet-stream","Authorization":_vapid_header(sub["endpoint"]),"Topic":data.get("tag","t456")[:32]})
    try:
        with urllib.request.urlopen(rq,timeout=10) as r: return r.status
    except urllib.error.HTTPError as e: return e.code
    except Exception: return 0
def push_new_message(cid,sender):
    if not (VAPID_PUB and VAPID_PRIV): return
    def job():
        try:
            c=db()
            try:
                ch=c.execute("SELECT * FROM channels WHERE id=?",(cid,)).fetchone()
                if not ch: return
                for uu in c.execute("SELECT DISTINCT u.* FROM users u JOIN push_subs p ON p.user_id=u.id WHERE u.active=1 AND u.id!=?",(sender,)).fetchall():
                    uu=dict(uu)
                    if not can_read(c,uu,ch): continue
                    data={"title":"Troop 456 Chat","body":"New message in "+ch["name"],"url":f'{G["BASE"]}/leaders/messages?c={cid}',"tag":f"t456-chat-{cid}","badge":int(sum(unread(c,uu).values()))}
                    for sb in c.execute("SELECT * FROM push_subs WHERE user_id=?",(uu["id"],)).fetchall():
                        st=push_send(sb,data)
                        if st in (404,410): c.execute("DELETE FROM push_subs WHERE id=?",(sb["id"],)); c.commit()
            finally: c.close()
        except Exception: pass
    threading.Thread(target=job,daemon=True).start()
def push_route(s,path,method):
    J=lambda code,o: s.send(code,json.dumps(o),"application/json",hdr=[("Cache-Control","no-store")])
    if method!="POST" or path not in ("/api/push/subscribe","/api/push/unsubscribe"): return J(404,{"ok":False})
    u=current(s)
    if not u: return J(401,{"ok":False,"error":"login"})
    hv=s.headers.get("X-CSRF")
    if hv is not None: okc=bool(s._csrf) and hmac.compare_digest(hv,s._csrf)
    else:  # service worker pushsubscriptionchange: SameSite cookie + strict same-origin check (subscribe only)
        host=s.headers.get("Host",""); org=("http" if not G["SECURE"] else "https")+"://"+host
        o=s.headers.get("Origin"); rf=s.headers.get("Referer") or ""
        okc=path.endswith("/subscribe") and bool(host) and ((o==org) if o else (rf==org or rf.startswith(org+"/")))
    if not okc: return J(403,{"ok":False,"error":"csrf"})
    try:
        n=int(s.headers.get("Content-Length",0)); j=json.loads(s.rfile.read(n).decode()) if 0<n<=8192 else {}
    except Exception: j={}
    sub=j.get("subscription") if isinstance(j.get("subscription"),dict) else j
    ep=str(sub.get("endpoint","")) if isinstance(sub,dict) else ""
    with db() as c:
        if path.endswith("/unsubscribe"):
            c.execute("DELETE FROM push_subs WHERE endpoint=? AND user_id=?",(ep,u["id"])); return J(200,{"ok":True})
        k=sub.get("keys") if isinstance(sub,dict) and isinstance(sub.get("keys"),dict) else {}
        try: okk=len(ub64(k.get("p256dh","")))==65 and len(ub64(k.get("auth","")))==16
        except Exception: okk=False
        if not push_endpoint_ok(ep) or not okk: return J(400,{"ok":False,"error":"bad subscription"})
        c.execute("INSERT INTO push_subs(user_id,endpoint,p256dh,auth,created,ua) VALUES(?,?,?,?,?,?) ON CONFLICT(endpoint) DO UPDATE SET user_id=excluded.user_id,p256dh=excluded.p256dh,auth=excluded.auth",(u["id"],ep,k["p256dh"],k["auth"],int(time.time()),(s.headers.get("User-Agent") or "")[:200]))
        audit(c,u["id"],"push_subscribed",urllib.parse.urlparse(ep).hostname or "")
    return J(200,{"ok":True})
PUSH_UI=r"""<div id=pushui class=box hidden><button type=button id=pushbtn class=sbtn>Turn on notifications</button> <span id=pushmsg style="font-size:.9em"></span></div>
<script>(function(){var ui=document.getElementById("pushui"),b=document.getElementById("pushbtn"),m=document.getElementById("pushmsg");
var vk=(document.querySelector("meta[name=t456-vapid]")||{}).content,ck=(document.querySelector("meta[name=t456-csrf]")||{}).content;
var ios=/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==="MacIntel"&&navigator.maxTouchPoints>1),sa=(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true;
var ok=window.isSecureContext&&"serviceWorker" in navigator&&"PushManager" in window&&"Notification" in window&&vk;
if(!ok){if(ios&&window.isSecureContext&&!sa&&vk){ui.hidden=false;b.hidden=true;m.textContent="To get chat notifications on iPhone or iPad (iOS 16.4 or later): tap Share, then Add to Home Screen, and open Troop 456 from your home screen."}return}
function k(s){s=s.replace(/-/g,"+").replace(/_/g,"/");s+="===".slice((s.length+3)%4);var r=atob(s),a=new Uint8Array(r.length);for(var i=0;i<r.length;i++)a[i]=r.charCodeAt(i);return a}
function post(u,o){return fetch(u,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json","X-CSRF":ck},body:JSON.stringify(o)}).then(function(r){if(!r.ok)throw 0})}
var B=document.querySelector("meta[name=t456-base]").content;
function set(on){b.textContent=on?"Turn off notifications":"Turn on notifications";m.textContent=on?"Notifications are on for this device.":(Notification.permission==="denied"?"Notifications are blocked in your settings.":"")}
ui.hidden=false;navigator.serviceWorker.ready.then(function(r){return r.pushManager.getSubscription()}).then(function(s){set(!!s)});
b.onclick=function(){b.disabled=true;navigator.serviceWorker.ready.then(function(r){return r.pushManager.getSubscription().then(function(s){
if(s)return post(B+"/api/push/unsubscribe",{endpoint:s.endpoint}).catch(function(){}).then(function(){return s.unsubscribe()}).then(function(){set(false)});
return Notification.requestPermission().then(function(p){if(p!=="granted"){set(false);return}
return r.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:k(vk)}).then(function(s){return post(B+"/api/push/subscribe",{subscription:s.toJSON()})}).then(function(){set(true)})})})}).catch(function(){m.textContent="Couldn't turn on notifications. Please try again."}).then(function(){b.disabled=false})}})()</script>"""
def install(ns):
    G.update(ns); init(ns["D"])
    H=ns["H"]
    def authed(s): u=current(s); return bool(u and not u["must_change"])
    def owner(s): u=current(s); return ("u%d"%u["id"] if u else "anon"),None
    def show_private(s,msg="",code=200):
        u=current(s); q=urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query); flt=q.get("type",["PLC"])[0]
        if flt not in ns["NOTE_TYPES"]+["All"]: flt="PLC"
        s._is_admin=bool(u and u["role"]=="admin")
        return shell(s,u,"notes",ns["notes_html"]("u%d"%u["id"],flt,msg,s._is_admin))
    H.authed=authed; H.owner=owner; H.show_private=show_private
