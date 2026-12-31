"""Troop 456 Adult Leaders area: dashboard, document sections, finances, tasks, templates, privacy FAQ.
Structure modeled on a leader dashboard layout (Home / Program / Resources / Admin); starts empty, no data copied."""
import os, re, time, json, secrets, datetime as dt, html, urllib.parse
from collections import OrderedDict
import app as A
esc=lambda v: html.escape(str(v if v is not None else ""))
SECTIONS={
 "committee":("Committee docs","Minutes, agendas, plans, policies and reports from the troop committee.",["Minutes","Agenda","Annual plan","Policy","Report","Recharter","Other"]),
 "smasm":("SM / ASM docs","Scoutmaster and Assistant Scoutmaster working documents: program plans, playbooks, training and event records.",["Program plan","Event record","Playbook","Advancement","Training","Safety / tour plan","Other"]),
 "finance":("Finance docs","Budgets, treasurer reports, fundraising and dues records. Receipts can also be logged in the register below.",["Budget","Treasurer report","Receipt","Fundraising","Dues","Bank / audit","Other"]),
}
RECEIPT_CATS=["Campout","Summer camp","Service","Fundraising / dues","Equipment","Program","Advancement / awards","Training","Administration","Other"]
TASK_CATS=["Program","Outdoor","Advancement","Finance","Membership","Training","Equipment","Fundraising","Administration","Other"]
TASK_ST=["Open","In progress","Done","Dropped"]
DOC_EXT={".pdf":"application/pdf",".docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document",".xlsx":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",".pptx":"application/vnd.openxmlformats-officedocument.presentationml.presentation",".txt":"text/plain; charset=utf-8",".md":"text/plain; charset=utf-8",".csv":"text/csv; charset=utf-8",".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png"}
INLINE={".pdf",".txt",".md",".jpg",".jpeg",".png"}
MAX=15*1024*1024
def ddir(): d=os.path.join(A.G["D"],"data","leaderdocs"); os.makedirs(d,mode=0o700,exist_ok=True); return d
def init_tables(c):
    c.executescript("""
CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, section TEXT NOT NULL, category TEXT NOT NULL, title TEXT NOT NULL, date TEXT NOT NULL, notes TEXT DEFAULT '', stored TEXT, filename TEXT, size INTEGER, uploaded_by INTEGER REFERENCES users(id), created INTEGER);
CREATE TABLE IF NOT EXISTS receipts(id INTEGER PRIMARY KEY, date TEXT NOT NULL, vendor TEXT NOT NULL, cents INTEGER NOT NULL, category TEXT NOT NULL, event TEXT DEFAULT '', notes TEXT DEFAULT '', doc_id INTEGER REFERENCES docs(id) ON DELETE SET NULL, created_by INTEGER REFERENCES users(id), created INTEGER);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, action TEXT NOT NULL, category TEXT NOT NULL, owner TEXT DEFAULT '', due TEXT, status TEXT NOT NULL DEFAULT 'Open', notes TEXT DEFAULT '', created_by INTEGER REFERENCES users(id), updated INTEGER);
""")
CSS=""".kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:10px 0}.kpi{background:rgba(255,255,255,.88);border-radius:12px;padding:10px 12px;border-left:5px solid #c8102e}.kpi b{display:block;font-size:1.7em;color:#7a0000}.kpi span{font-size:.85em;color:#444}
.lgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}.lcardl{background:rgba(255,255,255,.9);border-radius:12px;padding:10px 14px}.lcardl h3{margin:4px 0 8px;color:#7a0000;font-size:1.05em}
.qlinks{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:10px 0}.qlinks a{background:#c8102e;color:#fff;border-radius:10px;padding:10px;text-decoration:none;font-weight:bold;text-align:center}.qlinks a small{display:block;font-weight:normal;color:#ffe9a8;font-size:.78em}
.dl{list-style:none;padding:0;margin:0}.dl li{padding:7px 0;border-bottom:1px solid #eee;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.dl .cat{background:#7a0000;color:#fff;border-radius:4px;padding:1px 7px;font-size:.78em}.dl .meta{color:#666;font-size:.85em}
.empty{color:#555;font-style:italic}.subt{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.subt a{padding:6px 12px;border-radius:18px;background:#fff;border:2px solid #c8102e;color:#c8102e;text-decoration:none;font-weight:bold;font-size:.9em}.subt a.on{background:#c8102e;color:#ffd200}
.bar{display:flex;align-items:center;gap:8px;margin:4px 0;font-size:.9em}.bar i{display:block;height:14px;background:#c8102e;border-radius:4px}.bar span{min-width:150px}
table.lt{width:100%;border-collapse:collapse;font-size:.9em;background:#fff}table.lt th,table.lt td{border-bottom:1px solid #ddd;padding:5px;text-align:left;vertical-align:top}table.lt th{background:#7a0000;color:#fff}
.inl{display:inline}.inl button,.inl select{width:auto;padding:3px 8px;font-size:12px;margin:0}.faq details{background:rgba(255,255,255,.92);border-radius:10px;padding:8px 12px;margin:8px 0}.faq summary{font-weight:bold;cursor:pointer;color:#7a0000}
@media(max-width:700px){table.lt .hm{display:none}.bar span{min-width:100px}}"""
def money(c): return f"${c/100:,.2f}"
def users(c): return {r["id"]:r["display"] for r in c.execute("SELECT id,display FROM users")}
def doc_li(d,un,s,u,show_sec=False):
    B=A.G["BASE"]; ext=os.path.splitext(d["stored"] or "")[1]
    f=""
    if d["stored"]:
        v=f'<a href="{B}/leaders/doc/{d["id"]}?inline=1" target=_blank rel=noopener>View</a> · ' if ext in INLINE else ""
        f=f'{v}<a href="{B}/leaders/doc/{d["id"]}">Download</a> <span class=meta>({(d["size"] or 0)//1024+1} KB)</span>'
    sec=f'<span class=meta>{esc(SECTIONS[d["section"]][0])}</span> ' if show_sec else ""
    dl=f'<form class=inl method=post action="{B}/leaders/doc/{d["id"]}/delete" onsubmit="return confirm(\'Delete this document?\')">{A.hidden_csrf(s)}<button>Delete</button></form>' if (u["role"]=="admin" or d["uploaded_by"]==u["id"]) and not show_sec else ""
    n=f'<br><small>{esc(d["notes"])}</small>' if d["notes"] else ""
    return f'<li><span class=cat>{esc(d["category"])}</span> {sec}<b>{esc(d["title"])}</b> <span class=meta>{esc(d["date"])} · {esc(un.get(d["uploaded_by"],"?"))}</span> {f} {dl}{n}</li>'
def upload_form(s,sec,extra=""):
    B=A.G["BASE"]; cats="".join(f"<option>{esc(x)}</option>" for x in SECTIONS[sec][2])
    return f'''<details class=box{extra}><summary><b>+ Upload a document</b></summary><form class=f method=post action="{B}/leaders/docs/{sec}" enctype="multipart/form-data">{A.hidden_csrf(s)}
<label>Category <select name=category>{cats}</select></label><label>Date <input type=date name=date required value="{dt.date.today().isoformat()}"></label><label>Title <input name=title maxlength=120 required></label>
<label>File (PDF, DOCX, XLSX, PPTX, CSV, TXT, MD, JPG, PNG; up to 15 MB) <input type=file name=file required accept="{",".join(DOC_EXT)}"></label><label>Notes (optional) <input name=notes maxlength=300></label>
<p style="font-size:.85em">Leader-only. Don't upload medical forms or youth personal records here; those stay in Scoutbook / with the Scoutmaster.</p><button>Upload</button></form></details>'''
def pg_docs(s,u,sec,q,err=""):
    title,desc,cats=SECTIONS[sec]; B=A.G["BASE"]; cat=q.get("cat",[""])[0]
    with A.db() as c:
        un=users(c); rows=c.execute("SELECT * FROM docs WHERE section=? "+("AND category=? " if cat in cats else "")+"ORDER BY date DESC,id DESC",(sec,cat) if cat in cats else (sec,)).fetchall()
        cnt={r[0]:r[1] for r in c.execute("SELECT category,COUNT(*) FROM docs WHERE section=? GROUP BY category",(sec,))}
    base=f"{B}/leaders/{sec}"
    sub=f'<div class=subt><a class="{"" if cat in cats else "on"}" href="{base}">All ({sum(cnt.values())})</a>'+"".join(f'<a class="{"on" if cat==x else ""}" href="{base}?cat={urllib.parse.quote(x)}">{esc(x)} ({cnt.get(x,0)})</a>' for x in cats)+'</div>'
    lst="".join(doc_li(d,un,s,u) for d in rows) or f'<li class=empty>No {esc(title.lower())} yet. Upload the first one above.</li>'
    s._mtitle=title
    return A.shell(s,u,sec,f'<style>{CSS}</style><h2 class=mdesk>{esc(title)}</h2><p>{esc(desc)}</p>{err}{upload_form(s,sec," open" if err else "")}{sub}<div class=box><ul class=dl>{lst}</ul></div>')
def save_upload(s,u,sec,fields,files):
    cats=SECTIONS[sec][2]; cat=fields.get("category",""); date=fields.get("date",""); title=fields.get("title","").strip()[:120]
    if cat not in cats or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date) or not title: return None,"Choose a category, a date and a title."
    fn,data=files.get("file",("",b""))
    if not fn or not data: return None,"Attach a file."
    name=A.G["safe_name"](fn); ext=os.path.splitext(name)[1].lower()
    if ext not in DOC_EXT: return None,"File type not allowed."
    if len(data)>MAX: return None,"File too large (max 15 MB)."
    stored=secrets.token_hex(10)+ext; fd=os.open(os.path.join(ddir(),stored),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f: f.write(data)
    with A.db() as c:
        cur=c.execute("INSERT INTO docs(section,category,title,date,notes,stored,filename,size,uploaded_by,created) VALUES(?,?,?,?,?,?,?,?,?,?)",(sec,cat,title,date,fields.get("notes","").strip()[:300],stored,name,len(data),u["id"],int(time.time())))
        A.audit(c,u["id"],"doc_uploaded",f"{sec} #{cur.lastrowid} {title}"); return cur.lastrowid,None
def read_multipart(s):
    try: ln=int(s.headers.get("Content-Length",0))
    except ValueError: ln=0
    if ln<=0 or ln>MAX+256*1024: s.close_connection=True; return None,None,"Upload too large (max 15 MB)."
    body=s.rfile.read(ln); ct=s.headers.get("Content-Type","")
    if ct.startswith("multipart/form-data"): fl,fi=A.G["parse_multipart"](s.headers,body)
    else: fl={k:v[0] for k,v in urllib.parse.parse_qs(body.decode("utf-8","replace")).items()}; fi={}
    if not A.ok_csrf(s,fl): return None,None,"Form expired. Please reload and try again."
    return fl,fi,None
# ---------- Finances
def pg_finance(s,u,q,err=""):
    B=A.G["BASE"]; yr=q.get("y",[str(dt.date.today().year)])[0]
    if not re.fullmatch(r"\d{4}",yr): yr=str(dt.date.today().year)
    with A.db() as c:
        un=users(c); rs=c.execute("SELECT * FROM receipts WHERE substr(date,1,4)=? ORDER BY date DESC,id DESC",(yr,)).fetchall()
        docs=c.execute("SELECT * FROM docs WHERE section='finance' ORDER BY date DESC,id DESC LIMIT 50").fetchall()
        yrs=sorted({r[0] for r in c.execute("SELECT DISTINCT substr(date,1,4) FROM receipts")}|{str(dt.date.today().year)},reverse=True)
    tot=sum(r["cents"] for r in rs); bycat={}; byev={}
    for r in rs: bycat[r["category"]]=bycat.get(r["category"],0)+r["cents"]; byev[r["event"] or "(no event)"]=byev.get(r["event"] or "(no event)",0)+r["cents"]
    mx=max(bycat.values() or [1])
    bars="".join(f'<div class=bar><span>{esc(k)}</span><i style="width:{max(4,int(220*v/mx))}px"></i>{money(v)}</div>' for k,v in sorted(bycat.items(),key=lambda x:-x[1])) or '<p class=empty>No receipts logged for this year.</p>'
    evt="".join(f'<tr><td>{esc(k)}</td><td>{money(v)}</td></tr>' for k,v in sorted(byev.items(),key=lambda x:-x[1]))
    def rrow(r):
        rc=f' <a href="{B}/leaders/doc/{r["doc_id"]}?inline=1" target=_blank>receipt</a>' if r["doc_id"] else ""
        dl=""
        if u["role"]=="admin" or r["created_by"]==u["id"]: dl=f'<form class=inl method=post action="{B}/leaders/finance/receipt/{r["id"]}/delete" onsubmit="return confirm(&#39;Delete this receipt entry?&#39;)">'+A.hidden_csrf(s)+'<button>&times;</button></form>'
        return f'<tr><td>{esc(r["date"])}</td><td>{esc(r["vendor"])}</td><td>{money(r["cents"])}</td><td>{esc(r["category"])}</td><td class=hm>{esc(r["event"])}</td><td class=hm>{esc(r["notes"])}{rc}</td><td>{dl}</td></tr>'
    rows="".join(rrow(r) for r in rs)
    ycat="".join(f"<option>{x}</option>" for x in RECEIPT_CATS)
    yl=" ".join(f'<a class="{"on" if y==yr else ""}" href="{B}/leaders/finance?y={y}">{y}</a>' for y in yrs)
    form=f'''<details class=box{" open" if err else ""}><summary><b>+ Log a receipt</b></summary><form class=f method=post action="{B}/leaders/finance/receipt" enctype="multipart/form-data">{A.hidden_csrf(s)}
<label>Date <input type=date name=date required value="{dt.date.today().isoformat()}"></label><label>Vendor <input name=vendor maxlength=80 required></label><label>Amount ($) <input name=amount inputmode=decimal pattern="[0-9]+(\\.[0-9]{{1,2}})?" required></label>
<label>Category <select name=category>{ycat}</select></label><label>Event (optional, e.g. "November campout") <input name=event maxlength=80></label><label>Notes (optional) <input name=notes maxlength=200></label>
<label>Receipt image or PDF (optional) <input type=file name=file accept=".pdf,.jpg,.jpeg,.png"></label><button>Save receipt</button></form></details>'''
    dl="".join(doc_li(d,un,s,u) for d in docs) or '<li class=empty>No finance documents yet.</li>'
    s._mtitle="Finances"
    body=f'''<style>{CSS}</style><h2 class=mdesk>Finances</h2><p>Leader-only. A simple receipt register with totals by category and by event, plus finance documents (budgets, treasurer reports). The Treasurer's books remain the official record.</p><p><a href="{B}/leaders/payments"><b>Payments tracker &rarr;</b></a> who has paid campout fees, dues and registration.</p>{err}
<div class=subt>{yl}</div><div class=kpis><div class=kpi><b>{len(rs)}</b><span>Receipts logged ({yr})</span></div><div class=kpi><b>{money(tot)}</b><span>Total spent ({yr})</span></div><div class=kpi><b>{len(bycat)}</b><span>Categories used</span></div></div>{form}
<div class=lgrid><div class=lcardl><h3>Spending by category</h3>{bars}</div><div class=lcardl><h3>Spending by event</h3>{"<table class=lt><tr><th>Event</th><th>Total</th></tr>"+evt+"</table>" if evt else "<p class=empty>Nothing yet.</p>"}</div></div>
<h3>Receipt register ({yr})</h3><div class=box style="overflow-x:auto">{"<table class=lt><tr><th>Date</th><th>Vendor</th><th>Amount</th><th>Category</th><th class=hm>Event</th><th class=hm>Notes</th><th></th></tr>"+rows+"</table>" if rows else "<p class=empty>No receipts logged yet.</p>"}</div>
<h3>Finance documents</h3>{upload_form(s,"finance")}<div class=box><ul class=dl>{dl}</ul></div>'''
    return A.shell(s,u,"finance",body)
def save_receipt(s,u,fl,fi):
    date=fl.get("date",""); vendor=fl.get("vendor","").strip()[:80]; cat=fl.get("category",""); am=fl.get("amount","").strip().replace("$","").replace(",","")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date) or not vendor or cat not in RECEIPT_CATS or not re.fullmatch(r"\d+(\.\d{1,2})?",am): return "Check the date, vendor, amount and category."
    did=None; fn,data=fi.get("file",("",b""))
    if fn and data:
        did,e=save_upload(s,u,"finance",{"category":"Receipt","date":date,"title":f"Receipt: {vendor}"[:120],"notes":fl.get("event","")[:300]},fi)
        if e: return e
    with A.db() as c:
        cur=c.execute("INSERT INTO receipts(date,vendor,cents,category,event,notes,doc_id,created_by,created) VALUES(?,?,?,?,?,?,?,?,?)",(date,vendor,round(float(am)*100),cat,fl.get("event","").strip()[:80],fl.get("notes","").strip()[:200],did,u["id"],int(time.time())))
        A.audit(c,u["id"],"receipt_logged",f"#{cur.lastrowid} {vendor} {am}")
