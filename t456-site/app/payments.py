"""Troop 456 Adult Leaders: "who has paid" payment tracker (leader-only).
Charges (campouts, dues, recharter, summer camp) come from the Scoutbook Payment Log only.
The website is read-only: no manual charge or payment entry. CSV export and a Scoutbook accounts tab.
A convenience list only: the Treasurer's bank records are the official record. Never sends email."""
import csv, io, re, sys, time, datetime as dt, html, urllib.parse
import app as A
import pay_sync as S
import zoneinfo
ET=zoneinfo.ZoneInfo("America/New_York")
def today(): return dt.datetime.now(ET).date()
esc=lambda v: html.escape(str(v if v is not None else ""))
TYPES=["Campout fee","Dues","Registration","Food","Other"]
METHODS=["Zelle","PayPal","Venmo","Check","Cash","Scout Account","Waived"]
PAYM=[m for m in METHODS if m!="Waived"]
FLT=("unpaid","paid","partial","waived")
NOTE='<p class=paynote><b>Note:</b> this tracker is a read-only convenience list from the Scoutbook Payment Log. The Treasurer\'s bank records are the official record of what has been paid. Change a charge or payment in Scoutbook, then re-run the import.</p>'
CSS=""".pay{color:#e8f1fa}
.pay .paynote{font-size:13px;color:#cfd8e3;margin:16px 0 4px;border-left:4px solid #ffd200;padding:6px 10px;background:rgba(10,18,32,.85);border-radius:8px}
.payst{display:inline-flex;align-items:center;gap:4px;border-radius:999px;padding:3px 11px;font:700 12.5px/1.3 var(--sans);white-space:nowrap;letter-spacing:.02em}
.payst.p-paid{background:#15803d;color:#fff}.payst.p-partial{background:#f59e0b;color:#231500}.payst.p-unpaid{background:#c8102e;color:#fff}.payst.p-waived{background:#6b7280;color:#fff}.payst.p-tbd{background:#1d4ed8;color:#fff}.payst.p-none{background:#334155;color:#fff}
.lpmain .pay .pb,.lpmain .pay button.pb{display:inline-flex!important;align-items:center;justify-content:center;gap:6px;width:auto!important;min-height:44px;box-sizing:border-box;margin:0!important;padding:9px 18px!important;border-radius:10px!important;font:700 15px/1.2 var(--sans)!important;text-decoration:none!important;cursor:pointer;background:linear-gradient(180deg,#dc1a3a,#a80c25)!important;color:#fff!important;border:2px solid #ffd200!important;box-shadow:0 2px 10px rgba(0,0,0,.45)!important;text-shadow:none!important;white-space:nowrap}
.lpmain .pay .pb:hover{filter:brightness(1.12)}.lpmain .pay .pb:focus-visible{outline:3px solid #fff;outline-offset:2px}
.lpmain .pay .pb.ok{background:linear-gradient(180deg,#1ea750,#13803b)!important;border-color:#bbf7d0!important}
.lpmain .pay .pb.gh{background:rgba(10,18,32,.92)!important;color:#ffe680!important;border:1px solid rgba(255,210,0,.7)!important;box-shadow:none!important}
.lpmain .pay .pb.dg{background:rgba(60,8,16,.92)!important;color:#fecaca!important;border:1px solid #f87171!important;box-shadow:none!important}
.lpmain .pay .pb.sm{min-height:38px;padding:6px 12px!important;font-size:13.5px!important}
.lpmain .pay .pb.big{font-size:17px!important;padding:12px 24px!important}
.lpmain .pay .pb[disabled]{opacity:.6;cursor:wait}
.pay .ptop{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin:2px 0 12px}
.pay .lead{margin:0;color:#e8f1fa;font-size:14.5px;max-width:46em;background:rgba(10,18,32,.8);padding:6px 10px;border-radius:8px}
.pay .sum{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:0 0 14px}
.pay .sc{background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.1);border-top:4px solid var(--c,#ffd200);border-radius:12px;padding:10px 14px;min-width:0}
.pay .sc span{display:block;font:700 12px var(--sans);letter-spacing:.06em;text-transform:uppercase;color:#e2e8f0}
.pay .sc b{display:block;font:700 25px var(--mono);color:#fff;margin:2px 0;overflow-wrap:anywhere}
.pay .sc small{display:block;color:#cfd8e3;font-size:12.5px}
.pay .pbar{position:relative;height:12px;border-radius:999px;background:rgba(255,255,255,.16);overflow:hidden;margin:6px 0 4px}
.pay .pbar i{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#ffd200,#22c55e);border-radius:999px}
.pay .pbox{background:rgba(10,18,32,.93);border:1px solid rgba(255,255,255,.13);border-radius:14px;padding:12px 16px;margin:0 0 12px}
.pay details.pbox>summary{cursor:pointer;font:700 16px var(--sans);color:#ffe680;min-height:40px;display:flex;align-items:center;gap:8px;list-style:none}
.pay details.pbox>summary::-webkit-details-marker,.pay details.pmore>summary::-webkit-details-marker{display:none}
.pay details.pbox>summary::before,.pay details.pmore>summary::before{content:"\\25B8";color:#ffd200}.pay details[open].pbox>summary::before,.pay details[open].pmore>summary::before{content:"\\25BE"}
.pay details.pbox.dz{border-color:rgba(248,113,113,.5)}.pay details.pbox.dz>summary{color:#fecaca}
.pay .help{color:#d5dee8;font-size:13.5px;margin:2px 0 8px}
.pay .warnbox{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;background:rgba(15,30,70,.94);border:1px solid #3b82f6;border-left:6px solid #3b82f6;border-radius:12px;padding:10px 14px;margin:0 0 12px;color:#dbeafe}
.pay .errbox{background:rgba(60,8,16,.94);border-left:6px solid #f87171;border-radius:10px;padding:10px 14px;margin:0 0 12px;color:#fecaca;font-weight:600}
.pay .clist{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:12px;margin:0 0 12px}
.pay a.cc{display:block;text-decoration:none;color:#e8f1fa;background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.13);border-left:6px solid var(--cl,#c8102e);border-radius:14px;padding:12px 14px}
.pay a.cc:hover,.pay a.cc:focus-visible{border-color:#ffd200;outline:none;box-shadow:0 0 0 2px rgba(255,210,0,.5)}
.pay .cc h4{margin:0;font:700 17px var(--sans);color:#fff}
.pay .cc .m2{font-size:13.5px;color:#d5dee8;margin:3px 0 6px}
.pay .r2{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:14px;flex-wrap:wrap}
.pay .go{color:#ffd200;font-weight:700}
.pay .chip{display:inline-block;border-radius:999px;padding:1px 9px;font:700 12px var(--sans);background:rgba(255,210,0,.16);color:#ffe680;border:1px solid rgba(255,210,0,.45);white-space:nowrap}
.pay .stick{position:sticky;top:0;z-index:20;background:rgba(7,14,26,.97);border:1px solid rgba(255,210,0,.6);border-radius:12px;padding:8px 14px;margin:0 0 12px;box-shadow:0 6px 18px rgba(0,0,0,.5)}
.pay .stick .l1{display:flex;flex-wrap:wrap;gap:4px 18px;align-items:baseline;justify-content:space-between;font-size:14px}
.pay .stick b.bg{font:700 20px var(--mono);color:#fff}
.pay .cnts{display:flex;flex-wrap:wrap;gap:6px}
.pay .tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 10px}
.pay .tools input[type=search]{flex:1 1 220px;max-width:360px;margin:0;min-height:44px;border-radius:10px;padding:8px 12px;font-size:15px;box-sizing:border-box}
.pay .fch{display:flex;flex-wrap:wrap;gap:6px}
.pay .fch a{display:inline-flex;align-items:center;min-height:40px;box-sizing:border-box;padding:4px 14px;border-radius:999px;background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.3);color:#e8f1fa;text-decoration:none;font:600 14px var(--sans)}
.pay .fch a.on{background:#ffd200;color:#2b1d00;border-color:#ffd200}
.pay .plist{display:flex;flex-direction:column;gap:8px;margin:0 0 12px}
.pay .prow{display:grid;grid-template-columns:minmax(160px,1.3fr) minmax(200px,1.1fr) 110px minmax(270px,1.5fr);grid-template-areas:"who num st act" "more more more more";gap:6px 14px;align-items:center;background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.13);border-left:6px solid var(--sc,#c8102e);border-radius:12px;padding:10px 14px;scroll-margin-top:170px}
.pay .prow[data-st=paid]{--sc:#16a34a}.pay .prow[data-st=partial]{--sc:#f59e0b}.pay .prow[data-st=waived]{--sc:#6b7280}.pay .prow[data-st=tbd]{--sc:#2563eb}
.pay .prow:target{box-shadow:0 0 0 3px #ffd200}.pay .prow[hidden]{display:none}
.pay .pwho{grid-area:who;min-width:0}.pay .pwho b{font-size:16px;color:#fff}.pay .pwho small{display:block;color:#cfd8e3;font-size:12.5px}.pay .pwho a{color:#ffe680}
.pay .pnum{grid-area:num;display:flex;gap:16px}.pay .pnum span{display:flex;flex-direction:column;font:600 15px var(--mono);color:#fff}.pay .pnum small{font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.06em;color:#cfd8e3}
.pay .pst{grid-area:st}.pay .pact{grid-area:act;display:flex;flex-wrap:wrap;gap:6px;align-items:center;justify-content:flex-end}
.pay .pact form{display:flex;gap:6px;align-items:center;margin:0}
.pay .pact select{width:auto;min-width:0;margin:0;min-height:44px;border-radius:10px;font-size:15px;padding:4px 8px}
.pay .pact .done{color:#d5dee8;font-size:13.5px}
.pay details.pmore{grid-area:more;border-top:1px dashed rgba(255,255,255,.2);padding-top:2px}
.pay details.pmore>summary{cursor:pointer;color:#ffe680;font-weight:600;font-size:14px;min-height:36px;display:flex;align-items:center;gap:6px;list-style:none}
.pay .mgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:10px;margin:6px 0 4px}
.pay .mcard{background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.14);border-radius:10px;padding:10px 12px}
.pay .mcard h5{margin:0 0 4px;font:700 15px var(--sans);color:#fff}
.pay .ff{display:flex;flex-wrap:wrap;gap:8px;align-items:flex-end;margin:4px 0}
.pay .ff label{display:flex;flex-direction:column;font:600 13px var(--sans);color:#e2e8f0;margin:0;flex:1 1 130px;min-width:0}
.pay .ff label.wide{flex-basis:100%}
.pay .ff input,.pay .ff select,.pay .ff textarea{width:100%;margin:3px 0 0;min-height:44px;border-radius:8px;font-size:15px;box-sizing:border-box}
.pay .ff label small{font-weight:400;color:#cfd8e3}
.pay .hist{list-style:none;padding:0;margin:4px 0}.pay .hist li{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;justify-content:space-between;padding:5px 0;border-bottom:1px solid rgba(255,255,255,.1);font-size:14px}
.pay .empty2{text-align:center;padding:22px 14px;background:rgba(10,18,32,.94);border:1px dashed rgba(255,210,0,.55);border-radius:14px;margin:0 0 12px}
.pay .empty2 p{margin:0 0 10px;color:#e8f1fa;font-size:15px}
.pay .fsec{border-left:4px solid #ffd200;padding:2px 0 2px 12px;margin:0 0 18px}
.pay .fsec h4{margin:0 0 4px;font:700 16px var(--sans);color:#fff}.pay .fsec h4 i{font-style:normal;display:inline-block;width:24px;height:24px;border-radius:50%;background:#c8102e;color:#ffd200;text-align:center;line-height:24px;margin-right:6px;font-size:13px}
.pay .pick{columns:3 220px;column-gap:14px;margin:6px 0}.pay .pick h6{column-span:all;margin:8px 0 2px;font:700 12px var(--sans);letter-spacing:.06em;text-transform:uppercase;color:#ffe680}
.pay .pick label{display:flex;align-items:center;gap:10px;padding:5px 4px;break-inside:avoid;font-size:14.5px;min-height:40px;margin:0;color:#e8f1fa}
.lpmain .pay .pick input,.lpmain .pay input.cb{width:22px!important;height:22px!important;min-height:0!important;margin:0;flex:none;accent-color:#c8102e}
.pay .pick small{color:#cfd8e3}
.pay .fam{margin:0 0 16px}.pay .fam>header{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;align-items:center;background:rgba(7,14,26,.96);border:1px solid rgba(255,210,0,.45);border-radius:12px;padding:8px 14px;margin:0 0 6px}
.pay .fam h3{margin:0;font:700 17px var(--sans);color:#fff;background:none!important;padding:0!important}.pay .fam header .pbar{flex:1 1 100%;margin:2px 0}
.pay table.lt td code{color:#ffe680}
.pay .plist{container-type:inline-size}
@container (max-width:980px){.pay .prow{grid-template-columns:1fr auto;grid-template-areas:"who st" "num act" "more more"}}
@container (max-width:560px){.pay .prow{grid-template-areas:"who st" "num num" "act act" "more more"}.pay .pact{justify-content:stretch}.pay .pact form{flex:1 1 100%}.pay .pact form select{flex:0 0 38%}.pay .pact form .pb{flex:1}}
.pay>.help,.pay>h3{width:fit-content;max-width:100%;box-sizing:border-box;background:rgba(10,18,32,.85);padding:6px 10px;border-radius:8px;color:#e8f1fa}
.pay .tools>.help{background:rgba(10,18,32,.85);padding:6px 10px;border-radius:8px}
.lpmain nav.paynav{display:flex;flex-direction:row!important;flex-wrap:wrap;gap:6px;margin:0 0 12px;padding:0;background:none;border:0}.lpmain nav.paynav a{display:inline-flex;align-items:center;min-height:40px;box-sizing:border-box;padding:6px 14px;border-radius:999px;background:rgba(10,18,32,.94);border:1px solid rgba(255,210,0,.45);color:#e8f1fa;text-decoration:none;font:600 14px var(--sans);white-space:nowrap;box-shadow:none;flex:none}
.lpmain nav.paynav a.on{background:#c8102e;color:#fff;border-color:#ffd200}.lpmain nav.paynav a:hover{border-color:#ffd200}
@media(max-width:700px){body.lp main{overflow-x:clip!important;overflow-y:visible!important}body.lp{overflow-x:clip!important;overflow-y:visible!important}
.lpmain nav.paynav{flex-wrap:nowrap;overflow-x:auto;-webkit-overflow-scrolling:touch;padding-bottom:4px;scrollbar-width:none}.lpmain nav.paynav a{flex:none;min-height:44px}.pay .deskonly{display:none!important}
.pay .sum{grid-template-columns:1fr 1fr;gap:8px}.pay .sc b{font-size:20px}.pay .stick{top:var(--mt,52px)}.pay .ptop .pb{flex:1 1 100%}.pay .clist{grid-template-columns:1fr}
.pay .prow{padding:10px 12px}.pay .pnum{justify-content:space-between}.pay .tools input[type=search]{max-width:none;flex-basis:100%}.lpmain .pay .pb.sm{min-height:44px}.pay .pick{columns:1}}"""
JS="""<script>(function(){var K='t456_paym',m=null;try{m=localStorage.getItem(K)}catch(e){}
var qs=document.querySelectorAll('.pay select.qm');qs.forEach(function(s){if(m&&[].some.call(s.options,function(o){return o.value==m}))s.value=m;s.addEventListener('change',function(){try{localStorage.setItem(K,s.value)}catch(e){}qs.forEach(function(x){x.value=s.value})})});
var q=document.getElementById('payq');if(q){var rows=[].slice.call(document.querySelectorAll('.pay .prow')),cnt=document.getElementById('paycnt');var f=function(){var v=q.value.trim().toLowerCase(),n=0;rows.forEach(function(r){var ok=!v||(r.getAttribute('data-n')||'').indexOf(v)>=0;r.hidden=!ok;if(ok)n++});if(cnt)cnt.textContent=n;var e=document.getElementById('paynone');if(e)e.hidden=n>0||!rows.length};q.addEventListener('input',f);f()}
var t=document.querySelector('.mtop');if(t&&getComputedStyle(t).display!='none'&&/fixed|sticky/.test(getComputedStyle(t).position))document.documentElement.style.setProperty('--mt',Math.round(t.getBoundingClientRect().height)+'px');
function upd(){var c=document.getElementById('pickn');if(c)c.textContent=document.querySelectorAll('.pay input[name=who]:checked').length}
document.querySelectorAll('[data-pick]').forEach(function(b){b.addEventListener('click',function(e){e.preventDefault();var k=b.getAttribute('data-pick'),v=b.getAttribute('data-v')=='1';document.querySelectorAll('.pay input[name=who][data-k="'+k+'"]').forEach(function(c){c.checked=v});upd()})});
document.querySelectorAll('.pay input[name=who]').forEach(function(c){c.addEventListener('change',upd)});upd();
function oe(){if(location.hash=='#edit'||location.hash=='#add'){var d=document.getElementById(location.hash.slice(1));if(d){d.open=true;d.scrollIntoView({block:'start'})}}}
addEventListener('hashchange',oe);document.querySelectorAll('a[href$="#edit"],a[href$="#add"]').forEach(function(a){a.addEventListener('click',function(){setTimeout(oe,0)})});oe();
document.querySelectorAll('.pay form[method=post]').forEach(function(fm){fm.addEventListener('submit',function(e){if(e.defaultPrevented)return;setTimeout(function(){fm.querySelectorAll('button').forEach(function(b){b.disabled=true})},0)})});
})();</script>"""
def money(c): return "" if c is None else f"${c/100:,.2f}"
def cents(v):
    v=str(v or "").strip().replace("$","").replace(",","")
    if not v: return None
    if not re.fullmatch(r"\d{1,6}(\.\d{1,2})?",v): raise ValueError
    return round(float(v)*100)