# ---------- Tasks
def pg_tasks(s,u,q,err=""):
    B=A.G["BASE"]; st=q.get("st",["Open"])[0]; st=st if st in TASK_ST else "Open"
    with A.db() as c:
        cnt={r[0]:r[1] for r in c.execute("SELECT status,COUNT(*) FROM tasks GROUP BY status")}
        ts=c.execute("SELECT * FROM tasks WHERE status=? ORDER BY CASE WHEN due IS NULL OR due='' THEN 1 ELSE 0 END,due,id",(st,)).fetchall()
    today=dt.date.today().isoformat()
    sub='<div class=subt>'+"".join(f'<a class="{"on" if x==st else ""}" href="{B}/leaders/tasks?st={urllib.parse.quote(x)}">{x} ({cnt.get(x,0)})</a>' for x in TASK_ST)+'</div>'
    def row(t):
        od=' style="color:#a0001c;font-weight:bold"' if t["due"] and t["due"]<today and t["status"] in ("Open","In progress") else ""
        opts="".join(f'<option{" selected" if x==t["status"] else ""}>{x}</option>' for x in TASK_ST)
        mv=f'<form class=inl method=post action="{B}/leaders/tasks/{t["id"]}">{A.hidden_csrf(s)}<select name=status onchange="this.form.submit()">{opts}</select><noscript><button>Set</button></noscript></form>'
        dl=f' <form class=inl method=post action="{B}/leaders/tasks/{t["id"]}/delete" onsubmit="return confirm(\'Delete this task?\')">{A.hidden_csrf(s)}<button>&times;</button></form>'
        return f'<tr><td><b>{esc(t["action"])}</b>{"<br><small>"+esc(t["notes"])+"</small>" if t["notes"] else ""}</td><td class=hm>{esc(t["category"])}</td><td>{esc(t["owner"])}</td><td{od}>{esc(t["due"] or "")}</td><td>{mv}{dl}</td></tr>'
    rows="".join(row(t) for t in ts)
    cats="".join(f"<option>{x}</option>" for x in TASK_CATS)
    form=f'''<details class=box{" open" if err else ""}><summary><b>+ Add a task</b></summary><form class=f method=post action="{B}/leaders/tasks/new">{A.hidden_csrf(s)}
<label>Action <input name=action maxlength=160 required placeholder="e.g. Reserve campsite for the spring campout"></label><label>Category <select name=category>{cats}</select></label>
<label>Owner (role or adult leader, free text) <input name=owner maxlength=60 placeholder="e.g. Committee Chair"></label><label>Due date (optional) <input type=date name=due></label><label>Notes (optional) <input name=notes maxlength=300></label><button>Add task</button></form></details>'''
    s._mtitle="Tasks"
    return A.shell(s,u,"tasks",f'<style>{CSS}</style><h2 class=mdesk>Adult task tracker</h2><p>Action items for the committee, Scoutmaster and ASMs (approvals, money, registrations, venues, compliance). Change a task\'s status to move it between tabs. Overdue dates show in red.</p>{err}{form}{sub}<div class=box style="overflow-x:auto">{"<table class=lt><tr><th>Action</th><th class=hm>Category</th><th>Owner</th><th>Due</th><th>Status</th></tr>"+rows+"</table>" if rows else "<p class=empty>No "+st.lower()+" tasks.</p>"}</div>')
# ---------- Templates (blank, T456-branded, written for T456)
TEMPLATES={
 "committee-minutes":("Committee meeting minutes","""# Troop 456 Committee Meeting: Minutes

- Date / time / location:
- Presiding (Committee Chair or designee):
- Recorder (Secretary):
- Committee members present:
- Leaders and guests present:
- Quorum present? (Y/N)

## 1. Approval of previous minutes
-

## 2. Reports
- Scoutmaster:
- Treasurer (balance, income, expenses):
- Advancement:
- Outdoor / activities:
- Membership:
- Training:
- Equipment / Quartermaster:

## 3. Old business
-

## 4. New business
-

## 5. Decisions and votes
| Motion | Moved / seconded | Result |
|--------|------------------|--------|

## 6. Action items
| Action | Owner (role) | Due |
|--------|--------------|-----|

## 7. Next meeting
- Date / time / location:
"""),
 "plc-minutes":("PLC meeting notes","""# Troop 456 Patrol Leaders' Council: Notes

- Date / location:
- Run by (Senior Patrol Leader):
- Patrols represented:
- Adult advisor(s) present (Scoutmaster / ASM):

## Review of last meeting / last outing
- What went well:
- What to improve:

## Upcoming troop meetings (who teaches what)
| Date | Main event / skill | Lead patrol or youth leader |
|------|--------------------|-----------------------------|

## Upcoming outing
- Destination / dates:
- Patrol duties (menus, gear, duty roster):

## Decisions
-

## Items for adult leaders (approvals, money, transport, venues)
-

(Use roles or first names only. No full names on anything that may be posted publicly.)
"""),
 "plc-planning":("PLC monthly planning sheet","""# Troop 456 PLC Planning Sheet: Month of ________

Monthly theme / focus:
Outing for the month:

| Week | Date | Opening | Skills instruction | Patrol meeting | Interpatrol activity | Closing | Lead |
|------|------|---------|--------------------|----------------|----------------------|---------|------|
| 1 | | | | | | | |
| 2 | | | | | | | |
| 3 | | | | | | | |
| 4 | | | | | | | |

Advancement opportunities this month:
Service opportunity:
Equipment needed (QM):
"""),
 "event-plan":("Event / outing plan","""# Troop 456 Event Plan

- Event name:
- Dates / times:
- Location and address of the site:
- Event lead (adult role):        Youth lead (role):
- Purpose / program goals:

## Safety and compliance
- Guide to Safe Scouting reviewed? (Y/N)
- Two registered adult leaders, YPT current (Y/N)
- Annual Health & Medical Records collected (Y/N)
- Activity-specific training or permits needed:
- Nearest hospital / emergency plan:

## Logistics
- Transportation plan:
- Gear list / trailer:
- Food / patrol menus:
- Budget (fees, food, transport):        Cost per Scout:

## Schedule
| Time | Activity |
|------|----------|

## After the event
- Attendance count (no names here):
- What went well / what to change:
- Receipts logged in Finances? (Y/N)
"""),
 "parent-summary":("Parent / family update","""# Troop 456 Family Update: ________ (month)

## Coming up
| Date | Event | What to bring / notes |
|------|-------|-----------------------|

## Recent highlights
-

## Reminders
- RSVP for events in the Stack App.
- Annual Health & Medical Record forms due:
- Dues / fees:

## Questions?
Contact the Scoutmaster or Committee Chair through the troop's usual channel.
"""),
 "playbook":("Event playbook (repeatable event)","""# Troop 456 Playbook: ________ (e.g. Popcorn sale, Court of Honor, Memorial Day flags)

- When it happens each year:
- Owner (role):
- Lead time needed:

## Checklist by timeline
| When | Task | Owner (role) |
|------|------|--------------|
| 8 weeks before | | |
| 4 weeks before | | |
| 1 week before | | |
| Day of | | |
| After | | |

## Contacts and vendors (organizations only, no personal numbers)
-

## Lessons learned (update after each run)
-
"""),
}
def pg_templates(s,u):
    B=A.G["BASE"]
    cards="".join(f'<div class=lcardl><h3>{esc(t)}</h3><p style="font-size:.88em">{esc(b.splitlines()[0].lstrip("# "))}</p><a href="{B}/leaders/templates/{k}.md?inline=1" target=_blank>View</a> · <a href="{B}/leaders/templates/{k}.md">Download (.md)</a></div>' for k,(t,b) in TEMPLATES.items())
    s._mtitle="Templates"
    return A.shell(s,u,"templates",f'<style>{CSS}</style><h2 class=mdesk>Meeting &amp; event templates</h2><p>Blank Troop 456 templates so minutes and plans keep the same format month to month. Fill one in, then upload the finished copy to Committee docs or SM/ASM docs.</p><div class=lgrid>{cards}</div><p style="margin-top:12px">Printable patrol forms (binder, QM inventory, menus, gear sign-out) are on the public <a href="{B}/library">Library</a>.</p>')
# ---------- Privacy & online safety FAQ
FAQ=[("What does this website show publicly?","The home page, troop calendar, Library forms, patrol binders, Scribe's Corner and Scribe's Notes (except committee notes). Public pages carry no Scout full names, no phone numbers, emails or home addresses, and no medical information. Scouts are referred to by first name and last initial at most."),
("Do Scouts have accounts?","No. Accounts are for registered adult leaders and committee members only, approved by the troop admin. Scouts and families use the public pages and RSVP in the Stack App. Collecting no accounts or personal data from youth under 13 keeps us clear of COPPA (the federal Children's Online Privacy Protection Rule, 16 CFR Part 312)."),
("What is leader-only here?","Committee docs, SM/ASM docs, finances, committee notes and calendar editing. Even here, don't upload medical forms, youth applications or other youth personal records; those belong in Scoutbook or with the Scoutmaster."),
("How does Youth Protection apply online?","Scouting America's Youth Protection rules apply to digital communication: no one-on-one contact between an adult and a Scout. Another registered adult or the Scout's parent is copied on every message. This site has no messaging. Troop communication happens in the Stack App and other approved channels."),
("Where do RSVPs and gear tracking live?","RSVPs are in the Stack App. Gear checkout is on paper: use the Gear Sign-Out Sheet from the Library, kept in the trailer or by the Quartermaster."),
("Can I post photos of Scouts?","Only in group or activity shots, with no names in captions, and never if a family has opted out. When in doubt, leave it out."),
("How long is data kept?","Sign-in records and the audit log are kept for troop administration. Documents stay until a leader deletes them. Ask the admin to remove anything that's no longer needed. Review the Finance and Committee sections at each recharter."),
("Who do I contact about a privacy concern?","The troop admin or the Committee Chair. For Youth Protection concerns, follow Scouting America's reporting procedures (see the links below).")]
SRC=[("Scouting America: Youth Protection and Adult Leadership (Guide to Safe Scouting)","https://www.scouting.org/health-and-safety/gss/gss01/"),("Scouting America: Youth Protection training","https://www.scouting.org/training/youth-protection/"),("Guide to Safe Scouting","https://www.scouting.org/health-and-safety/gss/"),("COPPA Rule, 16 CFR Part 312 (eCFR)","https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-312")]
def pg_privacy(s,u):
    q="".join(f'<details><summary>{esc(a)}</summary><p>{esc(b)}</p></details>' for a,b in FAQ)
    src="".join(f'<li><a href="{h}" target=_blank rel=noopener>{esc(t)} &#8599;</a></li>' for t,h in SRC)
    s._mtitle="Privacy FAQ"
    return A.shell(s,u,"privacy",f'<style>{CSS}</style><h2 class=mdesk>Privacy &amp; online safety FAQ</h2><div class=faq>{q}</div><div class=box><h3>Sources</h3><ul>{src}</ul></div>')
# ---------- Dashboard
def pg_home(s,u):
    B=A.G["BASE"]; today=dt.date.today(); t30=(today+dt.timedelta(days=30)).isoformat(); td=today.isoformat()
    with A.db() as c:
        un=users(c)
        evs=c.execute("SELECT * FROM events WHERE substr(COALESCE(end,start),1,10)>=? ORDER BY start LIMIT 4",(td,)).fetchall()
        n30=c.execute("SELECT COUNT(*) FROM events WHERE substr(start,1,10) BETWEEN ? AND ?",(td,t30)).fetchone()[0]
        nd=c.execute("SELECT COUNT(*) FROM docs").fetchone()[0]
        spent=c.execute("SELECT COALESCE(SUM(cents),0) FROM receipts WHERE substr(date,1,4)=?",(str(today.year),)).fetchone()[0]
        docs=c.execute("SELECT * FROM docs ORDER BY created DESC LIMIT 5").fetchall()
        pend=c.execute("SELECT COUNT(*) FROM account_requests WHERE status='pending'").fetchone()[0] if u["role"]=="admin" else 0
    ev="".join(f'<div class=evl>{A.dchip(e)}<div><a href="{B}/leaders/calendar?event={e["id"]}"><b>{esc(e["title"])}</b></a><br><small>{esc(A.fmt_ev(e))}</small></div></div>' for e in evs) or '<p class=empty>No upcoming events. Add one in Calendar admin.</p>'
    dc="".join(doc_li(d,un,s,u,True) for d in docs) or '<li class=empty>No documents uploaded yet.</li>'
    ql=[("/leaders/calendar","Calendar admin","add / edit events"),("/leaders/committee","Committee docs","minutes, plans"),("/leaders/smasm","SM / ASM docs","program, playbooks"),("/leaders/finance","Finances","receipts, budget"),("/leaders/payments","Payments","who has paid"),("/leaders/whoswho","Who's Who","positions"),("/leaders/swim-health","Swim &amp; Health","swim tests, AHMR"),("/leaders/followup","Follow-up","committee checklist"),("/leaders/data","Scoutbook data","upload CSVs"),("/leaders/training","Training","YPT &amp; readiness"),("/leaders/mbc","MB Counselors","Eagle coverage"),("/leaders/notes","Notes","Scribe &amp; committee"),("/leaders/templates","Templates","minutes, plans"),("/leaders/privacy","Privacy FAQ","online safety")]+([("/leaders/admin","Admin",f"accounts{' · '+str(pend)+' pending' if pend else ''}")] if u["role"]=="admin" else [])
    qh="".join(f'<a href="{B}{h}">{t}<small>{d}</small></a>' for h,t,d in ql)
    s._mtitle="Adult Leaders"
    body=f'''<style>{CSS}</style><h2 class=mdesk>Adult Leaders: Home</h2>
<div class=kpis><div class=kpi data-k=info><svg class=ki viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18"/></svg><b>{n30}</b><span>Events next 30 days</span></div><div class=kpi data-k=mute><svg class=ki viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6z"/></svg><b>{nd}</b><span>Documents filed</span></div><div class=kpi data-k=ok><svg class=ki viewBox="0 0 24 24"><path d="M12 2v20M17 6H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg><b>{money(spent)}</b><span>Receipts {today.year}</span></div></div>
<div class=qlinks>{qh}</div>
{__import__("portal_ui").tribute()}<div class=lgrid><div class=lcardl><h3>Next events</h3>{ev}<p><a href="{B}/calendar">Public calendar</a> · RSVP in the Stack App</p></div>
<div class=lcardl><h3>Recently filed</h3><ul class=dl>{dc}</ul></div></div>'''
    import simple_theme as _ST
    if _ST.ON:  # 2026-11-11 simplify: at-a-glance first (KPIs, next events, filed), shortcuts next, extras collapsed
        top=[x for x in ql if x[0] in ("/leaders/calendar","/leaders/payments","/leaders/committee","/leaders/training","/leaders/whoswho","/leaders/admin")]
        qh="".join(f'<a href="{B}{h}">{t}<small>{d}</small></a>' for h,t,d in top)
        body=f'''<style>{CSS}</style><h2 class=mdesk>Adult Leaders: Home</h2>
<div class=kpis><div class=kpi data-k=info><b>{n30}</b><span>Events next 30 days</span></div><div class=kpi data-k=mute><b>{nd}</b><span>Documents filed</span></div><div class=kpi data-k=ok><b>{money(spent)}</b><span>Receipts {today.year}</span></div></div>
<div class=lgrid><div class=lcardl><h3>Next events</h3>{ev}<p><a href="{B}/calendar">Public calendar</a> · RSVP in the Stack App</p></div>
<div class=lcardl><h3>Recently filed</h3><ul class=dl>{dc}</ul></div></div>
<h3>Shortcuts</h3><div class=qlinks>{qh}</div><p class=meta>Everything else is in the menu on the left.</p>
<details class=lpmore><summary>Baden-Powell tribute &amp; knot of the day</summary><!--KNOT-->{__import__("portal_ui").tribute()}</details>'''
    return A.shell(s,u,"home",body)