def ddate(v):
    v=str(v or "").strip()
    if not v: return ""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v): raise ValueError
    dt.date.fromisoformat(v); return v
def fdate(v):
    try: d=dt.date.fromisoformat(str(v or "")); return d.strftime("%b ")+str(d.day)+d.strftime(", %Y")
    except ValueError: return esc(v or "")
def as_list(v): return v if isinstance(v,list) else ([v] if v else [])
_ready=[False]
def ensure():
    if _ready[0]: return
    with A.db() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS pay_charges(id INTEGER PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL, event TEXT DEFAULT '', event_date TEXT DEFAULT '', due_date TEXT DEFAULT '', amt_scout INTEGER, amt_adult INTEGER, notes TEXT DEFAULT '', created_by INTEGER, created INTEGER, updated_by INTEGER, updated INTEGER);
CREATE TABLE IF NOT EXISTS pay_lines(id INTEGER PRIMARY KEY, charge_id INTEGER NOT NULL REFERENCES pay_charges(id) ON DELETE CASCADE, pkey TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL, family TEXT DEFAULT '', due INTEGER, waived INTEGER DEFAULT 0, note TEXT DEFAULT '', updated_by INTEGER, updated INTEGER, UNIQUE(charge_id,pkey));
CREATE TABLE IF NOT EXISTS pay_tx(id INTEGER PRIMARY KEY, line_id INTEGER NOT NULL REFERENCES pay_lines(id) ON DELETE CASCADE, cents INTEGER NOT NULL, method TEXT NOT NULL, date TEXT NOT NULL, ref TEXT DEFAULT '', note TEXT DEFAULT '', recorded_by INTEGER, created INTEGER);
CREATE TABLE IF NOT EXISTS pay_log(id INTEGER PRIMARY KEY, ts INTEGER, user_id INTEGER, action TEXT, detail TEXT);""")
        if not c.execute("SELECT 1 FROM settings WHERE k='pay_seeded_v1'").fetchone(): seed(c)
        S.ensure_schema(c)
    _ready[0]=True
def log(c,u,action,detail):
    uid=u["id"] if u else None
    c.execute("INSERT INTO pay_log(ts,user_id,action,detail) VALUES(?,?,?,?)",(int(time.time()),uid,action,detail[:500])); A.audit(c,uid,action,detail)
# ---------- roster (from Scoutbook data already in members.db) ----------
def _rows(kind):
    import leaders as L
    rs,_=L.sbrows(kind); return [{(k or "").strip():(v or "").strip() for k,v in r.items() if k} for r in rs]
def roster():
    """[{key,name,kind,family,group,active,exp}] scouts first then adults."""
    inactive=set(); adults={}
    for r in _rows("leaders"):
        bid=r.get("BSA Member ID","")
        if r.get("Role Group")=="Youth" and "Inactive" in r.get("Position",""): inactive.add(bid)
        if r.get("Role Group")=="Adult" and r.get("Name"):
            k=bid or r["Name"]; a=adults.setdefault(k,{"key":"A:"+k,"name":" ".join(r["Name"].split()),"kind":"adult","pos":[]})
            if r.get("Position") and r["Position"] not in a["pos"]: a["pos"].append(r["Position"])
    exp={r.get("MemberID",""):r.get("Expiration","") for r in _rows("roster")}
    out=[]
    for r in _rows("scouts"):
        bid=r.get("BSA Member ID",""); fn=r.get("First Name",""); ln=r.get("Last Name","")
        if not (fn or ln): continue
        out.append({"key":"S:"+(bid or fn+" "+ln),"name":(fn+" "+ln).strip(),"kind":"scout","family":ln,"group":r.get("Patrol Name","") or "No patrol","active":bid not in inactive,"exp":exp.get(bid,"")})
    out.sort(key=lambda x:(x["family"],x["name"]))
    ad=[]
    for k,a in adults.items():
        ln=a["name"].split()[-1] if a["name"].split() else ""
        ad.append({"key":a["key"],"name":a["name"],"kind":"adult","family":ln,"group":"; ".join(a["pos"])[:80],"active":True,"exp":exp.get(k,"")})
    ad.sort(key=lambda x:(x["family"],x["name"]))
    return out+ad
def dname(name,kind):
    if kind!="scout": return name
    p=name.split(); return (p[0]+" "+p[-1][0]+".") if len(p)>1 else name
def add_lines(c,u,cid,people,ch):
    n=0
    for p in people:
        due=ch["amt_scout"] if p["kind"]=="scout" else ch["amt_adult"]
        cur=c.execute("INSERT OR IGNORE INTO pay_lines(charge_id,pkey,name,kind,family,due,updated_by,updated) VALUES(?,?,?,?,?,?,?,?)",(cid,p["key"],p["name"],p["kind"],p["family"],due,u["id"] if u else None,int(time.time())))
        n+=cur.rowcount
    return n
def seed(c):
    """One-time preload: Dues 2026-27 and the 12/31/2026 registration renewal. No payments are invented."""
    now=int(time.time()); r=roster()
    cur=c.execute("INSERT INTO pay_charges(name,type,event,event_date,due_date,amt_scout,amt_adult,notes,created_by,created) VALUES(?,?,?,?,?,?,?,?,?,?)",
      ("Dues 2026-27","Dues","2026-27 program year","","",12000,None,"$120 per Scout for the year. A $30/quarter option is available: record each quarterly payment as a partial payment. Dues cover administration (ranks, merit badges, site registrations, 100th anniversary, etc.).",None,now))
    ch=c.execute("SELECT * FROM pay_charges WHERE id=?",(cur.lastrowid,)).fetchone(); add_lines(c,None,ch["id"],[p for p in r if p["kind"]=="scout" and p["active"]],ch)
    cur=c.execute("INSERT INTO pay_charges(name,type,event,event_date,due_date,amt_scout,amt_adult,notes,created_by,created) VALUES(?,?,?,?,?,?,?,?,?,?)",
      ("Registration renewal (expires 12/31/2026)","Registration","Annual Scouting America registration","","2026-12-31",None,None,"Amount not set yet: edit this charge to enter the scout and adult renewal fees once confirmed. Preloaded with members whose Scoutbook registration expires 12/31/2026. There is no grace period. Families pay, with possible Scout Account reimbursement later.",None,now))
    ch=c.execute("SELECT * FROM pay_charges WHERE id=?",(cur.lastrowid,)).fetchone(); add_lines(c,None,ch["id"],[p for p in r if p["exp"]=="12/31/2026" and p["active"]],ch)
    c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('pay_seeded_v1',?)",(str(now),))
    c.execute("INSERT INTO pay_log(ts,user_id,action,detail) VALUES(?,?,?,?)",(now,None,"pay_seeded","Preloaded Dues 2026-27 and Registration renewal 12/31/2026 (no payments)"))
# ---------- computations ----------
def line_state(l,paid):
    if l["waived"]: return "Waived"
    if l["due"] is None: return "Partial" if paid>0 else "TBD"
    if paid>=l["due"]: return "Paid"
    return "Partial" if paid>0 else "Unpaid"
def st_pill(st,extra=""): return f'<span class="payst p-{st.lower()}">{"Amount TBD" if st=="TBD" else st}{extra}</span>'
def load(c,cid=None):
    sql="SELECT l.*,ch.name AS cname,ch.type AS ctype,ch.due_date AS cdue FROM pay_lines l JOIN pay_charges ch ON ch.id=l.charge_id"+(" WHERE l.charge_id=?" if cid else "")+" ORDER BY l.kind DESC,l.family,l.name"
    ls=[dict(r) for r in c.execute(sql,(cid,) if cid else ())]
    tx={}
    for t in c.execute("SELECT * FROM pay_tx ORDER BY date,id"): tx.setdefault(t["line_id"],[]).append(dict(t))
    for l in ls:
        l["tx"]=tx.get(l["id"],[]); l["paid"]=sum(t["cents"] for t in l["tx"]); l["st"]=line_state(l,l["paid"])
        l["bal"]=0 if l["waived"] or l["due"] is None else max(0,l["due"]-l["paid"])
    return ls
def totals(ls):
    due=sum(l["due"] or 0 for l in ls if not l["waived"]); paid=sum(l["paid"] for l in ls); out=sum(l["bal"] for l in ls)
    cnt={k:sum(1 for l in ls if l["st"]==k) for k in ("Paid","Partial","Unpaid","Waived","TBD")}
    return due,paid,out,cnt
def pct(p,d): return 0 if not d else min(100,int(round(100*p/d)))
def bar(p,d,label="collected"):
    v=pct(p,d); return f'<div class=pbar role=progressbar aria-valuenow={v} aria-valuemin=0 aria-valuemax=100 aria-label="{v}% {label}"><i style="width:{v}%"></i></div>'
def match(l,flt):
    if flt=="unpaid": return l["bal"]>0 or l["st"] in ("Unpaid","TBD")
    if flt=="paid": return l["st"]=="Paid"
    if flt=="partial": return l["st"]=="Partial"
    if flt=="waived": return l["st"]=="Waived"
    return True
# ---------- page chrome ----------
def nav(B,on):
    items=[("charges","/leaders/payments","Charges"),("people","/leaders/payments/people","By family"),("accounts","/leaders/payments/accounts","Scoutbook accounts"),("log","/leaders/payments/log","Edit log"),("csv","/leaders/payments/export.csv","Export all (CSV)"),("fin","/leaders/finance","Finances (receipts)")]
    return '<nav class=paynav aria-label="Payments sections">'+"".join(f'<a class="{"on" if k==on else ""}" href="{B}{h}">{l}</a>' for k,h,l in items)+'</nav>'
def page(s,u,title,on,content,back=None):
    s._mtitle=title
    if back: s._mback=back
    import payments_sb as SB
    B=A.G["BASE"]
    with A.db() as c:
        S.ensure_schema(c)
        badge=SB.badge_html(c,B,link=(on!="accounts"))
        unq=SB.unmatched_box(c,B,compact=True) if on in ("charges","people","log","events") else ""
    body=f'<style>{CSS}{SB.EXTRA_CSS}</style><h2 class=mdesk>{esc(title)}</h2>'+nav(B,on)+f'<div class=pay>{badge}{content}{unq}{NOTE}</div>{JS}'
    return A.shell(s,u,"payments",body)
def sc(label,val,c,sub=""): return f'<div class=sc style="--c:{c}"><span>{label}</span><b>{val}</b>{f"<small>{sub}</small>" if sub else ""}</div>'
def sumcards(D,P,O,tbd=0):
    v=pct(P,D)
    return (f'<div class=sum>{sc("Total due",money(D),"#ffd200","plus amounts not set yet" if tbd else "")}{sc("Collected",money(P),"#16a34a")}'
            f'{sc("Still owed",money(O),"#c8102e")}<div class=sc style="--c:#ffd200"><span>Collected so far</span><b>{v}%</b>{bar(P,D)}</div></div>')
def errbox(e): return f'<div class=errbox role=alert>{esc(e)}</div>' if e else ""
def mopts(sel=None,quick=False):
    return "".join(f'<option{" selected" if m==sel else ""}>{m}</option>' for m in (PAYM if quick else METHODS))
# ---------- charge form ----------
def charge_form(s,ch=None,vals=None):
    B=A.G["BASE"]; ch=ch or {}; new=not ch.get("id"); v=vals or {}
    g=lambda k: v.get(k) if k in v else ch.get(k,"")
    to="".join(f'<option {"selected" if g("type")==t else ""}>{t}</option>' for t in TYPES)
    act=f"{B}/leaders/payments/charge/new" if new else f'{B}/leaders/payments/charge/{ch["id"]}/edit'
    def m(k):
        if k in v: return esc(v[k])
        return f'{ch[k]/100:.2f}' if ch.get(k) is not None else ""
    if new:
        r=roster(); sc_=[p for p in r if p["kind"]=="scout"]; ad=[p for p in r if p["kind"]=="adult"]
        chosen=set(as_list(v.get("who"))) if v else {p["key"] for p in sc_ if p["active"]}
        groups={}
        for p in sc_: groups.setdefault(p["group"],[]).append(p)
        cb=lambda p,k,lab,sub: f'<label><input class=cb type=checkbox name=who data-k={k} value="{esc(p["key"])}" {"checked" if p["key"] in chosen else ""}> <span>{esc(lab)} <small>{esc(sub)}</small></span></label>'
        sp="".join(f'<h6>{esc(gname)}</h6>'+"".join(cb(p,"s",dname(p["name"],"scout"),"" if p["active"] else "inactive") for p in ps) for gname,ps in sorted(groups.items()))
        ap="".join(cb(p,"a",p["name"],p["group"]) for p in ad)
        who=f'''<div class=fsec><h4><i>4</i>Who owes it?</h4><p class=help>All active Scouts are ticked. Untick anyone who isn't going, and tick adults who also owe it. You can add or remove people later.</p>
<p><b id=pickn>{len(chosen)}</b> people selected</p>
<div class=tools><button class="pb gh sm" type=button data-pick=s data-v=1>All Scouts</button><button class="pb gh sm" type=button data-pick=s data-v=0>No Scouts</button><button class="pb gh sm" type=button data-pick=a data-v=1>All adults</button><button class="pb gh sm" type=button data-pick=a data-v=0>No adults</button></div>
<details class=pbox open><summary>Scouts ({len(sc_)})</summary><div class=pick>{sp}</div></details><details class=pbox{" open" if any(p["key"] in chosen for p in ad) else ""}><summary>Adults ({len(ad)})</summary><div class=pick>{ap}</div></details></div>'''
    else:
        who='<div class=fsec><label style="display:flex;gap:10px;align-items:center;font-size:14.5px"><input class=cb type=checkbox name=fill value=1 checked> Use these amounts for people whose amount is still blank (Amount TBD)</label></div>'
    return f'''<form method=post action="{act}">{A.hidden_csrf(s)}
<div class=fsec><h4><i>1</i>What is it for?</h4><div class=ff><label class=wide>Name <small>what families will recognize</small><input name=name maxlength=100 required value="{esc(g("name"))}" placeholder="e.g. December campout"></label><label>Type<select name=type>{to}</select></label><label>Event or place <small>(optional)</small><input name=event maxlength=100 value="{esc(g("event"))}" placeholder="e.g. Example Camp, Dec 11-13"></label></div></div>
<div class=fsec><h4><i>2</i>How much?</h4><p class=help>Dollars per person, like 25 or 25.00. Leave a box blank if you don't know yet. People will show as <span class="payst p-tbd">Amount TBD</span> until you fill it in.</p><div class=ff><label>Each Scout pays ($)<input name=amt_scout inputmode=decimal value="{m("amt_scout")}" placeholder="25.00"></label><label>Each adult pays ($)<input name=amt_adult inputmode=decimal value="{m("amt_adult")}" placeholder="20.00"></label></div></div>
<div class=fsec><h4><i>3</i>When?</h4><div class=ff><label>Event date <small>(optional)</small><input type=date name=event_date value="{esc(g("event_date"))}"></label><label>Pay by <small>(optional)</small><input type=date name=due_date value="{esc(g("due_date"))}"></label></div></div>
{who}
<div class=fsec><h4><i>{5 if new else 4}</i>Notes <small style="font-weight:400;color:#cfd8e3">(optional)</small></h4><div class=ff><label class=wide><textarea name=notes maxlength=400 rows=2 placeholder="e.g. Covers campsite and patrol food">{esc(g("notes"))}</textarea></label></div></div>
<div class=tools><button class="pb big">{"Create charge" if new else "Save changes"}</button>{f'<a class="pb gh" href="{B}/leaders/payments">Cancel</a>' if new else ""}</div></form>'''
# ---------- pages ----------
def pg_index(s,u,err=""):
    B=A.G["BASE"]
    with A.db() as c:
        chs=[dict(r) for r in c.execute("SELECT * FROM pay_charges ORDER BY COALESCE(NULLIF(due_date,''),NULLIF(event_date,''),'9999') DESC,id DESC")]
        ls=load(c)
    by={}
    for l in ls: by.setdefault(l["charge_id"],[]).append(l)
    D,P,O,CN=totals(ls); owe=len({l["pkey"] for l in ls if l["bal"]>0})
    cards=""
    for ch in chs:
        L=by.get(ch["id"],[]); d,p,o,cn=totals(L); n=len(L); settled=cn["Paid"]+cn["Waived"]
        amts=" · ".join(x for x in (f'Scout {money(ch["amt_scout"])}' if ch["amt_scout"] is not None else "",f'Adult {money(ch["amt_adult"])}' if ch["amt_adult"] is not None else "") if x) or "Amount not set yet"
        if not n: stp,cl='<span class="payst p-none">No one added yet</span>',"#6b7280"
        elif cn["TBD"]: stp,cl=f'<span class="payst p-tbd">Amount TBD · {cn["TBD"]}</span>',"#2563eb"
        elif o==0: stp,cl='<span class="payst p-paid">All settled</span>',"#16a34a"
        else: stp,cl=f'<span class="payst p-unpaid">{n-settled} still owe</span>',"#c8102e"
        meta=" · ".join(x for x in (esc(ch["event"]),("Pay by "+fdate(ch["due_date"])) if ch["due_date"] else "",("Event "+fdate(ch["event_date"])) if ch["event_date"] else "") if x)
        cards+=f'''<a class=cc style="--cl:{cl}" href="{B}/leaders/payments/charge/{ch["id"]}"><div class=r2><h4>{esc(ch["name"])}</h4><span class=chip>{esc(ch["type"])}</span></div><div class=m2>{meta}{"<br>" if meta else ""}{amts}</div>{bar(p,d)}<div class=r2><span>{f"<b>{money(p)}</b> of {money(d)} collected" if d or not cn["TBD"] else "Amount not set yet"}</span><span>{settled} of {n} settled</span></div><div class=r2 style="margin-top:8px">{stp}<span class=go>Open &rarr;</span></div></a>'''
    lst=f'<div class=clist>{cards}</div>' if cards else f'<div class=empty2><p>No charges yet. A charge is anything families owe: a campout fee, dues, registration or food money.</p><a class=pb href="{B}/leaders/payments/new">+ Create your first charge</a></div>'
    body=errbox(err)+f'''<div class=ptop><p class=lead>See who has paid. Open a charge to mark people paid, or tap <b>+ New charge</b> to start collecting for a campout, dues or registration.</p><a class="pb big" href="{B}/leaders/payments/new">+ New charge</a></div>
{sumcards(D,P,O,CN["TBD"])}
<form class=tools method=get action="{B}/leaders/payments/people" role=search><input type=search name=q placeholder="Find a Scout, adult or family" aria-label="Find a Scout, adult or family"><button class="pb gh">Find</button><span class=help style="margin:0">{owe} {"person has" if owe==1 else "people have"} a balance</span></form>
<h3 style="margin:6px 0 8px">Charges ({len(chs)})</h3>{lst}'''
    return page(s,u,"Payments","charges",body)
def pg_new(s,u,err="",vals=None):
    body=errbox(err)+f'<p class=lead style="margin:0 0 12px">Create something families need to pay for. You can change any of this later.</p><div class=pbox>{charge_form(s,None,vals)}</div>'
    return page(s,u,"New charge","charges",body,"/leaders/payments")
def prow(s,l,un,B,back,show_charge=False,cid_link=True):
    st=l["st"]; bal=l["bal"]; aid=f'l{l["id"]}'; hb=f'<input type=hidden name=back value="{esc(back)}">'; h=A.hidden_csrf(s)
    nm=dname(l["name"],l["kind"]); kind="Scout" if l["kind"]=="scout" else "Adult"
    sub=(f'<a href="{B}/leaders/payments/charge/{l["charge_id"]}">{esc(l["cname"])}</a>' if show_charge else f'{kind} · {esc(l["family"])} family')
    nt=f'<small>&#9998; {esc(l["note"])}</small>' if l["note"] else ""
    last=l["tx"][-1] if l["tx"] else None
    undo=lambda t,lab="Undo": f'<form method=post action="{B}/leaders/payments/tx/{t["id"]}/delete" onsubmit="return confirm(this.dataset.c)" data-c="Undo {esc(money(t["cents"]))} {esc(t["method"])} on {esc(t["date"])} for {esc(nm)}?">{h}{hb}<button class="pb gh sm">{lab}</button></form>'
    if st=="TBD":
        act=f'<span class=done>Set the amount first</span><a class="pb gh sm" href="{B}/leaders/payments/charge/{l["charge_id"]}#edit">Set amount</a>'
    elif st=="Paid":
        act=f'<span class=done>&#10003; {esc(last["method"]) if last else ""} · {fdate(last["date"]) if last else ""}</span>'+(undo(last) if last else "")
    elif st=="Waived":
        act=f'<span class=done>No charge for this person</span><form method=post action="{B}/leaders/payments/line/{l["id"]}/unwaive">{h}{hb}<button class="pb gh sm">Undo waive</button></form>'
    else:
        lab="Paid in full" if st=="Unpaid" else "Pay the rest"
        act=f'<form method=post action="{B}/leaders/payments/line/{l["id"]}/pay">{h}{hb}<input type=hidden name=amount value="{bal/100:.2f}"><input type=hidden name=date value="{today().isoformat()}"><select name=method class=qm aria-label="How {esc(nm)} paid">{mopts(quick=True)}</select><button class="pb ok" title="Record {money(bal)} paid today">&#10003; {lab} {money(bal)}</button></form>'
    hist="".join(f'<li><span>{fdate(t["date"])} · <b>{money(t["cents"])}</b> {esc(t["method"])}{" · #"+esc(t["ref"]) if t["ref"] else ""}{" · "+esc(t["note"]) if t["note"] else ""} <small>by {esc(un.get(t["recorded_by"],"?"))}</small></span>{undo(t,"Remove")}</li>' for t in l["tx"]) or '<li><span class=help style="margin:0">No payments recorded yet.</span></li>'
    dflt=f'{bal/100:.2f}' if bal else ""
    wv=(f'<form method=post action="{B}/leaders/payments/line/{l["id"]}/unwaive" style="margin-top:6px">{h}{hb}<button class="pb gh sm">Undo waive (they owe again)</button></form>' if l["waived"] else
        f'<form method=post action="{B}/leaders/payments/line/{l["id"]}/waive" style="margin-top:6px" onsubmit="return confirm(this.dataset.c)" data-c="Waive this charge for {esc(nm)}? They will no longer owe anything.">{h}{hb}<button class="pb gh sm">Waive (no charge)</button></form>')
    more=f'''<details class=pmore><summary>More: partial payment, waive, history ({len(l["tx"])})</summary><div class=mgrid>
<div class=mcard><h5>Record a payment</h5><p class=help>For a partial payment, type what you received. The rest stays as the balance.</p><form method=post action="{B}/leaders/payments/line/{l["id"]}/pay">{h}{hb}<div class=ff><label>Amount received ($)<input name=amount inputmode=decimal value="{dflt}" placeholder="0.00" required></label><label>How they paid<select name=method>{mopts(quick=True)}</select></label><label>Date received<input type=date name=date value="{today().isoformat()}" required></label><label>Check # / ref <small>(optional)</small><input name=ref maxlength=40></label><label class=wide>Note <small>(optional)</small><input name=note maxlength=200></label></div><button class=pb>Save payment</button></form></div>
<div class=mcard><h5>Change amount or waive</h5><p class=help>Use this if {esc(nm)} owes a different amount, or owes nothing.</p><form method=post action="{B}/leaders/payments/line/{l["id"]}/edit">{h}{hb}<input type=hidden name=waived value="{1 if l["waived"] else 0}"><div class=ff><label>Amount owed ($)<input name=due inputmode=decimal value="{"" if l["due"] is None else f'{l["due"]/100:.2f}'}" placeholder="blank = TBD"></label><label class=wide>Note about this person <small>(optional)</small><input name=note maxlength=200 value="{esc(l["note"])}"></label></div><button class="pb gh sm">Save</button></form>{wv}</div>
<div class=mcard><h5>Payment history</h5><ul class=hist>{hist}</ul><form method=post action="{B}/leaders/payments/line/{l["id"]}/remove" onsubmit="return confirm(this.dataset.c)" data-c="Remove {esc(nm)} (and any payments recorded for them) from {esc(l["cname"])}?" style="margin-top:8px">{h}{hb}<button class="pb dg sm">Remove from this charge</button></form></div>
</div></details>'''
    owed=f'<span><small>Owes</small>{money(l["due"]) or "TBD"}</span><span><small>Paid</small>{money(l["paid"])}</span><span><small>Left</small>{"—" if st in ("TBD","Waived") else money(bal)}</span>'
    dn=" ".join([l["name"],l["family"],l["cname"],st]).lower()
    return f'<div class=prow id={aid} data-st={st.lower()} data-n="{esc(dn)}"><div class=pwho><b>{esc(nm)}</b><small>{sub}</small>{nt}</div><div class=pnum>{owed}</div><div class=pst>{st_pill(st)}</div><div class=pact>{act}</div>{more}</div>'
def pg_charge(s,u,cid,q,err=""):
    B=A.G["BASE"]; flt=q.get("f",[""])[0]; flt=flt if flt in FLT else ""
    with A.db() as c:
        ch=c.execute("SELECT * FROM pay_charges WHERE id=?",(cid,)).fetchone()
        if not ch: return s.send(404,A.G["page"]("Not found","<h2>Not found</h2>"))
        ch=dict(ch); ls=load(c,cid); un={r["id"]:r["display"] for r in c.execute("SELECT id,display FROM users")}
        npay=c.execute("SELECT COUNT(*) FROM pay_tx t JOIN pay_lines l ON l.id=t.line_id WHERE l.charge_id=?",(cid,)).fetchone()[0]
    d,p,o,cn=totals(ls); n=len(ls)
    show=[l for l in ls if match(l,flt)]
    back=f"/leaders/payments/charge/{cid}"+(f"?f={flt}" if flt else "")
    rows="".join(prow(s,l,un,B,back) for l in show)
    if not ls: rows=f'<div class=empty2><p>Nobody is on this charge yet.</p><a class=pb href="#add">+ Add people</a></div>'
    elif not show: rows='<div class=empty2><p>'+("Everyone has paid or is waived. Nice work! &#127881;" if flt=="unpaid" else "Nobody in this group yet.")+f'</p><a class="pb gh" href="{B}/leaders/payments/charge/{cid}">Show everyone</a></div>'
    else: rows=f'<div class=plist>{rows}</div><div class=empty2 id=paynone hidden><p>No one matches that name.</p></div>'
    have={l["pkey"] for l in ls}; r=[x for x in roster() if x["key"] not in have]
    addp=(f'<form method=post action="{B}/leaders/payments/charge/{cid}/add">{A.hidden_csrf(s)}<p class=help>Tick the people who also owe this charge. They get the default amount for Scouts or adults.</p><div class=pick>'+"".join(f'<label><input class=cb type=checkbox name=who value="{esc(x["key"])}"> <span>{esc(dname(x["name"],x["kind"]))} <small>{"Scout" if x["kind"]=="scout" else "Adult"} · {esc(x["group"])}</small></span></label>' for x in r)+'</div><button class=pb>Add selected people</button></form>') if r else "<p class=help>Everyone on the roster is already on this charge.</p>"
    amt=f'Scout {money(ch["amt_scout"]) or "TBD"} · Adult {money(ch["amt_adult"]) or "TBD"}'
    meta=" · ".join(x for x in (f'<span class=chip>{esc(ch["type"])}</span>',esc(ch["event"]),("Event "+fdate(ch["event_date"])) if ch["event_date"] else "",("<b>Pay by "+fdate(ch["due_date"])+"</b>") if ch["due_date"] else "",amt) if x)
    tbd=f'<div class=warnbox><span><b>Amount not set yet</b> for {cn["TBD"]} {"person" if cn["TBD"]==1 else "people"}. Enter the Scout and adult amounts so balances can be tracked.</span><a class="pb sm" href="#edit">Set the amount</a></div>' if cn["TBD"] else ""
    chips=[("","Everyone",n),("unpaid","Not paid yet",sum(1 for l in ls if match(l,"unpaid"))),("paid","Paid",cn["Paid"]),("partial","Partial",cn["Partial"]),("waived","Waived",cn["Waived"])]
    fch='<div class=fch role=group aria-label="Show">'+"".join(f'<a class="{"on" if k==flt else ""}" href="{B}/leaders/payments/charge/{cid}{"?f="+k if k else ""}">{lab} ({c_})</a>' for k,lab,c_ in chips if c_ or k in ("","unpaid"))+'</div>'
    cnts="".join(st_pill(k,f" {cn[k]}") for k in ("Paid","Partial","Unpaid","Waived","TBD") if cn[k])
    stick=f'<div class=stick aria-label="Totals"><div class=l1><span><b class=bg>{money(p)}</b> collected of {money(d)}{" + TBD" if cn["TBD"] else ""}</span><span><b class=bg>{money(o)}</b> still owed</span><span><b>{pct(p,d)}%</b></span></div>{bar(p,d)}<div class=cnts>{cnts}</div></div>'
    body=errbox(err)+f'''<div class=ptop><p class=lead>{meta}</p><a class="pb gh sm deskonly" href="{B}/leaders/payments">&larr; All charges</a></div>
{f"<p class=help style='background:rgba(10,18,32,.8);padding:6px 10px;border-radius:8px'>{esc(ch['notes'])}</p>" if ch["notes"] else ""}{tbd}{stick}
<div class=tools><input type=search id=payq placeholder="Search by name" aria-label="Search by name">{fch}</div>
<p class=help>Pick how they paid, then tap <b>&#10003; Paid in full</b>. It records the full amount with today's date. For a partial payment, a waiver or to fix a mistake, open <b>More</b> under the person. Showing <b id=paycnt>{len(show)}</b> of {n}.</p>
{rows}
<div class=tools><a class="pb gh sm" href="{B}/leaders/payments/export.csv?charge={cid}">&#8681; Export this charge (CSV)</a></div>
<details class=pbox id=add><summary>+ Add people to this charge</summary>{addp}</details>
<details class=pbox id=edit><summary>&#9998; Edit charge (name, amounts, dates)</summary>{charge_form(s,ch)}</details>
<details class="pbox dz"><summary>Delete this charge</summary><p class=help>Deletes the charge, everyone on it, and {npay} recorded payment{"" if npay==1 else "s"}. This can't be undone. Export a CSV first if you want a copy.</p><form method=post action="{B}/leaders/payments/charge/{cid}/delete" onsubmit="return confirm(this.dataset.c)" data-c="Delete {esc(ch["name"])} and its {npay} recorded payment(s)? This cannot be undone.">{A.hidden_csrf(s)}<button class="pb dg">Delete charge</button></form></details>'''
    return page(s,u,ch["name"],"charges",body,"/leaders/payments")
def pg_people(s,u,q):
    B=A.G["BASE"]; flt=q.get("f",[""])[0]; flt="unpaid" if flt=="unpaid" else ""; qq=" ".join(q.get("q",[""])[0].split())[:60]; ql=qq.lower()
    with A.db() as c: ls=load(c); un={r["id"]:r["display"] for r in c.execute("SELECT id,display FROM users")}
    fam={}
    for l in ls: fam.setdefault(l["family"] or "(no last name)",[]).append(l)
    qs=urllib.parse.urlencode([(k,v) for k,v in (("q",qq),("f",flt)) if v]); back="/leaders/payments/people"+("?"+qs if qs else "")
    out=""; nf=0
    for f in sorted(fam):
        L=fam[f]
        if ql and ql not in f.lower(): L=[l for l in L if ql in l["name"].lower() or ql in l["cname"].lower()]
        if not L: continue
        d,p,o,cn=totals(L)
        if flt=="unpaid" and not (o>0 or cn["Unpaid"] or cn["TBD"]): continue
        rows="".join(prow(s,l,un,B,back,True) for l in L if not flt or match(l,"unpaid")); nf+=1
        stp=st_pill("Paid"," up") if o==0 and not cn["TBD"] else f'<span class="payst p-unpaid">Owes {money(o)}</span>'
        out+=f'<section class=fam><header><h3>{esc(f)} family</h3><span>{stp} <small>paid {money(p)} of {money(d)}</small></span>{bar(p,d)}</header><div class=plist>{rows}</div></section>'
    chips=f'<div class=fch><a class="{"" if flt else "on"}" href="{B}/leaders/payments/people{"?q="+urllib.parse.quote(qq) if qq else ""}">All families</a><a class="{"on" if flt else ""}" href="{B}/leaders/payments/people?f=unpaid{"&q="+urllib.parse.quote(qq) if qq else ""}">Only families who owe</a></div>'
    srch=f'<form class=tools method=get action="{B}/leaders/payments/people" role=search>{"<input type=hidden name=f value=unpaid>" if flt else ""}<input type=search name=q value="{esc(qq)}" placeholder="Find a Scout, adult or family" aria-label="Find a Scout, adult or family"><button class="pb gh">Find</button>{f"<a class=\"pb gh sm\" href=\"{B}/leaders/payments/people{"?f=unpaid" if flt else ""}\">Clear</a>" if qq else ""}</form>'
    D,P,O,CN=totals(ls)
    empty=f'<div class=empty2><p>{"No one matches “"+esc(qq)+"”." if qq else ("No family owes anything right now. &#127881;" if flt else "No charges yet.")}</p><a class="pb gh" href="{B}/leaders/payments">Back to charges</a></div>'
    body=f'<p class=lead style="margin:0 0 10px">Everything each family owes across all charges. Use this when a parent asks “what do we owe?”</p>{sumcards(D,P,O,CN["TBD"])}{srch}{chips}<p class=help>{nf} {"family" if nf==1 else "families"} shown.</p>'+(out or empty)
    return page(s,u,"Payments by family","people",body,"/leaders/payments")
LOGL={"pay_seeded":"Preloaded charges","pay_charge_created":"Charge created","pay_charge_edited":"Charge edited","pay_charge_deleted":"Charge deleted","pay_people_added":"People added","pay_person_removed":"Person removed","pay_line_edited":"Amount / note changed","pay_recorded":"Payment recorded","pay_entry_removed":"Payment removed (undo)","pay_export":"CSV exported","pay_waived":"Waived","pay_unwaived":"Waiver removed"}
def pg_log(s,u):
    with A.db() as c:
        un={r["id"]:r["display"] for r in c.execute("SELECT id,display FROM users")}
        rs=c.execute("SELECT * FROM pay_log ORDER BY id DESC LIMIT 500").fetchall()
    tr="".join(f'<tr><td>{dt.datetime.fromtimestamp(r["ts"],ET).strftime("%m/%d/%Y %I:%M %p")}</td><td>{esc(un.get(r["user_id"],"system"))}</td><td><b>{esc(LOGL.get(r["action"],r["action"]))}</b></td><td>{esc(r["detail"])}</td></tr>' for r in rs)
    body=f'<p class=lead style="margin:0 0 10px">Every change to charges, people and payments, newest first (last 500). Times are Eastern (ET). Nothing here can be edited.</p><div class="box tw"><table class=lt><thead><tr><th>When</th><th>Who</th><th>What</th><th>Details</th></tr></thead>{tr or "<tr><td colspan=4 class=empty>No changes yet.</td></tr>"}</table></div>'
    return page(s,u,"Payments edit log","log",body,"/leaders/payments")
def export(s,u,q):
    cid=q.get("charge",[""])[0]
    with A.db() as c:
        ls=load(c,int(cid) if cid.isdigit() else None); un={r["id"]:r["display"] for r in c.execute("SELECT id,display FROM users")}
        log(c,u,"pay_export","charge "+cid if cid.isdigit() else "all charges")
    o=io.StringIO(); w=csv.writer(o)
    w.writerow(["Charge","Type","Charge due date","Name","Scout/Adult","Family","Amount due","Amount paid","Balance","Status","Payment date","Payment amount","Method","Check # / ref","Payment note","Recorded by","Line note"])
    for l in ls:
        base=[l["cname"],l["ctype"],l["cdue"],l["name"],l["kind"],l["family"],"" if l["due"] is None else f'{l["due"]/100:.2f}',f'{l["paid"]/100:.2f}',f'{l["bal"]/100:.2f}',l["st"] if l["st"]!="TBD" else "Amount TBD"]
        if not l["tx"]: w.writerow(base+["","","","","","",l["note"]])
        for t in l["tx"]: w.writerow(base+[t["date"],f'{t["cents"]/100:.2f}',t["method"],t["ref"],t["note"],un.get(t["recorded_by"],"?"),l["note"]])
    fn=f'T456_payments_{"charge"+cid if cid.isdigit() else "all"}_{today().isoformat()}.csv'
    return s.send(200,o.getvalue().encode("utf-8-sig"),"text/csv; charset=utf-8",hdr=[("Content-Disposition",f'attachment; filename="{fn}"'),("Cache-Control","no-store")])
# ---------- POST handlers ----------
def parse_charge(f):
    name=" ".join(str(f.get("name","")).split())[:100]; ty=f.get("type")
    if not name or ty not in TYPES: raise ValueError("Enter a name and pick a type.")
    try: ed=ddate(f.get("event_date")); dd=ddate(f.get("due_date"))
    except ValueError: raise ValueError("Check the dates.")
    try: sa=cents(f.get("amt_scout")); aa=cents(f.get("amt_adult"))
    except ValueError: raise ValueError("Amounts must be dollars, like 25 or 25.00.")
    return {"name":name,"type":ty,"event":" ".join(str(f.get("event","")).split())[:100],"event_date":ed,"due_date":dd,"amt_scout":sa,"amt_adult":aa,"notes":str(f.get("notes","")).strip()[:400]}
BACK_RE=r"/leaders/payments(/people|/charge/\d+)?(\?[A-Za-z0-9=&%+._-]{0,200})?"
def goback(s,f,dflt,anchor=""):
    b=str(f.get("back","")) if f else ""
    return A.redirect(s,(b if re.fullmatch(BACK_RE,b) else dflt)+anchor)
def route(s,u,path,method,q,f):
    if not (path=="/leaders/payments" or path.startswith("/leaders/payments/")): return False
    ensure(); B=A.G["BASE"]; now=int(time.time())
    if method=="GET":
        if path in ("/leaders/payments","/leaders/payments/"): return pg_index(s,u) or True
        if path=="/leaders/payments/new": return pg_new(s,u) or True
        if path=="/leaders/payments/people": return pg_people(s,u,q) or True
        import payments_sb as SB
        if SB.route_get(sys.modules[__name__],s,u,path,q): return True
        if path=="/leaders/payments/log": return pg_log(s,u) or True
        if path=="/leaders/payments/export.csv": return export(s,u,q) or True
        m=re.fullmatch(r"/leaders/payments/charge/(\d+)",path)
        if m: return pg_charge(s,u,int(m.group(1)),q) or True
        return s.send(404,A.G["page"]("Not found","<h2>Not found</h2>")) or True
    if method!="POST": return s.send(405,"Method not allowed","text/plain") or True
    if path=="/leaders/payments/charge/new":
        try: ch=parse_charge(f)
        except ValueError as e: return pg_new(s,u,str(e),f) or True
        keys=set(as_list(f.get("who"))); people=[p for p in roster() if p["key"] in keys]
        with A.db() as c:
            cur=c.execute("INSERT INTO pay_charges(name,type,event,event_date,due_date,amt_scout,amt_adult,notes,created_by,created,updated_by,updated) VALUES(:name,:type,:event,:event_date,:due_date,:amt_scout,:amt_adult,:notes,%d,%d,%d,%d)"%(u["id"],now,u["id"],now),ch)
            cid=cur.lastrowid; n=add_lines(c,u,cid,people,dict(ch,id=cid))
            log(c,u,"pay_charge_created",f'#{cid} {ch["name"]} ({ch["type"]}) scout {money(ch["amt_scout"]) or "TBD"} adult {money(ch["amt_adult"]) or "TBD"}; {n} people')
        return A.redirect(s,f"/leaders/payments/charge/{cid}") or True
    m=re.fullmatch(r"/leaders/payments/charge/(\d+)/(edit|delete|add)",path)
    if m:
        cid=int(m.group(1)); act=m.group(2)
        with A.db() as c:
            old=c.execute("SELECT * FROM pay_charges WHERE id=?",(cid,)).fetchone()
            if not old: return A.redirect(s,"/leaders/payments") or True
            if act=="delete":
                n=c.execute("SELECT COUNT(*) FROM pay_tx t JOIN pay_lines l ON l.id=t.line_id WHERE l.charge_id=?",(cid,)).fetchone()[0]
                c.execute("DELETE FROM pay_charges WHERE id=?",(cid,)); log(c,u,"pay_charge_deleted",f'#{cid} {old["name"]} ({n} payment entries removed)')
                return A.redirect(s,"/leaders/payments") or True
            if act=="add":
                keys=set(as_list(f.get("who"))); n=add_lines(c,u,cid,[p for p in roster() if p["key"] in keys],dict(old))
                log(c,u,"pay_people_added",f'#{cid} {old["name"]}: +{n}')
                return A.redirect(s,f"/leaders/payments/charge/{cid}") or True
            try: ch=parse_charge(f)
            except ValueError as e: return pg_charge(s,u,cid,q,str(e)) or True
            c.execute("UPDATE pay_charges SET name=:name,type=:type,event=:event,event_date=:event_date,due_date=:due_date,amt_scout=:amt_scout,amt_adult=:amt_adult,notes=:notes,updated_by=%d,updated=%d WHERE id=%d"%(u["id"],now,cid),ch)
            n=0
            if f.get("fill"):
                for k,a in (("scout",ch["amt_scout"]),("adult",ch["amt_adult"])):
                    if a is not None: n+=c.execute("UPDATE pay_lines SET due=?,updated_by=?,updated=? WHERE charge_id=? AND kind=? AND due IS NULL",(a,u["id"],now,cid,k)).rowcount
            chg=[k for k in ch if ch[k]!=old[k]]
            log(c,u,"pay_charge_edited",f'#{cid} {ch["name"]}: changed {", ".join(chg) or "nothing"}'+(f"; filled {n} blank amounts" if n else ""))
        return A.redirect(s,f"/leaders/payments/charge/{cid}") or True
    m=re.fullmatch(r"/leaders/payments/line/(\d+)/(pay|edit|remove|waive|unwaive)",path)
    if m:
        lid=int(m.group(1)); act=m.group(2)
        with A.db() as c:
            l=c.execute("SELECT l.*,ch.name AS cname FROM pay_lines l JOIN pay_charges ch ON ch.id=l.charge_id WHERE l.id=?",(lid,)).fetchone()
            if not l: return A.redirect(s,"/leaders/payments") or True
            dflt=f'/leaders/payments/charge/{l["charge_id"]}'; who=f'{l["name"]} on #{l["charge_id"]} {l["cname"]}'; anc=f"#l{lid}"
            if act=="remove":
                c.execute("DELETE FROM pay_lines WHERE id=?",(lid,)); log(c,u,"pay_person_removed",who); return goback(s,f,dflt) or True
            if act in ("waive","unwaive"):
                wv=1 if act=="waive" else 0
                c.execute("UPDATE pay_lines SET waived=?,updated_by=?,updated=? WHERE id=?",(wv,u["id"],now,lid))
                k=0 if wv else c.execute("DELETE FROM pay_tx WHERE line_id=? AND method='Waived' AND cents=0",(lid,)).rowcount
                log(c,u,"pay_waived" if wv else "pay_unwaived",who+(f" (removed {k} $0 waiver entr{'y' if k==1 else 'ies'})" if k else ""))
                return goback(s,f,dflt,anc) or True
            if act=="edit":
                try: due=cents(f.get("due"))
                except ValueError: return pg_charge(s,u,l["charge_id"],{},"Amount owed must be dollars, like 120 or 120.00.") or True
                wv=1 if str(f.get("waived"))=="1" else 0; note=str(f.get("note","")).strip()[:200]
                c.execute("UPDATE pay_lines SET due=?,waived=?,note=?,updated_by=?,updated=? WHERE id=?",(due,wv,note,u["id"],now,lid))
                log(c,u,"pay_line_edited",f'{who}: due {money(l["due"]) or "TBD"} -> {money(due) or "TBD"}, waived {l["waived"]} -> {wv}'+("; note changed" if note!=l["note"] else ""))
                return goback(s,f,dflt,anc) or True
            meth=f.get("method")
            try: am=cents(f.get("amount")); d=ddate(f.get("date"))
            except ValueError: return pg_charge(s,u,l["charge_id"],{},"Check the payment amount (like 25 or 25.00) and the date.") or True
            if meth not in METHODS or not d: return pg_charge(s,u,l["charge_id"],{},"Pick how they paid and the date.") or True
            if meth=="Waived":
                c.execute("UPDATE pay_lines SET waived=1,updated_by=?,updated=? WHERE id=?",(u["id"],now,lid)); am=am or 0
            elif not am: return pg_charge(s,u,l["charge_id"],{},"Enter the amount received.") or True
            c.execute("INSERT INTO pay_tx(line_id,cents,method,date,ref,note,recorded_by,created) VALUES(?,?,?,?,?,?,?,?)",(lid,am,meth,d,str(f.get("ref","")).strip()[:40],str(f.get("note","")).strip()[:200],u["id"],now))
            log(c,u,"pay_recorded",f'{who}: {money(am)} {meth} {d}'+(f' ref {str(f.get("ref","")).strip()[:40]}' if f.get("ref") else ""))
        return goback(s,f,dflt,anc) or True
    m=re.fullmatch(r"/leaders/payments/tx/(\d+)/delete",path)
    if m:
        with A.db() as c:
            t=c.execute("SELECT t.*,l.name,l.charge_id,l.id AS lid FROM pay_tx t JOIN pay_lines l ON l.id=t.line_id WHERE t.id=?",(int(m.group(1)),)).fetchone()
            if not t: return A.redirect(s,"/leaders/payments") or True
            c.execute("DELETE FROM pay_tx WHERE id=?",(t["id"],))
            if t["method"]=="Waived": c.execute("UPDATE pay_lines SET waived=0 WHERE id=?",(t["lid"],))
            log(c,u,"pay_entry_removed",f'{t["name"]} on #{t["charge_id"]}: {money(t["cents"])} {t["method"]} {t["date"]}')
        return goback(s,f,f'/leaders/payments/charge/{t["charge_id"]}',f'#l{t["lid"]}') or True
    return s.send(404,"Not found","text/plain") or True

# ---------- Scoutbook-only read-only views (2026-11-11) ----------
# Earlier functions in this file (manual charge forms and POST handlers) are
# unused. Existing pay_charges / pay_lines / pay_tx rows are left in the
# database but hidden from the main views.

def nav(B,on):
    # Simple items list — Upcoming & recent events sits after Scoutbook accounts.
    items=[
        ("accounts","/leaders/payments","Scoutbook accounts"),  # 2026-11-11 (Unit Leader): default view
        ("charges","/leaders/payments/charges","Charges"),
        ("people","/leaders/payments/people","By family"),
        ("events","/leaders/payments/events","Upcoming & recent events"),
        ("log","/leaders/payments/log","Log"),
    ]
    return '<nav class=paynav aria-label="Payments sections">'+"".join(
        f'<a class="{"on" if k==on else ""}" href="{B}{h}">{l}</a>' for k,h,l in items
    )+'</nav>'

def route(s,u,path,method,q,f):
    if not (path=="/leaders/payments" or path.startswith("/leaders/payments/")):
        return False
    ensure()
    import payments_sb as SB
    if method=="POST":
        return SB.blocked_write(s)
    if method!="GET":
        return s.send(405,"Method not allowed","text/plain") or True
    if SB.route_get(__import__("sys").modules[__name__],s,u,path,q):
        return True
    return s.send(404,A.G["page"]("Not found","<h2>Not found</h2>")) or True