# ---------- Router
def serve_file(s,u,d,inline):
    ext=os.path.splitext(d["stored"])[1]; fp=os.path.join(ddir(),d["stored"])
    if not os.path.isfile(fp): return s.send(404,"Not found","text/plain")
    disp=("inline" if inline and ext in INLINE else "attachment")+'; filename="'+d["filename"].replace('"',"")+'"'
    return s.send(200,open(fp,"rb").read(),DOC_EXT.get(ext,"application/octet-stream"),hdr=[("Content-Disposition",disp),("Cache-Control","no-store"),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","sandbox")])
def route_pre(s,u,path,method):
    """Multipart POSTs, handled before the generic form parser."""
    m=re.fullmatch(r"/leaders/docs/(committee|smasm|finance)",path)
    if method=="POST" and (m or path=="/leaders/finance/receipt"):
        fl,fi,e=read_multipart(s)
        q={}
        if not e:
            if m: _,e=save_upload(s,u,m.group(1),fl,fi)
            else: e=save_receipt(s,u,fl,fi)
        sec=m.group(1) if m else "finance"
        if e: return (pg_finance(s,u,q,f'<p class=err>{esc(e)}</p>') if sec=="finance" else pg_docs(s,u,sec,q,f'<p class=err>{esc(e)}</p>')) or True
        return A.redirect(s,"/leaders/"+sec) or True
    return False
def route(s,u,path,method,q,f):
    if path in ("/leaders","/leaders/","/leaders/home","/leaders/feed"): return pg_home(s,u) or True
    if path in ("/leaders/committee","/leaders/smasm") and method=="GET": return pg_docs(s,u,path.split("/")[2],q) or True
    if path=="/leaders/finance" and method=="GET": return pg_finance(s,u,q) or True
    m=re.fullmatch(r"/leaders/doc/(\d+)(/delete)?",path)
    if m:
        with A.db() as c:
            d=c.execute("SELECT * FROM docs WHERE id=?",(int(m.group(1)),)).fetchone()
            if not d: return s.send(404,"Not found","text/plain") or True
            if not m.group(2): return serve_file(s,u,d,"inline" in q) or True
            if method!="POST" or not (u["role"]=="admin" or d["uploaded_by"]==u["id"]): return s.send(403,"Forbidden","text/plain") or True
            c.execute("UPDATE receipts SET doc_id=NULL WHERE doc_id=?",(d["id"],)); c.execute("DELETE FROM docs WHERE id=?",(d["id"],)); A.audit(c,u["id"],"doc_deleted",f"#{d['id']} {d['title']}")
        try: os.remove(os.path.join(ddir(),d["stored"]))
        except OSError: pass
        return A.redirect(s,"/leaders/"+d["section"]) or True
    m=re.fullmatch(r"/leaders/finance/receipt/(\d+)/delete",path)
    if m and method=="POST":
        with A.db() as c:
            r=c.execute("SELECT * FROM receipts WHERE id=?",(int(m.group(1)),)).fetchone()
            if r and (u["role"]=="admin" or r["created_by"]==u["id"]): c.execute("DELETE FROM receipts WHERE id=?",(r["id"],)); A.audit(c,u["id"],"receipt_deleted",f"#{r['id']}")
        return A.redirect(s,"/leaders/finance") or True
    if path=="/leaders/tasks" or path.startswith("/leaders/tasks/"): return A.redirect(s,"/leaders") or True   # Action/task tracker retired 2026-10-20 (table kept)
    m=re.fullmatch(r"/leaders/tasks/(new|\d+)(/delete)?",path)
    if m and method=="POST":
        err=0
        with A.db() as c:
            if m.group(1)=="new":
                a=str(f.get("action","")).strip()[:160]; cat=f.get("category"); due=str(f.get("due","")).strip()
                if not a or cat not in TASK_CATS or (due and not re.fullmatch(r"\d{4}-\d{2}-\d{2}",due)): err=1
                else:
                    cur=c.execute("INSERT INTO tasks(action,category,owner,due,status,notes,created_by,updated) VALUES(?,?,?,?,?,?,?,?)",(a,cat,str(f.get("owner","")).strip()[:60],due,"Open",str(f.get("notes","")).strip()[:300],u["id"],int(time.time()))); A.audit(c,u["id"],"task_added",f"#{cur.lastrowid}"); st="Open"
            elif m.group(2): c.execute("DELETE FROM tasks WHERE id=?",(int(m.group(1)),)); A.audit(c,u["id"],"task_deleted",m.group(1)); st=f.get("back","Open")
            else:
                st=f.get("status")
                if st not in TASK_ST: st="Open"
                c.execute("UPDATE tasks SET status=?,updated=? WHERE id=?",(st,int(time.time()),int(m.group(1)))); A.audit(c,u["id"],"task_status",f"#{m.group(1)} {st}")
        if err: return pg_tasks(s,u,q,'<p class=err>Add an action and a category.</p>') or True
        return A.redirect(s,"/leaders/tasks?st="+urllib.parse.quote(st if st in TASK_ST else "Open")) or True
    if path=="/leaders/templates": return pg_templates(s,u) or True
    m=re.fullmatch(r"/leaders/templates/([a-z-]+)\.md",path)
    if m and m.group(1) in TEMPLATES:
        return s.send(200,TEMPLATES[m.group(1)][1].encode(),"text/plain; charset=utf-8",hdr=[("Content-Disposition",("inline" if "inline" in q else "attachment")+f'; filename="T456_{m.group(1)}_template.md"'),("Cache-Control","no-store")]) or True
    if path=="/leaders/privacy": return pg_privacy(s,u) or True
    return False
# ================= Training Tracker & Merit Badge Counselors (leader-only; names never leave /leaders) =================
import csv, io
TCODES=[("SYT","Safeguarding Youth (YPT)",True),("HazWx","Hazardous Weather",True),("SSD","Safe Swim Defense",True),("SafetyAfloat","Safety Afloat",True),("ClimbOn","Climb On Safely",True),("TrekSafely","Trek Safely",True),("RSO","Shooting Range Officer",True),("WFA","Wilderness First Aid",True),("CPR","CPR / AED",True),("PositionSpecific","Position-specific",False),("IOLS","IOLS",False),("WoodBadge","Wood Badge",False),("AHMR_AB","AHMR Part A/B",True),("AHMR_C","AHMR Part C",True),("SwimClass","Swim classification",True)]
TC=[c for c,_,_ in TCODES]
READY=[("Campout",["SYT","HazWx","AHMR_AB"]),("Water",["SYT","HazWx","SSD","SafetyAfloat","SwimClass"]),("Climbing",["SYT","ClimbOn"]),("Shooting",["SYT","RSO"]),("High adventure",["SYT","HazWx","TrekSafely","WFA","CPR","AHMR_AB","AHMR_C"])]
KEYW=[("SYT",["safeguarding","youth protection","ypt","y01"]),("HazWx",["hazardous weather"]),("SSD",["safe swim"]),("SafetyAfloat",["safety afloat"]),("ClimbOn",["climb on"]),("TrekSafely",["trek safely"]),("RSO",["range safety","rso","range master"]),("WFA",["wilderness first aid"]),("CPR",["cpr","aed"]),("IOLS",["outdoor leader skills","iols"]),("WoodBadge",["wood badge"]),("PositionSpecific",["position specific","position-specific","scoutmaster and assistant","committee challenge","troop committee"])]
def tinit(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS tleaders(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, position TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS trecs(leader_id INTEGER REFERENCES tleaders(id) ON DELETE CASCADE, code TEXT, val TEXT, PRIMARY KEY(leader_id,code));
CREATE TABLE IF NOT EXISTS mleaders(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, position TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS mbc(leader_id INTEGER REFERENCES mleaders(id) ON DELETE CASCADE, badge TEXT, PRIMARY KEY(leader_id,badge));""")
    sd=os.path.join(A.G["D"],"data","seed")
    for fn,kind in (("leader_tracker_DRAFT_PII.csv","t"),("mbc_coverage_DRAFT_PII.csv","m")):
        p=os.path.join(sd,fn); tb="tleaders" if kind=="t" else "mleaders"
        if os.path.isfile(p) and not c.execute(f"SELECT 1 FROM {tb}").fetchone():
            (timport if kind=="t" else mimport)(c,open(p,encoding="utf-8-sig").read())
_init0=init_tables
def init_tables(c): _init0(c); tinit(c)
def tstatus(v):
    v=(v or "").strip().lower(); today=dt.date.today()
    if not v or v in ("missing","missing-data","unknown","no","n"): return "missing",""
    if v in ("done","yes","y","current","complete","completed"): return "current",""
    try: d=dt.date.fromisoformat(v[:10])
    except ValueError: return "missing",""
    if d<today: return "expired",d.isoformat()
    if d<=today+dt.timedelta(days=90): return "expiring",d.isoformat()
    return "current",d.isoformat()
def _date(x):
    x=(x or "").strip()
    for f in ("%Y-%m-%d","%m/%d/%Y","%m/%d/%y","%Y/%m/%d"):
        try: return dt.datetime.strptime(x[:10],f).date().isoformat()
        except ValueError: pass
    return ""
def _leader(c,tb,name,pos):
    name=" ".join(name.split())[:80]
    if not name: return None
    r=c.execute(f"SELECT id FROM {tb} WHERE name=?",(name,)).fetchone()
    if r:
        if pos: c.execute(f"UPDATE {tb} SET position=? WHERE id=?",(pos[:60],r[0]))
        return r[0]
    return c.execute(f"INSERT INTO {tb}(name,position) VALUES(?,?)",(name,pos[:60])).lastrowid
def timport(c,text):
    """Accepts (a) the tracker grid: name,position,<code>... with dates/done/missing, or (b) a my.scouting Training Manager export: one row per course with name, course and expiration/completion date columns."""
    rd=csv.DictReader(io.StringIO(text)); hd=[h.strip() for h in (rd.fieldnames or [])]; low={h.lower():h for h in hd}; n=0
    if any(h in TC for h in hd):
        for r in rd:
            lid=_leader(c,"tleaders",r.get(low.get("name","name"),"") ,r.get(low.get("position","position"),"") or "")
            if not lid: continue
            for k in TC:
                if k in r and (r[k] or "").strip(): c.execute("INSERT INTO trecs VALUES(?,?,?) ON CONFLICT DO UPDATE SET val=excluded.val",(lid,k,r[k].strip()[:20])); n+=1
        return n
    g=lambda r,*ks: next(((r.get(low[k]) or "").strip() for k in ks if k in low and (r.get(low[k]) or "").strip()),"")
    for r in rd:
        nm=g(r,"name","full name","member name") or (g(r,"first name","firstname")+" "+g(r,"last name","lastname")).strip()
        crs=g(r,"course name","training","course","training name","course title").lower()
        code=next((k for k,ws in KEYW if any(w in crs for w in ws)),None)
        lid=_leader(c,"tleaders",nm,g(r,"position","position name"))
        if not lid or not code: continue
        val=_date(g(r,"expiration date","expiry date","expires","expire date")) or ("done" if g(r,"completion date","completed","date completed","completed date") else "")
        if val: c.execute("INSERT INTO trecs VALUES(?,?,?) ON CONFLICT DO UPDATE SET val=excluded.val",(lid,code,val)); n+=1
    return n
def mimport(c,text):
    rd=csv.DictReader(io.StringIO(text)); hd=[h.strip() for h in (rd.fieldnames or [])]; low={h.lower():h for h in hd}; n=0
    nk=low.get("leader") or low.get("name") or low.get("counselor") or low.get("counselor name"); pk=low.get("position")
    bk=low.get("badge") or low.get("merit badge")
    for r in rd:
        nm=(r.get(nk) or "") if nk else (r.get(low.get("first name",""),"")+" "+r.get(low.get("last name",""),"")).strip()
        lid=_leader(c,"mleaders",nm,(r.get(pk) or "") if pk else "")
        if not lid: continue
        if bk:
            for b in re.split(r"[;|]",r.get(bk) or ""):
                if b.strip(): c.execute("INSERT OR IGNORE INTO mbc VALUES(?,?)",(lid,b.strip()[:60])); n+=1
        else:
            for h in hd:
                if h in (nk,pk): continue
                if (r.get(h) or "").strip().lower() in ("yes","y","x","true","1","counselor","registered"): c.execute("INSERT OR IGNORE INTO mbc VALUES(?,?)",(lid,h[:60])); n+=1
    return n
def _ref(name):
    try: return list(csv.DictReader(open(os.path.join(A.G["D"],"seedref",name),encoding="utf-8")))
    except OSError: return []
TCSS=""".tt td,.tt th{text-align:center;white-space:nowrap}.tt td:first-child,.tt th:first-child{text-align:left;position:sticky;left:0;background:#fff}.st{display:inline-block;min-width:62px;border-radius:5px;padding:2px 4px;font-size:.78em;font-weight:bold}
.s-current{background:#d6f5d6;color:#145214}.s-expiring{background:#fff1b3;color:#7a5a00}.s-expired{background:#ffd0d0;color:#8a0010}.s-missing{background:#e6e6e6;color:#555}.legend .st{margin-right:6px}
.s-na{background:rgba(148,163,184,.12)!important;color:#8b98a8!important;border:1px solid rgba(148,163,184,.25)!important;font-weight:normal}.fchips{display:flex!important;flex-direction:row!important;flex-wrap:nowrap!important;gap:0;margin:10px 0;border:1px solid rgba(56,214,255,.45);border-radius:12px;overflow:hidden;width:100%;max-width:460px}.fchips a.fchip{flex:1 1 0!important;display:block!important;max-width:none!important;width:auto!important;margin:0!important;padding:10px 6px!important;border-radius:0!important;border:0!important;border-right:1px solid rgba(56,214,255,.3)!important;background:rgba(7,20,34,.55)!important;color:#cfe3f5!important;text-align:center;text-decoration:none;font-size:.9em;box-shadow:none!important;min-height:0!important}.fchips a.fchip:last-child{border-right:0!important}.fchips a.fchip.on{background:#1e6fd9!important;color:#fff!important;font-weight:bold}.fchips small{opacity:.8}
.rd{display:inline-block;border-radius:10px;padding:1px 7px;font-size:.75em;margin:1px}.rd.ok{background:#1f7a1f;color:#fff}.rd.no{background:#ddd;color:#666}"""
def imp_form(s,action,help_):
    B=A.G["BASE"]
    return f'<details class=box><summary><b>Import CSV</b></summary><form class=f method=post action="{B}{action}" enctype="multipart/form-data">{A.hidden_csrf(s)}<p style="font-size:.88em">{help_}</p><label>CSV file <input type=file name=file accept=".csv,text/csv" required></label><button>Import (merges, never deletes)</button></form></details>'
def pg_training(s,u,q,msg=""):
    B=A.G["BASE"]; ed=q.get("edit",[""])[0]
    with A.db() as c:
        ls=c.execute("SELECT * FROM tleaders ORDER BY name").fetchall()
        rec={}
        for r in c.execute("SELECT * FROM trecs"): rec.setdefault(r["leader_id"],{})[r["code"]]=r["val"]
    import phase2 as P2; _po=P2.parent_only(); _rn=P2.registered_names(); pol=[x for x in ls if x["name"] in _po]; unm=[x for x in ls if _rn and x["name"] not in _rn and x["name"] not in _po]; ls=[x for x in ls if not _rn or x["name"] in _rn]
    who=q.get("who",["leaders"])[0]; who=who if who in ("leaders","parents","all") else "leaders"
    cnt,per,lr=P2.req_counts(ls,rec)
    def cell(v,req=None):
        if req:
            st,d=req; lab={"current":"Current","expiring":"Expiring","expired":"Expired","missing":"Missing"}[st]
            return f'<span class="st s-{st}" title="Required{": "+esc(d) if d else ""}">{lab}{"<br>"+esc(d) if d else ""}</span>'
        st,d=tstatus(v)
        if st=="missing": return '<span class="st s-na" title="Not required">&ndash;</span>'
        return f'<span class="st s-na" title="Optional / not required for this position">{"Done" if not d else "Exp "+esc(d)}</span>'
    shown=(ls if who in ("leaders","all") else [])+(pol if who in ("parents","all") else [])
    rows=""
    for l in shown:
        r=rec.get(l["id"],{}); rq=per.get(l["id"],{}); isp=l["name"] in _po; e=lr.get(l["name"])
        rdy="".join(f'<span class="rd {"ok" if all(tstatus(r.get(k))[0] in ("current","expiring") for k in ks) else "no"}">{a}</span>' for a,ks in READY)
        pinfo=("<br><span class=meta>Parent (no registered position): no required training</span>" if isp else ("<br><span class=meta>Requires: SYT, Hazardous Weather"+(", "+esc(e["ps"][0][1] if len(e["ps"])==1 else "position-specific ("+"; ".join(x[1] for x in e["ps"])+")") if e and e["ps"] else "; no position-specific course for this position")+"</span>"))
        with A.db() as _c: _ov=[o for o in _c.execute("SELECT * FROM ps_override") if mbc_norm(o["name"])==mbc_norm(l["name"])]
        if _ov: pinfo+="".join(f'<br><span class=meta>&#10003; {esc(o["position"])} position training complete {esc(o["done"])} ({esc(o["course"])}); source: {esc(o["source"])}</span>' for o in _ov)
        rows+=f'<tr><td><b>{esc(l["name"])}</b><br><small>{esc(", ".join(e["positions"]) if e and e["positions"] else l["position"])}</small>{pinfo}<br><a href="{B}/leaders/training?edit={l["id"]}#edit">Edit</a></td><td style="white-space:normal;min-width:120px">{rdy}</td>'+"".join(f"<td>{cell(r.get(k),rq.get(k))}</td>" for k in TC)+"</tr>"
    flt="".join(f'<a class="fchip{" on" if who==k else ""}" href="{B}/leaders/training?who={k}">{t} <small>({n})</small></a>' for k,t,n in (("leaders","Leaders only",len(ls)),("parents","Parents",len(pol)),("all","All",len(ls)+len(pol))))
    flt=f'<div class=fchips role=group aria-label="Show">{flt}</div>'
    def csv_btn2(k,lab): return f'<a class=csvb href="{B}/leaders/export/{k}.csv?who={who}" download>&#11015; {lab}</a>'

    head="<tr><th>Leader</th><th>Ready for</th>"+"".join(f'<th title="{esc(n)}">{esc(k)}</th>' for k,n,_ in TCODES)+"</tr>"
    ef=""
    if ed.isdigit():
        l=next((x for x in ls if x["id"]==int(ed)),None)
        if l:
            r=rec.get(l["id"],{})
            flds="".join(f'<label>{esc(n)} <small>({"expiration date" if exp else "date or done"})</small> <input name="c_{k}" value="{esc(r.get(k,""))}" placeholder="{"YYYY-MM-DD" if exp else "done or YYYY-MM-DD"}" maxlength=20></label>' for k,n,exp in TCODES)
            ef=f'<div class=box id=edit><h3>Edit: {esc(l["name"])}</h3><form class=f method=post action="{B}/leaders/training/{l["id"]}">{A.hidden_csrf(s)}<label>Position <input name=position value="{esc(l["position"])}" maxlength=60></label>{flds}<p style="font-size:.85em">Leave blank for missing. Use the expiration date for expiring trainings, and "done" for one-time courses.</p><button>Save</button></form><form class=inl method=post action="{B}/leaders/training/{l["id"]}/delete" onsubmit="return confirm(\'Remove this leader from the tracker?\')">{A.hidden_csrf(s)}<button>Remove leader</button></form></div>'
    add=f'<details class=box><summary><b>+ Add leader</b></summary><form class=f method=post action="{B}/leaders/training/new">{A.hidden_csrf(s)}<label>Name <input name=name required maxlength=80></label><label>Position <input name=position maxlength=60></label><button>Add</button></form></details>'
    ref="".join(f'<tr><td>{esc(r["training"])}</td><td>{esc(r["status_type"])}</td><td>{esc(r["renewal"])}</td><td class=hm>{esc(r["unlocks_activity"])}</td><td><a href="{esc(r["source_url"])}" target=_blank rel=noopener>source &#8599;</a></td></tr>' for r in _ref("training_matrix.csv"))
    rdl="".join(f"<li><b>{a}</b>: {', '.join(dict((k,n) for k,n,_ in TCODES)[x] for x in ks)}</li>" for a,ks in READY)
    s._mtitle="Training"
    body=f'''<style>{CSS}{TCSS}</style><h2 class=mdesk>Training Tracker</h2><p>Leader-only. Summary cards count <b>registered leaders only</b> and <b>required training only</b>: Safeguarding Youth (SYT), Hazardous Weather, and position-specific training where the leader's position requires it. Other courses appear in grey as information and are never counted as missing. my.scouting.org remains the official record.</p>{msg}
<div class="kpis legend"><div class=kpi data-k=info><b>{len(P2.position_trained()[0])}/{len(P2.position_trained()[0]|P2.position_trained()[1])}</b><span>Position-trained</span></div><div class=kpi data-k=info><b>{len(ls)}</b><span>Registered leaders</span></div><div class=kpi data-k=ok><b>{cnt["current"]}</b><span class="st s-current">Current</span></div><div class=kpi data-k=warn><b>{cnt["expiring"]}</b><span class="st s-expiring">Expiring ≤90d</span></div><div class=kpi data-k=bad><b>{cnt["expired"]}</b><span class="st s-expired">Expired</span></div><div class=kpi data-k=mute><b>{cnt["missing"]}</b><span class="st s-missing">Missing</span></div></div>
{flt}
{imp_form(s,"/leaders/training/import","Accepts a my.scouting Training Manager export (one row per course, with name, course and expiration or completion date columns), or this tracker's grid format (name, position, then one column per code: "+", ".join(TC)+") with dates, done, or blank.")}{add}{ef}
<p>{csv_btn2("training","Export grid CSV")} {csv_btn2("trained","Trained Leader CSV")} <a class=csvb href="{B}/leaders/reports/training">Activity Certifications</a></p><div class=box style="overflow-x:auto"><table class="lt tt">{head}{rows or "<tr><td colspan=17 class=empty>No leaders yet. Import a CSV or add a leader.</td></tr>"}</table></div>
<p class=meta>Parent-only adults ({len(pol)}) have no required training and are never included in the summary cards or compliance reports. Use the <b>Parents</b> or <b>All</b> filter to see their rows.</p>
<details class=box><summary><b>Not matched to Scoutbook ({len(unm)})</b> <span class=meta>hand-entered or earlier draft names; excluded from counts until they match a registered adult</span></summary><ul class=dl>{"".join(f'<li>{esc(x["name"])} <a href="{B}/leaders/training?edit={x["id"]}#edit">Edit / remove</a></li>' for x in unm) or "<li>None</li>"}</ul></details>
<details class=box><summary><b>Readiness rules</b></summary><ul>{rdl}</ul><p style="font-size:.85em">Readiness counts current or expiring trainings. Activity-specific qualified instructors (climbing, shooting) are also required per the Guide to Safe Scouting.</p></details>
<h3>Training reference</h3><div class=box style="overflow-x:auto"><table class=lt><tr><th>Training</th><th>Status</th><th>Renewal</th><th class=hm>Unlocks</th><th>Source</th></tr>{ref}</table></div>'''
    body=body.replace("<h2 class=mdesk>Training Tracker</h2>","<h2 class=mdesk>Training Tracker</h2>"+P2.sources_html("training"),1)
    return A.shell(s,u,"training",body)
def eagle(): return [(r["badge"],r["eagle_group"]) for r in _ref("eagle_mbc_coverage.csv")]
NONE_T='<span class=meta>none in troop</span>'
def pg_mbc(s,u,q,msg=""):
    B=A.G["BASE"]; ed=q.get("edit",[""])[0]
    with A.db() as c:
        ls=c.execute("SELECT * FROM mleaders ORDER BY name").fetchall(); bs={}
        for r in c.execute("SELECT * FROM mbc"): bs.setdefault(r["leader_id"],[]).append(r["badge"])
    nm={l["id"]:l["name"] for l in ls}; cov={}
    for lid,b in bs.items():
        for x in b: cov.setdefault(x.lower(),[]).append(nm.get(lid,"?"))
    def stt(n): return ("OK","current") if n>=2 else (("Thin","expiring") if n==1 else ("Gap","expired"))
    er=""; area,ar=area_mbc(); badge=q.get("badge",[""])[0]
    for b,g in eagle():
        who=cov.get(b.lower(),[]); t,cl=stt(len(who))
        er+=f'<tr><td>{esc(b)}</td><td class=hm>{esc("Required" if g=="required" else "Option, group "+g.split()[0])}</td><td>{len(who)}</td><td><span class="st s-{cl}">{t}</span></td><td style="white-space:normal">{esc(", ".join(sorted(who))) or NONE_T}</td><td><a class=ac href="{B}/leaders/mbc?badge={urllib.parse.quote(b)}#area">{len(area.get(b,[]))}</a></td></tr>'
    rows="".join(f'<tr><td><b>{esc(l["name"])}</b><br><small>{esc(l["position"])}</small></td><td style="white-space:normal;text-align:left">{esc(", ".join(sorted(bs.get(l["id"],[])))) or "<i>none recorded</i>"}</td><td><a href="{B}/leaders/mbc?edit={l["id"]}#edit">Edit</a></td></tr>' for l in ls)
    ef=""
    if ed.isdigit():
        l=next((x for x in ls if x["id"]==int(ed)),None)
        if l:
            mine=set(bs.get(l["id"],[])); el={b for b,_ in eagle()}
            cb="".join(f'<label style="display:inline-block;width:auto;margin-right:10px;font-weight:normal"><input type=checkbox name=b value="{esc(b)}" style="width:auto"{" checked" if b in mine else ""}> {esc(b)}</label>' for b,_ in eagle())
            ef=f'<div class=box id=edit><h3>Edit: {esc(l["name"])}</h3><form class=f method=post action="{B}/leaders/mbc/{l["id"]}">{A.hidden_csrf(s)}<label>Position <input name=position value="{esc(l["position"])}" maxlength=60></label><p><b>Eagle-required badges</b><br>{cb}</p><label>Other badges (separate with ;) <input name=other value="{esc("; ".join(sorted(mine-el)))}" maxlength=600></label><button>Save</button></form><form class=inl method=post action="{B}/leaders/mbc/{l["id"]}/delete" onsubmit="return confirm(\'Remove this counselor?\')">{A.hidden_csrf(s)}<button>Remove</button></form></div>'
    add=f'<details class=box><summary><b>+ Add counselor</b></summary><form class=f method=post action="{B}/leaders/mbc/new">{A.hidden_csrf(s)}<label>Name <input name=name required maxlength=80></label><label>Position <input name=position maxlength=60></label><button>Add</button></form></details>'
    gaps=sum(1 for b,_ in eagle() if len(cov.get(b.lower(),[]))==0)
    ac=[len(area.get(b,[])) for b,_ in eagle()]
    dd=""
    if badge in area:
        li="".join(f'<tr><td>{esc(x.get("Counselor",""))}{mbc_flag_html(x.get("Flag",""))}</td><td>{esc(x.get("District",""))}</td></tr>' for x in sorted(area[badge],key=lambda x:x.get("Counselor","")))
        dd=f'<div class=box id=area><h3>Area counselors: {esc(badge)} ({len(area[badge])})</h3><p class=meta>Names and district only. Get contact details from the council MBC list or the Scoutbook counselor search.</p><div class=tw style="max-height:420px"><table class=lt><thead><tr><th>Counselor</th><th>District</th></tr></thead>{li}</table></div></div>'
    arf=esc(ar["fname"]) if ar else "not loaded"
    akpi=f'<div class=kpi data-k=info><b>{min(ac) if ac else 0}–{max(ac) if ac else 0}</b><span>Area counselors per Eagle badge</span></div>' if area else ""
    retained_flags={mbc_norm(n):f for n,(f,_) in mbc_retained()}
    if retained_flags:
        rows="".join(f'<tr><td><b>{esc(l["name"])}</b>{mbc_flag_html(retained_flags.get(mbc_norm(l["name"]),""))}<br><small>{esc(l["position"])}</small></td><td style="white-space:normal;text-align:left">{esc(", ".join(sorted(bs.get(l["id"],[])))) or "<i>none recorded</i>"}</td><td><a href="{B}/leaders/mbc?edit={l["id"]}#edit">Edit</a></td></tr>' for l in ls)
    canon={}; 
    for _lid,_bgs in bs.items():
        for _x in _bgs: canon.setdefault(_x.lower(),_x)
    def _lname(n): return (n.split()[-1].lower(), n.lower())
    allb="".join(f'<tr><td>{esc(canon[k])}</td><td>{len(cov.get(k,[]))}</td><td style="white-space:normal">{esc(", ".join(sorted(cov.get(k,[]), key=_lname)))}</td></tr>' for k in sorted(canon, key=lambda x: canon[x].lower()))
    s._mtitle="MB Counselors"
    body=f'''<style>{CSS}{TCSS}</style><h2 class=mdesk>Merit Badge Counselors</h2><p>{__import__("phase2").csv_btn(A.G["BASE"],"mbc")} <a class=csvb href="{A.G["BASE"]}/leaders/reports/mbc">Coverage report</a></p><p>Leader-only. Which registered counselors cover which badges, and Eagle-required coverage: <span class="st s-current">OK</span> 2 or more counselors, <span class="st s-expiring">Thin</span> 1, <span class="st s-expired">Gap</span> 0. Confirm registrations against the council MBC list.</p>{msg}
<div class=kpis><div class=kpi><b>{len(ls)}</b><span>Counselors listed</span></div><div class=kpi><b style="color:#a0001c">{gaps}</b><span>Eagle badges with no troop counselor</span></div>{akpi}</div>{dd}
{imp_form(s,"/leaders/mbc/import","Accepts a grid (leader, position, then one column per badge marked yes / x), or a list (leader or counselor name, badge; several badges can be separated with ;).")}{add}{ef}
<h3>Eagle-required coverage</h3><div class=box style="overflow-x:auto"><table class=lt><tr><th>Badge</th><th class=hm>Eagle</th><th>#</th><th>Troop</th><th>Troop counselors</th><th>Area</th></tr>{er}</table><p style="font-size:.85em">Area = registered counselors nearby ({arf}); click a number to list them.{esc(mbc_scope_suffix())} Eagle-required list: <a href="https://www.scouting.org/skills/merit-badges/eagle-required/" target=_blank rel=noopener>scouting.org &#8599;</a></p></div>{mbc_retained_html()}
<h3>Troop counselors by badge</h3><div class=box style="overflow-x:auto"><table class=lt><tr><th>Badge</th><th>#</th><th>Troop counselors</th></tr>{allb or "<tr><td colspan=3 class=empty>No counselors yet.</td></tr>"}</table></div>
<h3>Counselors</h3><div class=box style="overflow-x:auto"><table class=lt><tr><th>Leader</th><th>Badges</th><th></th></tr>{rows or "<tr><td colspan=3 class=empty>No counselors yet.</td></tr>"}</table></div>'''
    body=body.replace("<h2 class=mdesk>Merit Badge Counselors</h2>","<h2 class=mdesk>Merit Badge Counselors</h2>"+__import__("phase2").sources_html("mbc"),1)
    return A.shell(s,u,"mbc",body)
def route_pre2(s,u,path,method):
    if method=="POST" and path in ("/leaders/training/import","/leaders/mbc/import"):
        fl,fi,e=read_multipart(s); t=path.split("/")[2]; n=0
        if not e:
            fn,data=fi.get("file",("",b""))
            if not data: e="Choose a CSV file."
            else:
                try:
                    with A.db() as c: n=(timport if t=="training" else mimport)(c,data.decode("utf-8-sig","replace")); A.audit(c,u["id"],t+"_import",f"{n} entries")
                except Exception as ex: e=f"Couldn't read that CSV ({type(ex).__name__})."
        m=f'<p class=err>{esc(e)}</p>' if e else f'<p class=okmsg style="background:#d6f5d6;padding:6px 10px;border-radius:6px">Imported {n} entries.</p>'
        return (pg_training if t=="training" else pg_mbc)(s,u,{},m) or True
    return route_pre(s,u,path,method)
def route2(s,u,path,method,q,f):
    if path=="/leaders/training" and method=="GET": return pg_training(s,u,q) or True
    if path=="/leaders/mbc" and method=="GET": return pg_mbc(s,u,q) or True
    m=re.fullmatch(r"/leaders/(training|mbc)/(new|\d+)(/delete)?",path)
    if m and method=="POST":
        t,i,d=m.groups(); tb="tleaders" if t=="training" else "mleaders"
        with A.db() as c:
            if i=="new": lid=_leader(c,tb,str(f.get("name","")),str(f.get("position","")).strip()); A.audit(c,u["id"],t+"_leader_added","")
            elif d: c.execute(f"DELETE FROM {tb} WHERE id=?",(int(i),)); A.audit(c,u["id"],t+"_leader_removed",i); lid=None
            else:
                lid=int(i); c.execute(f"UPDATE {tb} SET position=? WHERE id=?",(str(f.get("position","")).strip()[:60],lid))
                if t=="training":
                    for k in TC:
                        v=str(f.get("c_"+k,"")).strip()[:20]
                        if v: c.execute("INSERT INTO trecs VALUES(?,?,?) ON CONFLICT DO UPDATE SET val=excluded.val",(lid,k,_date(v) or v))
                        else: c.execute("DELETE FROM trecs WHERE leader_id=? AND code=?",(lid,k))
                else:
                    b=f.get("b",[]); b=[b] if isinstance(b,str) else b
                    b+= [x.strip() for x in str(f.get("other","")).split(";") if x.strip()]
                    c.execute("DELETE FROM mbc WHERE leader_id=?",(lid,))
                    for x in b: c.execute("INSERT OR IGNORE INTO mbc VALUES(?,?)",(lid,x[:60]))
                A.audit(c,u["id"],t+"_edited",str(lid))
        return A.redirect(s,f"/leaders/{t}"+(f"?edit={lid}#edit" if lid and i=="new" else "")) or True
    return route(s,u,path,method,q,f)
# ================= Scoutbook data (leader-only): re-uploadable CSV datasets =================
import hashlib
SBK={"leaders":("Who's Who (positions)",["Role Group","Position","Name"]),"roster":("Roster positions",["Type","Patrol","Position"]),"training":("Trained Leader report",["Direct_Contact_Leader","Trained"]),
 "ypt":("YPT status",["YPT Current","YPT Expiration"]),"matrix":("Course matrix",["MemberID","Hazardous Weather"]),"swim":("Swim classification",["Swim Classification","Swim Test Expires"]),
 "health":("Health forms",["Health A/B Date","Health C Date"]),"missing":("Missing-data follow-up",["Category","Detail","Role/Position"]),"mbcarea":("Area merit badge counselors",["Counselor","Badge"]),
 "scouts":("Scout roster (Scoutbook)",["Date Joined","Patrol Name","School Grade"]),"advancement":("Advancement history",["Advancement Type","Advancement","Date Completed"]),"activity":("Activity log (camping / hiking / service)",["Log Type","Nights","Miles"]),
 "youthreg":("Youth registration roster",["First Name","Last Name","Patrol","Registration Expiration Date","Renewal Status"])}
def sbinit(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS sbdata(kind TEXT PRIMARY KEY, csv TEXT, fname TEXT, uploaded INTEGER, by_user INTEGER);
CREATE TABLE IF NOT EXISTS followup(k TEXT PRIMARY KEY, done_by INTEGER, ts INTEGER);""")
    sd=os.path.join(A.G["D"],"data","seed","scoutbook")
    if os.path.isdir(sd) and not c.execute("SELECT 1 FROM sbdata").fetchone():
        for fn in sorted(os.listdir(sd)):
            if fn.endswith(".csv"): sbstore(c,None,fn,open(os.path.join(sd,fn),encoding="utf-8-sig").read())
_init1=init_tables
def init_tables(c): _init1(c); sbinit(c)
def _hdr_kind(line):
    hd=[h.strip() for h in next(csv.reader(io.StringIO(line)),[])]
    for k,(_,need) in SBK.items():
        if all(n in hd for n in need): return k
def strip_preamble(text):
    """Scoutbook report exports start with title lines; drop everything above the first recognized header row."""
    ls=text.splitlines(True)
    for i,l in enumerate(ls[:15]):
        if _hdr_kind(l): return "".join(ls[i:])
    return text
def sbkind(text): return _hdr_kind(strip_preamble(text).split("\n",1)[0])
def _ex(v):
    v=(v or "").strip()
    if not v: return ""
    if "never" in v.lower(): return "done"
    m=re.search(r"exp\s+(\d{1,2}/\d{1,2}/\d{4})",v) or re.search(r"(\d{4}-\d{2}-\d{2})",v) or re.search(r"(\d{1,2}/\d{1,2}/\d{4})",v)
    return _date(m.group(1)) if m else ""
MATRIX={"YPT":"SYT","Hazardous Weather":"HazWx","Safe Swim Defense":"SSD","Safety Afloat":"SafetyAfloat","Climb On Safely":"ClimbOn","IOLS":"IOLS","Wood Badge":"WoodBadge","CPR/AED":"CPR","WFA":"WFA"}
REG_EXP_COLS=("Registration_Expiration_Date","Registration_Expiration","Registration Expiration Date","Registration Expiration","Reg Expiration","Expiration Date")
def reg_exp(r):
    """Registration expiry from any known header (raw my.Scouting export: Registration_Expiration_Date; portal seed: Registration_Expiration)."""
    for k in REG_EXP_COLS:
        v=(r.get(k) or "").strip()
        if v: return v
    return ""
def norm_sbrow(kind,r):
    """Raw my.Scouting Trained Leaders export has First_Name/Middle_Name/Last_Name and Registration_Expiration_Date
    (no Name / Registration_Expiration). Add the canonical keys every report reads; never overwrite existing ones."""
    if kind=="training":
        if not (r.get("Name") or "").strip() and ((r.get("First_Name") or "").strip() or (r.get("Last_Name") or "").strip()):
            r["Name"]=" ".join(((r.get("First_Name") or "").strip()+" "+(r.get("Last_Name") or "").strip()).split())
        if not (r.get("Registration_Expiration") or "").strip():
            v=reg_exp(r)
            if v: r["Registration_Expiration"]=v
    return r
def sbstore(c,uid,fname,text):
    text=strip_preamble(text); k=sbkind(text)
    if not k: return None,0
    c.execute("INSERT INTO sbdata VALUES(?,?,?,?,?) ON CONFLICT(kind) DO UPDATE SET csv=excluded.csv,fname=excluded.fname,uploaded=excluded.uploaded,by_user=excluded.by_user",(k,text,fname[:120],int(time.time()),uid))
    n=0; rows=[norm_sbrow(k,r) for r in csv.DictReader(io.StringIO(text))]
    def put(lid,code,val):
        nonlocal n
        if lid and val: c.execute("INSERT INTO trecs VALUES(?,?,?) ON CONFLICT DO UPDATE SET val=excluded.val",(lid,code,val)); n+=1
    if k=="matrix":
        for r in rows:
            lid=_leader(c,"tleaders",r.get("Name",""),(r.get("Position(s)") or "").split(";")[0].strip())
            for col,code in MATRIX.items(): put(lid,code,_ex(r.get(col)))
    elif k=="ypt":
        for r in rows:
            lid=_leader(c,"tleaders",r.get("Name",""),(r.get("Position") or "").split(";")[0].strip()); put(lid,"SYT",_date(r.get("YPT Expiration","")))
    elif k=="training":
        for r in rows:
            lid=_leader(c,"tleaders",r.get("Name",""),r.get("Position",""))
            if (r.get("Trained") or "").upper()=="YES": put(lid,"PositionSpecific","done")
    elif k=="swim":
        for r in rows:
            if (r.get("Youth/Adult") or "")=="Adult":
                lid=c.execute("SELECT id FROM tleaders WHERE name=?",(" ".join(r.get("Name","").split()),)).fetchone()
                if lid: put(lid[0],"SwimClass",_date(r.get("Swim Test Expires","")))
    return k,max(n,len(rows))
def sbrows(kind):
    with A.db() as c: r=c.execute("SELECT * FROM sbdata WHERE kind=?",(kind,)).fetchone()
    return ([norm_sbrow(kind,x) for x in csv.DictReader(io.StringIO(r["csv"]))] if r else []), r
def adult_ids():
    ids=set(); names=set()
    for r in sbrows("leaders")[0]:
        if r.get("Role Group")=="Adult": ids.add(r.get("BSA Member ID","")); names.add(r.get("Name",""))
    for r in sbrows("swim")[0]:
        if r.get("Youth/Adult")=="Adult": ids.add(r.get("BSA ID","")); names.add(r.get("Name",""))
    for k in ("ypt","matrix","training"):
        for r in sbrows(k)[0]: ids.add(r.get("MemberID","")); names.add(r.get("Name",""))
    ids.discard(""); return ids,names
def yname(n):
    p=(n or "").split()
    return (p[0]+" "+p[-1][0]+".") if len(p)>1 else (n or "")
def nm(name,bid,adults):
    ids,names=adults
    return name if (bid and bid in ids) or (not bid and name in names) else yname(name)
def pill(st,label=None): return f'<span class="st s-{st}">{esc(label or st.title())}</span>'
def _et(ts):
    """Upload time in the troop's zone (the container clock is UTC)."""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.fromtimestamp(ts, ZoneInfo("America/New_York"))
    except Exception: return dt.datetime.fromtimestamp(ts)
def asof(r): return f'<p class=asof>Source: {esc(r["fname"])} · uploaded {_et(r["uploaded"]).strftime("%b %d, %Y %I:%M %p")} ET</p>' if r else '<p class=empty>No data uploaded yet. Upload the CSV on the Scoutbook data page.</p>'
def pg_data(s,u,msg=""):
    B=A.G["BASE"]
    with A.db() as c: have={r["kind"]:r for r in c.execute("SELECT kind,fname,uploaded FROM sbdata")}
    rows="".join(f'<tr><td>{esc(t)}</td><td class=hm><code>{esc(", ".join(n))}</code></td><td>{esc(have[k]["fname"]) if k in have else pill("missing","Not loaded")}</td><td>{dt.datetime.fromtimestamp(have[k]["uploaded"]).strftime("%m/%d/%Y") if k in have else ""}</td></tr>' for k,(t,n) in SBK.items())
    s._mtitle="Scoutbook data"
    return A.shell(s,u,"data",f'''<h2>Scoutbook data</h2><p>Upload fresh Scoutbook / my.scouting CSV exports here. Each file is recognized by its column headers and replaces the previous version of that dataset. The youth registration roster is the merged Scoutbook export with expiration dates and renewal status (First Name, Last Name, Patrol, Registration Expiration Date, Renewal Status). Course matrix, YPT, Trained Leader and adult swim data also update the Training Tracker. You can select several files at once.</p>{msg}
<div class=box><form class=f method=post action="{B}/leaders/data" enctype="multipart/form-data">{A.hidden_csrf(s)}<label>CSV files <input type=file name=file accept=".csv" multiple required></label><button>Upload &amp; import</button></form></div>
<div class=box style="overflow-x:auto"><table class=lt><thead><tr><th>Dataset</th><th class=hm>Recognized by columns</th><th>Current file</th><th>Uploaded</th></tr></thead>{rows}</table></div>''')
def data_post(s,u):
    try: ln=int(s.headers.get("Content-Length",0))
    except ValueError: ln=0
    if ln<=0 or ln>MAX: s.close_connection=True; return pg_data(s,u,'<p class=err>Upload too large.</p>')
    body=s.rfile.read(ln)
    from email.parser import BytesParser; from email.policy import HTTP
    msg=BytesParser(policy=HTTP).parsebytes(b"Content-Type: "+s.headers.get("Content-Type","").encode()+b"\r\nMIME-Version: 1.0\r\n\r\n"+body)
    fields={}; files=[]
    for part in (msg.iter_parts() if msg.is_multipart() else []):
        name=part.get_param("name",header="content-disposition"); fn=part.get_filename(); data=part.get_payload(decode=True) or b""
        if fn is not None:
            if data: files.append((fn,data))
        elif name: fields[name]=data.decode("utf-8","replace")
    if not A.ok_csrf(s,fields): return pg_data(s,u,'<p class=err>Form expired. Please reload.</p>')
    out=[]
    with A.db() as c:
        for fn,data in files:
            k,n=sbstore(c,u["id"],A.G["safe_name"](fn),data.decode("utf-8-sig","replace"))
            out.append(f'<li>{esc(fn)}: '+(f'imported as <b>{esc(SBK[k][0])}</b> ({n} rows)' if k else '<span style="color:#ff8a8a">not recognized (check the headers)</span>')+'</li>')
            A.audit(c,u["id"],"scoutbook_import",f"{fn} -> {k}")
    return pg_data(s,u,f'<div class=box><ul>{"".join(out)}</ul></div>')
def pg_whoswho(s,u):
    rs,r=sbrows("leaders"); ad=[x for x in rs if x.get("Role Group")=="Adult"]; yo=[x for x in rs if x.get("Role Group")=="Youth"]
    yn=lambda v: pill("current","Yes") if v=="YES" else (pill("expired","No") if v=="NO" else pill("missing","n/a"))
    def trained_cell(x):
        v,ovr=trained_flag(x.get("Name",""), x.get("Position",""), x.get("Trained",""))
        if v=="YES":
            return pill("current","Yes")+(('<br><span class=meta title="'+esc((ovr[0]["source"] if ovr else ""))+'">override, pending Scoutbook sync</span>') if ovr else "")
        return yn(v)
    at="".join(f'<tr><td>{esc(x["Position"])}</td><td>{esc(x["Name"])}</td><td>{trained_cell(x)}</td><td>{yn(x.get("Direct Contact",""))}</td></tr>' for x in ad)
    yt="".join(f'<tr><td>{esc(x["Position"])}</td><td>{esc(yname(x["Name"]))}</td></tr>' for x in yo)
    nospl=not any(x["Position"].strip().lower()=="senior patrol leader" for x in yo)
    note='<div class=warn>&#9888; <b>No Senior Patrol Leader is listed in Scoutbook.</b> Record the SPL elected by the troop in Scoutbook.</div>' if rs and nospl else ""
    s._mtitle="Who's Who"
    return A.shell(s,u,"whoswho",f'<h2>Who\'s Who</h2><p>Adult and youth positions from Scoutbook. Youth are shown as first name and last initial, here too.</p>{asof(r)}<p>{__import__("phase2").csv_btn(A.G["BASE"],"whoswho")}</p>{note}<div class=lgrid><div class=lcardl><h3>Adult positions ({len(ad)})</h3><div class=tw><table class=lt><thead><tr><th>Position</th><th>Name</th><th>Trained</th><th>Direct contact</th></tr></thead>{at}</table></div></div><div class=lcardl><h3>Youth positions ({len(yo)})</h3><div class=tw><table class=lt><thead><tr><th>Position</th><th>Scout</th></tr></thead>{yt}</table></div></div></div>')
def swim_st(r):
    e=_date(r.get("Swim Test Expires",""))
    if not e: return "missing","No date"
    st,_=tstatus(e); return st,{"current":"Current","expiring":"Expiring","expired":"Expired"}[st]
def pg_swimhealth(s,u):
    adl=adult_ids(); sw,r1=sbrows("swim"); he,r2=sbrows("health")
    srow="".join(f'<tr><td>{esc(nm(x["Name"],x.get("BSA ID"),adl))}</td><td>{esc(x.get("Youth/Adult",""))}</td><td>{esc(x.get("Swim Classification") or "")}</td><td>{esc(x.get("Swim Date") or "")}</td><td>{esc(x.get("Swim Test Expires") or "")}</td><td>{pill(*swim_st(x))}</td></tr>' for x in sorted(sw,key=lambda x:(x.get("Youth/Adult",""),x["Name"].split()[-1] if x["Name"].split() else "")))
    sc={}
    for x in sw: k=swim_st(x)[0]; sc[k]=sc.get(k,0)+1
    def hs(v): v=(v or "").upper(); return pill({"CURRENT":"current","EXPIRING":"expiring","EXPIRED":"expired"}.get(v,"missing"),v.title() or "Missing")
    hrow="".join(f'<tr><td>{esc(nm(x["Name"],x.get("BSA ID"),adl))}</td><td>{esc(x.get("Health A/B Date") or "")}</td><td>{hs(x.get("A/B Status"))}</td><td>{esc(x.get("Health C Date") or "")}</td><td>{hs(x.get("C Status"))}</td></tr>' for x in he)
    hm=sum(1 for x in he if (x.get("Needs Update (missing or >12 months)") or "").upper()=="YES")
    s._mtitle="Swim & Health"
    return A.shell(s,u,"swimhealth",f'''<h2>Swim classification &amp; health forms</h2><p>{__import__("phase2").csv_btn(A.G["BASE"],"swimhealth")} <a class=csvb href="{A.G['BASE']}/leaders/reports/swimhealth">Report</a></p>
<div class=kpis><div class=kpi data-k=ok><b>{sc.get("current",0)}</b><span>Swim current</span></div><div class=kpi data-k=warn><b>{sc.get("expiring",0)}</b><span>Swim expiring</span></div><div class=kpi data-k=bad><b>{sc.get("expired",0)}</b><span>Swim expired</span></div><div class=kpi data-k=mute><b>{sc.get("missing",0)}</b><span>Swim no date</span></div><div class=kpi data-k=bad><b>{hm}</b><span>Health forms need update</span></div></div>
<h3>Health form dates (AHMR)</h3>{asof(r2)}<div class="box tw"><table class=lt><thead><tr><th>Name</th><th>Part A/B</th><th>A/B</th><th>Part C</th><th>C</th></tr></thead>{hrow}</table></div>
<h3>Swim classification</h3>{asof(r1)}<div class="box tw"><table class=lt><thead><tr><th>Name</th><th>Y/A</th><th>Class</th><th>Tested</th><th>Expires</th><th>Status</th></tr></thead>{srow}</table></div>''')
def fkey(x): return hashlib.sha1("|".join([x.get("Category",""),x.get("BSA ID",""),x.get("Detail","")]).encode()).hexdigest()[:16]
def pg_followup(s,u):
    B=A.G["BASE"]; adl=adult_ids(); rs,r=sbrows("missing")
    import phase2 as P2; _po=P2.parent_only(); ndrop=sum(1 for x in rs if x.get("Name") in _po); rs=[x for x in rs if x.get("Name") not in _po]
    with A.db() as c: done={x["k"]:x for x in c.execute("SELECT * FROM followup")}; un=users(c)
    cats={}
    for x in rs: cats.setdefault(x["Category"],[]).append(x)
    tot=len(rs); nd=sum(1 for x in rs if fkey(x) in done or followup_overridden(x)); out=""
    for cat,xs in sorted(cats.items(),key=lambda kv:-len(kv[1])):
        li=""
        for x in xs:
            k=fkey(x); d=done.get(k); ovr=followup_overridden(x); resolved=bool(d or ovr)
            dby=(" <span class=meta>(done by "+esc(un.get(d["done_by"],"?"))+")</span>") if d else (" <span class=meta>(complete by manual override, pending Scoutbook sync)</span>" if ovr else "")
            who=nm(x.get("Name",""),x.get("BSA ID"),adl) if x.get("Name") else ""
            li+=f'<li class="{"done" if resolved else ""}"><form class=inl method=post action="{B}/leaders/followup/{k}">{A.hidden_csrf(s)}<button class=chk title="Mark {"open" if resolved else "done"}">{"&#10003;" if resolved else ""}</button></form> <b>{esc(who)}</b> <span class=meta>{esc(x.get("Role/Position",""))}</span> {esc(x.get("Detail",""))[:220]}{dby}</li>'
        dn=sum(1 for x in xs if fkey(x) in done or followup_overridden(x))
        out+=f'<details class=box{" open" if len(xs)<=15 else ""}><summary><b>{esc(cat)}</b> <span class=meta>{dn}/{len(xs)} done</span></summary><ul class="dl fu">{li}</ul></details>'
    s._mtitle="Follow-up"
    return A.shell(s,u,"followup",f'<h2>Committee follow-up checklist</h2><p>Missing or expiring data from the Scoutbook exports. Check items off as they are resolved. A fresh upload keeps checkmarks for items that are still listed. Items for parent-only adults ({ndrop}) are left out because parents don\'t need YPT or position training.</p>{asof(r)}<p>{P2.csv_btn(B,"followup")} <a class=csvb href="{B}/leaders/reports/missing">Report</a></p><div class=kpis><div class=kpi data-k=bad><b>{tot-nd}</b><span>Open items</span></div><div class=kpi data-k=ok><b>{nd}</b><span>Done</span></div><div class=kpi data-k=mute><b>{len(cats)}</b><span>Categories</span></div></div>{out}')
import nick as NK
def mbc_norm(n):
    """'Last, First (Nick)' / 'First M. Last' -> 'first last' for matching."""
    n=re.sub(r"\(.*?\)","",n or "").strip()
    if "," in n: l,f=[x.strip() for x in n.split(",",1)]; n=f+" "+l
    p=[w for w in re.split(r"\s+",n.lower()) if w and not re.fullmatch(r"[a-z]\.?|jr\.?|sr\.?|ii|iii|iv",w)]
    return (NK.canon_first(p[0])+" "+p[-1]) if p else ""
def ps_override_rows():
    with A.db() as c: return [dict(r) for r in c.execute("SELECT * FROM ps_override")]
def override_covers(name, position=""):
    """ps_override rows that match this adult (and position, when given)."""
    nn=mbc_norm(name)
    hits=[o for o in ps_override_rows() if mbc_norm(o["name"])==nn]
    if not (position or "").strip(): return hits
    pl=position.strip().lower()
    return [o for o in hits if pl.startswith(o["position"].lower()) or o["position"].lower().startswith(pl)]
def trained_flag(name, position, raw):
    """Return (YES/NO/blank, override-rows-or-empty). Override wins for this position when Scoutbook still says NO."""
    v=(raw or "").strip().upper()
    if v=="YES": return "YES", []
    ovr=override_covers(name, position)
    if ovr: return "YES", ovr
    return v, []
def followup_overridden(r):
    cat=(r.get("Category") or "").lower()
    if "not trained" not in cat: return []
    return override_covers(r.get("Name",""), r.get("Role/Position",""))
def followup_resolved(r, done):
    return (fkey(r) in done) or bool(followup_overridden(r))
def mbc_keys(n):
    """All plausible 'first last' keys: first name, its nickname equivalents, and any (parenthetical) nickname."""
    nk=re.findall(r"\((.*?)\)",n or ""); base=mbc_norm(n)
    if not base: return set()
    last=base.split()[-1]; raw=re.sub(r"\(.*?\)","",n or "").strip()
    if "," in raw: raw=raw.split(",",1)[1]
    f=(raw.split() or [""])[0]
    ks={base}|{x+" "+last for w in [f]+nk for x in NK.first_keys(w) if x}
    return ks
def mbc_legacy(n):
    n=re.sub(r"\(.*?\)","",n or "").strip()
    if "," in n: l,f=[x.strip() for x in n.split(",",1)]; n=f+" "+l
    p=[w for w in re.split(r"\s+",n.lower()) if w and not re.fullmatch(r"[a-z]\.?|jr\.?|sr\.?|ii|iii|iv",w)]
    return (p[0]+" "+p[-1]) if p else ""
MB_ALIAS={"signs signals and codes":"Signs, Signals, and Codes","artificial intelligence (ai)":"Artificial Intelligence"}
def mb_badge(b):
    b=" ".join((b or "").split()); return MB_ALIAS.get(b.lower(),b)
AREA_FILES=("mbc_area_00000.csv","mbc_area_00000_extra.csv")
def area_extra():
    """Extra area counselor lists (e.g. Scoutbook MBC search near 00000) shipped in data/seed."""
    out=[]
    for fn in AREA_FILES:
        p=os.path.join(A.G["D"],"data","seed",fn)
        if os.path.isfile(p):
            for r in csv.DictReader(open(p,encoding="utf-8-sig")):
                r={(k or "").strip():(v or "").strip() for k,v in r.items()}; r["Badge"]=mb_badge(r.get("Badge")); r.setdefault("Location",r.get("City","")); r["_src"]=fn; out.append(r)
    return out
def _t456_adults(c):
    ns=set(r[0] for t in ("mleaders","tleaders") for r in c.execute(f"SELECT name FROM {t}"))
    youth=set(); rows={}
    for k in ("leaders","swim","ypt","matrix","training","missing","roster","scouts","health"):
        r=c.execute("SELECT csv FROM sbdata WHERE kind=?",(k,)).fetchone()
        rows[k]=list(csv.DictReader(io.StringIO(r[0]))) if r else []
        for x in rows[k]:
            if k=="scouts" or x.get("Role Group")=="Youth" or x.get("Youth/Adult")=="Youth" or (x.get("Type") or "").upper()=="YOUTH":
                youth.add(" ".join((x.get("Name") or ((x.get("First Name") or "")+" "+(x.get("Last Name") or ""))).split()).lower())
    for k in ("leaders","swim","ypt","matrix","training","missing"):
        for x in rows[k]:
            n=" ".join((x.get("Name") or "").split())
            if n.lower() in youth or x.get("Role Group")=="Youth" or x.get("Youth/Adult")=="Youth": continue
            ns.add(n)
    ns={n for n in ns if n}
    return {k for n in ns for k in mbc_keys(n)}
def mbc_private_merge(c):
    """Merge the private (dean-approved) T456 counselor list into mleaders/mbc once per name+badge; leader edits afterwards stick."""
    c.execute("CREATE TABLE IF NOT EXISTS mbc_merged(name TEXT, badge TEXT, PRIMARY KEY(name,badge))")
    p=os.path.join(A.G["D"],"data","seed","mbc_counselors.csv")
    if not os.path.isfile(p): return 0
    n=0; ml={mbc_norm(r["name"]):r["id"] for r in c.execute("SELECT id,name FROM mleaders")}
    src=list(csv.DictReader(open(p,encoding="utf-8-sig")))
    try: ad=_t456_adults(c)
    except Exception: ad=set()
    by={}; LOCAL=("anytown","example city","example town","example","example town","00000","00000","22405","22406","22134")
    for x in area_extra():
        ks=mbc_keys(x.get("Counselor","")); city=(x.get("City") or x.get("Location") or "").lower()
        if ks&ad and (not city or any(t in city for t in LOCAL)):
            k=sorted(ks&ad)[0]; by.setdefault(k,[x.get("Counselor",""),[]])[1].append(x["Badge"])
    for k,(nm1,bs) in by.items(): src.append({"counselor":nm1,"badges":"; ".join(bs),"t456_adult":"yes"})
    for r in src:
        if (r.get("t456_adult") or "").strip().lower() not in ("yes","y","true","1"): continue
        nm0=(r.get("counselor") or "").strip(); k=mbc_norm(nm0)
        if not k: continue
        if "," in nm0: l,f=[x.strip() for x in nm0.split(",",1)]; nm0=f+" "+l
        for b in re.split(r"[;|]",r.get("badges") or ""):
            b=mb_badge(b)[:60]
            if not b or c.execute("SELECT 1 FROM mbc_merged WHERE name IN (?,?) AND badge=?",(k,mbc_legacy(nm0),b.lower())).fetchone(): continue
            lid=ml.get(k) or _leader(c,"mleaders",nm0,""); ml[k]=lid
            if not c.execute("SELECT 1 FROM mbc WHERE leader_id=? AND lower(badge)=?",(lid,b.lower())).fetchone(): c.execute("INSERT INTO mbc VALUES(?,?)",(lid,b)); n+=1
            c.execute("INSERT OR IGNORE INTO mbc_merged VALUES(?,?)",(k,b.lower()))
    return n
def ps_override_init(c):
    """Manual position-training completions pending Scoutbook sync. Harmless once the Trained Leader report shows YES."""
    c.execute("CREATE TABLE IF NOT EXISTS ps_override(name TEXT, position TEXT, course TEXT, done TEXT, source TEXT, created INTEGER, PRIMARY KEY(name,position))")
    # Unit Leader's NMC SCO_536 override was seeded here until Scoutbook caught up; the 2026-11-16 Trained Leader export shows
    # New Member Coordinator Trained=YES, so it is no longer re-created on startup (row deleted 2026-11-16).
_init_pso=init_tables
def init_tables(c): _init_pso(c); ps_override_init(c)
_init_mbcm=init_tables
def init_tables(c): _init_mbcm(c); mbc_private_merge(c)
def mbc_search_scope():
    _,r=sbrows("mbcarea")
    if not r: return ""
    try:
        with A.db() as c:
            row=c.execute("SELECT v FROM settings WHERE k='mbcarea_search_scope'").fetchone()
        if row and row[0]:
            scope=json.loads(row[0])
            if scope.get("file")==r["fname"]: return scope.get("scope","")
    except Exception: pass
    return ""
def mbc_scope_suffix():
    s=mbc_search_scope()
    return " Search scope: "+s+"." if s else ""
def mbc_flag_html(flag):
    return f' <small style="opacity:.7">({esc(flag)})</small>' if flag else ""
def mbc_retained():
    rs,_=sbrows("mbcarea"); out=OrderedDict()
    for x in rs:
        if x.get("Flag"):
            n=x.get("Counselor","")
            if n not in out: out[n]=[x["Flag"],[]]
            if x.get("Badge","") not in out[n][1]: out[n][1].append(x.get("Badge",""))
    return sorted(out.items(),key=lambda z:z[0].lower())
def mbc_retained_html():
    ret=mbc_retained()
    if not ret: return ""
    li="".join(f'<li>{esc(n)}{mbc_flag_html(f)}</li>' for n,(f,bs) in ret)
    return f'<details style="font-size:.85em;margin:8px 0"><summary>{len(ret)} earlier area counselors retained because the latest search did not list them</summary><ul>{li}</ul></details>'
def mbc_report_note_html():
    ret=mbc_retained(); scope=mbc_search_scope()
    if not ret and not scope: return ""
    text=("Search scope: "+esc(scope)+". " if scope else "")
    flags=dict.fromkeys(f for _,(f,_) in ret)
    return '<p class=meta style="font-size:.85em">'+text+'</p>'+mbc_retained_html()
def area_mbc():
    rs,r=sbrows("mbcarea"); by={}; seen=set()
    for x in list(rs)+area_extra():
        b=mb_badge(x.get("Badge","")); x["Badge"]=b; kk=(mbc_norm(x.get("Counselor","")),b.lower())
        if kk in seen: continue
        by.setdefault(b,[]).append(x); seen.add(kk)
    # T456 counselors recorded in the portal also count as area counselors (the district export can lag)
    try:
        with A.db() as c: tr=c.execute("SELECT l.name,m.badge FROM mbc m JOIN mleaders l ON l.id=m.leader_id").fetchall()
    except Exception: tr=[]
    canon={k.lower():k for k in by}
    for nm0,b in tr:
        k=mbc_norm(nm0); b=mb_badge(b); bb=canon.get(b.lower(),b)
        if (k,bb.lower()) in seen: 
            for x in by.get(bb,[]):
                if mbc_norm(x.get("Counselor",""))==k: x["T456_Adult"]="yes"
            continue
        seen.add((k,bb.lower())); p=nm0.split()
        by.setdefault(bb,[]).append({"Counselor":(p[-1]+", "+" ".join(p[:-1])) if len(p)>1 else nm0,"Badge":bb,"Unit":"456","District":"Example","Location":"","T456_Adult":"yes"})
    return by,r
def route3(s,u,path,method,q,f):
    if path=="/leaders/data" and method=="GET": return pg_data(s,u) or True
    if path=="/leaders/whoswho": return pg_whoswho(s,u) or True
    if path=="/leaders/swim-health": return pg_swimhealth(s,u) or True
    if path=="/leaders/followup" and method=="GET": return pg_followup(s,u) or True
    m=re.fullmatch(r"/leaders/followup/([0-9a-f]{16})",path)
    if m and method=="POST":
        with A.db() as c:
            if c.execute("SELECT 1 FROM followup WHERE k=?",(m.group(1),)).fetchone(): c.execute("DELETE FROM followup WHERE k=?",(m.group(1),))
            else: c.execute("INSERT INTO followup VALUES(?,?,?)",(m.group(1),u["id"],int(time.time())))
            A.audit(c,u["id"],"followup_toggle",m.group(1))
        return A.redirect(s,"/leaders/followup") or True
    return route2(s,u,path,method,q,f)
def route_pre3(s,u,path,method):
    if path=="/leaders/data" and method=="POST": return data_post(s,u) or True
    return route_pre2(s,u,path,method)
# ================= Wood Badge: completed (beads) + "working my ticket" =================
BEADS='<svg class=beads viewBox="0 0 40 24" aria-label="Wood Badge beads"><path d="M2 4c8 10 28 10 36 0" fill=none stroke="#c9a46a" stroke-width="1.6"/><rect x="7" y="9" width="8" height="12" rx="3" fill="#8a5a2b" stroke="#e3c08a" stroke-width=".8"/><rect x="25" y="9" width="8" height="12" rx="3" fill="#8a5a2b" stroke="#e3c08a" stroke-width=".8"/><path d="M9 12h4M27 12h4" stroke="#e3c08a" stroke-width=".6"/></svg>'
WB_SEED=[("Sample Adult O","complete","2024-05-19"),("Sample Adult P","complete","2021-10-10"),("Sample Adult Q","complete","2021-10-26"),("Unit Member","working",""),("Sample Adult N","working",""),("Unit Member","working","")]
def wbinit(c):
    c.execute("CREATE TABLE IF NOT EXISTS woodbadge(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, status TEXT NOT NULL, completed TEXT DEFAULT '', course TEXT DEFAULT '', items TEXT DEFAULT '', progress INTEGER, notes TEXT DEFAULT '')")
    if not c.execute("SELECT 1 FROM woodbadge").fetchone():
        for n,st,d in WB_SEED: c.execute("INSERT INTO woodbadge(name,status,completed) VALUES(?,?,?)",(n,st,d))
_init2=init_tables
def init_tables(c): _init2(c); wbinit(c)
def pg_woodbadge(s,u,q):
    B=A.G["BASE"]; ed=q.get("edit",[""])[0]
    with A.db() as c: rs=c.execute("SELECT * FROM woodbadge ORDER BY status,name").fetchall()
    done=[r for r in rs if r["status"]=="complete"]; wk=[r for r in rs if r["status"]=="working"]
    dc="".join(f'<tr><td>{BEADS} <b>{esc(r["name"])}</b></td><td>{esc(r["completed"])}</td><td>{esc(r["course"])}</td><td><a href="{B}/leaders/woodbadge?edit={r["id"]}#edit">Edit</a></td></tr>' for r in done)
    def prog(r):
        if r["progress"] is None: return '<span class=meta>not entered</span>'
        return f'<div class=bar><i style="width:{max(4,int(1.6*r["progress"]))}px"></i>{r["progress"]}%</div>'
    wc="".join(f'<tr><td><b>{esc(r["name"])}</b></td><td>{prog(r)}</td><td style="white-space:pre-wrap">{esc(r["items"]) or "<span class=meta>ticket items not entered</span>"}</td><td><a href="{B}/leaders/woodbadge?edit={r["id"]}#edit">Edit</a></td></tr>' for r in wk)
    ef=""
    if ed.isdigit():
        r=next((x for x in rs if x["id"]==int(ed)),None)
        if r:
            ef=f'''<div class=box id=edit><h3>Edit: {esc(r["name"])}</h3><form class=f method=post action="{B}/leaders/woodbadge/{r["id"]}">{A.hidden_csrf(s)}
<label>Status <select name=status><option value=working{" selected" if r["status"]=="working" else ""}>Working my ticket</option><option value=complete{" selected" if r["status"]=="complete" else ""}>Completed (beaded)</option></select></label>
<label>Completed date <input type=date name=completed value="{esc(r["completed"])}"></label><label>Course (optional) <input name=course maxlength=80 value="{esc(r["course"])}"></label>
<label>Ticket items (one per line) <textarea name=items rows=5 maxlength=2000>{esc(r["items"])}</textarea></label><label>Progress % (blank = not entered) <input name=progress inputmode=numeric pattern="[0-9]{{0,3}}" value="{"" if r["progress"] is None else r["progress"]}"></label>
<label>Notes <input name=notes maxlength=300 value="{esc(r["notes"])}"></label><button>Save</button></form></div>'''
    add=f'<details class=box><summary><b>+ Add leader</b></summary><form class=f method=post action="{B}/leaders/woodbadge/new">{A.hidden_csrf(s)}<label>Name <input name=name required maxlength=80></label><label>Status <select name=status><option value=working>Working my ticket</option><option value=complete>Completed</option></select></label><button>Add</button></form></details>'
    s._mtitle="Wood Badge"
    return A.shell(s,u,"woodbadge",f'''<h2>Wood Badge</h2><p>Troop 456 Wood Badgers and leaders working their tickets. Completion dates are from Scoutbook. Ticket items and progress are entered by the participant or the Training Chair.</p>
<div class=kpis><div class=kpi data-k=ok><b>{len(done)}</b><span>Beaded leaders</span></div><div class=kpi data-k=info><b>{len(wk)}</b><span>Working their ticket</span></div></div>{ef}
<h3>Working my ticket</h3><div class="box tw"><table class=lt><thead><tr><th>Leader</th><th>Progress</th><th>Ticket items</th><th></th></tr></thead>{wc or "<tr><td colspan=4 class=empty>Nobody yet.</td></tr>"}</table></div>
<h3>Completed Wood Badge</h3><div class="box tw"><table class=lt><thead><tr><th>Leader</th><th>Completed</th><th>Course</th><th></th></tr></thead>{dc}</table></div>{add}''')
def route4(s,u,path,method,q,f):
    if path=="/leaders/woodbadge" and method=="GET": return pg_woodbadge(s,u,q) or True
    m=re.fullmatch(r"/leaders/woodbadge/(new|\d+)",path)
    if m and method=="POST":
        st=f.get("status") if f.get("status") in ("working","complete") else "working"
        with A.db() as c:
            if m.group(1)=="new":
                n=" ".join(str(f.get("name","")).split())[:80]
                if n: c.execute("INSERT OR IGNORE INTO woodbadge(name,status) VALUES(?,?)",(n,st))
            else:
                pr=str(f.get("progress","")).strip(); pr=min(100,int(pr)) if pr.isdigit() else None
                c.execute("UPDATE woodbadge SET status=?,completed=?,course=?,items=?,progress=?,notes=? WHERE id=?",(st,_date(str(f.get("completed",""))),str(f.get("course",""))[:80],str(f.get("items",""))[:2000],pr,str(f.get("notes",""))[:300],int(m.group(1))))
            A.audit(c,u["id"],"woodbadge_edit",m.group(1))
        return A.redirect(s,"/leaders/woodbadge") or True
    return route3(s,u,path,method,q,f)
# ---------------- Scribe's Corner: leader uploads published to the public Library ----------------
SCR_CATS=["PLC Notes","Newsletter","Other"]
SCR_MAX=20*1024*1024
SCR_EXT={".pdf":"application/pdf",".docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document",".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".gif":"image/gif",".webp":"image/webp"}
SCR_INLINE={".pdf",".jpg",".jpeg",".png",".gif",".webp"}
def scr_dir(): d=os.path.join(A.G["D"],"data","scribe"); os.makedirs(d,mode=0o700,exist_ok=True); return d
def scr_magic(ext,data):
    """Validate the real file type from its leading bytes; extension must agree."""
    if ext==".pdf": return data[:5]==b"%PDF-"
    if ext in (".jpg",".jpeg"): return data[:3]==b"\xff\xd8\xff"
    if ext==".png": return data[:8]==b"\x89PNG\r\n\x1a\n"
    if ext==".gif": return data[:6] in (b"GIF87a",b"GIF89a")
    if ext==".webp": return data[:4]==b"RIFF" and data[8:12]==b"WEBP"
    if ext==".docx":
        if data[:4]!=b"PK\x03\x04": return False
        import zipfile
        try: return "word/document.xml" in zipfile.ZipFile(io.BytesIO(data)).namelist()
        except Exception: return False
    return False
def _init_scr(c):
    c.execute("""CREATE TABLE IF NOT EXISTS scribe_docs(id INTEGER PRIMARY KEY, category TEXT NOT NULL, title TEXT NOT NULL, date TEXT NOT NULL, descr TEXT DEFAULT '',
      stored TEXT NOT NULL, filename TEXT NOT NULL, size INTEGER, uploaded_by INTEGER, created INTEGER, published INTEGER DEFAULT 1)""")
_init_scr0=init_tables
def init_tables(c): _init_scr0(c); _init_scr(c)
def scr_public():
    """Published items for the public site: {category:[row,...]} newest first."""
    out={k:[] for k in SCR_CATS}
    try:
        with A.db() as c:
            for r in c.execute("SELECT * FROM scribe_docs WHERE published=1 ORDER BY date DESC,id DESC"): out.setdefault(r["category"],[]).append(r)
    except Exception: pass
    return out
def pg_scribe(s,u,err="",msg=""):
    B=A.G["BASE"]
    with A.db() as c: un=users(c); rs=c.execute("SELECT * FROM scribe_docs ORDER BY date DESC,id DESC").fetchall()
    cats=lambda sel: "".join(f'<option{" selected" if x==sel else ""}>{esc(x)}</option>' for x in SCR_CATS)
    def li(r):
        mine=u["role"]=="admin" or r["uploaded_by"]==u["id"]; cs=A.hidden_csrf(s)
        st='<span class="st s-current">Published</span>' if r["published"] else '<span class="st s-missing">Unpublished</span>'
        view=f'<a href="{B}/scribe/files/{r["id"]}/{urllib.parse.quote(r["filename"])}" target=_blank rel=noopener>View</a>' if r["published"] else ""
        ed=f'''<details><summary>Edit</summary><form class=f method=post action="{B}/leaders/scribe/{r["id"]}/edit">{cs}<label>Title <input name=title maxlength=120 required value="{esc(r["title"])}"></label><label>Category <select name=category>{cats(r["category"])}</select></label><button>Save</button></form></details>'''
        tog=f'<form class=inl method=post action="{B}/leaders/scribe/{r["id"]}/{"unpublish" if r["published"] else "publish"}">{cs}<button>{"Unpublish" if r["published"] else "Publish"}</button></form>'
        dl=f'<form class=inl method=post action="{B}/leaders/scribe/{r["id"]}/delete" onsubmit="return confirm(\'Delete this document permanently?\')">{cs}<button>Delete</button></form>' if mine else ""
        d=f'<br><small>{esc(r["descr"])}</small>' if r["descr"] else ""
        return f'<li><span class=cat>{esc(r["category"])}</span> <b>{esc(r["title"])}</b> <span class=meta>{esc(r["date"])} · {esc(un.get(r["uploaded_by"],"?"))} · {esc(r["filename"])} ({(r["size"] or 0)//1024+1} KB)</span> {st} {view} {tog} {dl}{d}{ed}</li>'
    lst="".join(li(r) for r in rs) or '<li class=empty>Nothing published yet.</li>'
    rem='''<div class=box style="border-left:6px solid #f59e0b"><b>&#9888; This is a PUBLIC document.</b> Anything uploaded here appears on the public troop website (Library &rsaquo; Scribe's Corner) for anyone to read and download.
<ul style="margin:6px 0 0 18px"><li>Scouts: <b>first name and last initial only</b> (e.g. "Scout W.").</li><li>No phone numbers, email or home addresses, birthdays, medical or health information, or other personal details.</li><li>No photos that identify a Scout's school or home. Check the whole document (including headers and footers) before you upload.</li></ul></div>'''
    form=f'''<details class=box open><summary><b>+ Publish a document</b></summary><form class=f method=post action="{B}/leaders/scribe" enctype="multipart/form-data">{A.hidden_csrf(s)}
<label>Title <input name=title maxlength=120 required></label><label>Category <select name=category>{cats("PLC Notes")}</select></label><label>Meeting / document date <input type=date name=date required value="{dt.date.today().isoformat()}"></label>
<label>File (PDF, DOCX, JPG, PNG, GIF, WEBP; up to 20 MB) <input type=file name=file required accept="{",".join(SCR_EXT)}"></label><label>Short description (optional) <input name=descr maxlength=200></label>
<label style="display:flex;gap:8px;align-items:flex-start"><input type=checkbox name=ok value=1 required style="width:auto;margin-top:4px"> <span>I checked this document: Scouts are first name + last initial only, and it contains no phone numbers, addresses, medical or other personal information.</span></label><button>Publish to public site</button></form></details>'''
    s._mtitle="Scribe's Corner"
    return A.shell(s,u,"scribe",f'<style>{CSS}</style><h2 class=mdesk>Scribe\'s Corner</h2><p>Documents published here appear on the public site under <a href="{B}/scribe" target=_blank>Library &rsaquo; Scribe\'s Corner</a>, grouped as PLC Notes, Newsletters and Other. Any leader can publish; the uploader or an admin can delete.</p>{rem}{err}{msg}{form}<h3>Published items</h3><div class=box><ul class=dl>{lst}</ul></div>')
def scr_save(s,u,fl,fi):
    cat=fl.get("category",""); date=fl.get("date",""); title=" ".join(fl.get("title","").split())[:120]
    if cat not in SCR_CATS or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date) or not title: return "Choose a category, a date and a title."
    if fl.get("ok")!="1": return "Please confirm the privacy check before publishing."
    fn,data=fi.get("file",("",b""))
    if not fn or not data: return "Attach a file."
    name=A.G["safe_name"](fn); ext=os.path.splitext(name)[1].lower()
    if ext not in SCR_EXT: return "File type not allowed (PDF, DOCX, JPG, PNG, GIF or WEBP)."
    if len(data)>SCR_MAX: return "File too large (max 20 MB)."
    if not scr_magic(ext,data): return "The file's contents don't match its type. Please export it again as a real "+ext.upper().strip(".")+" file."
    stored=secrets.token_hex(12)+ext; fd=os.open(os.path.join(scr_dir(),stored),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f: f.write(data)
    with A.db() as c:
        cur=c.execute("INSERT INTO scribe_docs(category,title,date,descr,stored,filename,size,uploaded_by,created,published) VALUES(?,?,?,?,?,?,?,?,?,1)",(cat,title,date," ".join(fl.get("descr","").split())[:200],stored,name,len(data),u["id"],int(time.time())))
        A.audit(c,u["id"],"scribe_published",f"#{cur.lastrowid} {cat}: {title} ({name})")
    return None
def scr_file(s,i,inline=True):
    """Public file response (published items only). Returns True if handled."""
    with A.db() as c: r=c.execute("SELECT * FROM scribe_docs WHERE id=? AND published=1",(i,)).fetchone()
    if not r: return False
    fp=os.path.join(scr_dir(),r["stored"])
    if not os.path.isfile(fp): return False
    ext=os.path.splitext(r["stored"])[1]; fn=re.sub(r'[^A-Za-z0-9._ -]',"_",r["filename"])
    disp=("inline" if ext in SCR_INLINE else "attachment")+f'; filename="{fn}"'
    s.send(200,open(fp,"rb").read(),SCR_EXT.get(ext,"application/octet-stream"),hdr=[("Content-Disposition",disp),("Cache-Control","no-cache"),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"),("X-Robots-Tag","noindex")])
    return True
_scr_pre_prev=route_pre3
def route_pre3(s,u,path,method):
    if path=="/leaders/scribe" and method=="POST":
        ln=int(s.headers.get("Content-Length",0) or 0)
        if ln<=0 or ln>SCR_MAX+256*1024: s.close_connection=True; return pg_scribe(s,u,'<p class=err>Upload too large (max 20 MB).</p>') or True
        body=s.rfile.read(ln); ct=s.headers.get("Content-Type","")
        if not ct.startswith("multipart/form-data"): return pg_scribe(s,u,'<p class=err>Bad upload.</p>') or True
        fl,fi=A.G["parse_multipart"](s.headers,body)
        if not A.ok_csrf(s,fl): return pg_scribe(s,u,'<p class=err>Form expired. Please reload and try again.</p>') or True
        e=scr_save(s,u,fl,fi)
        if e: return pg_scribe(s,u,f'<p class=err>{esc(e)}</p>') or True
        return A.redirect(s,"/leaders/scribe") or True
    return _scr_pre_prev(s,u,path,method)
_scr_r4_prev=route4
def route4(s,u,path,method,q,f):
    if path=="/leaders/scribe" and method=="GET": return pg_scribe(s,u) or True
    m=re.fullmatch(r"/leaders/scribe/(\d+)/(edit|publish|unpublish|delete)",path)
    if m and method=="POST":
        i=int(m.group(1)); act=m.group(2)
        with A.db() as c:
            r=c.execute("SELECT * FROM scribe_docs WHERE id=?",(i,)).fetchone()
            if not r: return A.redirect(s,"/leaders/scribe") or True
            if act=="edit":
                t=" ".join(str(f.get("title","")).split())[:120]; cat=f.get("category")
                if t and cat in SCR_CATS: c.execute("UPDATE scribe_docs SET title=?,category=? WHERE id=?",(t,cat,i)); A.audit(c,u["id"],"scribe_edited",f"#{i} {cat}: {t}")
            elif act in ("publish","unpublish"):
                c.execute("UPDATE scribe_docs SET published=? WHERE id=?",(1 if act=="publish" else 0,i)); A.audit(c,u["id"],"scribe_"+act+"ed",f"#{i} {r['title']}")
            elif act=="delete":
                if not (u["role"]=="admin" or r["uploaded_by"]==u["id"]): return s.send(403,"Only the uploader or an admin can delete this.","text/plain") or True
                c.execute("DELETE FROM scribe_docs WHERE id=?",(i,)); A.audit(c,u["id"],"scribe_deleted",f"#{i} {r['title']} ({r['filename']})")
                try: os.remove(os.path.join(scr_dir(),r["stored"]))
                except OSError: pass
        return A.redirect(s,"/leaders/scribe") or True
    return _scr_r4_prev(s,u,path,method,q,f)
# ---------------- Treasurer webmail (2026-11-16, Unit Leader): leaders-only setup guide + PDF ----------------
_tm_r4_prev=route4
def route4(s,u,path,method,q,f):
    import treasurer_mail as TM
    if path=="/leaders/treasurer-mail" and method=="GET":
        s._mtitle="Treasurer Webmail"
        body=f'<style>{TM.PORTAL_CSS}</style><h2 class=mdesk>Treasurer Webmail</h2>'+TM.guide_body(A.G["BASE"])
        return A.shell(s,u,"treasurermail",body) or True
    if path=="/leaders/treasurer-mail/"+TM.PDF_NAME and method=="GET":
        fp=os.path.join(A.G["D"],"data","leaders-docs",TM.PDF_NAME)
        if not os.path.isfile(fp): return s.send(404,"Guide not found.","text/plain") or True
        return s.send(200,open(fp,"rb").read(),"application/pdf",hdr=[("Content-Disposition",'inline; filename="'+TM.PDF_NAME+'"'),("Cache-Control","no-store"),("X-Robots-Tag","noindex")]) or True
    return _tm_r4_prev(s,u,path,method,q,f)
