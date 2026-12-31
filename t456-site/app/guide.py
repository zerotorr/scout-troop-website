"""Leader Portal Guide / FAQ: one content source for the /leaders/help page and the PDF (build_guide_pdf)."""
import os, html
esc=html.escape
# Section: (id, title, blocks). Block types: ("p",text) ("ul",[...]) ("tip",text) ("how",title,[steps]) ("qa",q,a) ("img",file,caption) ("quote",key)
S=[
("start","Welcome",[("p","This guide covers what is on the Troop 456 website and how adult leaders use the Adult Leader Portal. It describes only features that exist on the live site today."),
 ("quote","brother"),
 ("tip","The portal is for registered adult leaders and committee members only. Please don't forward screenshots, exports or PDFs outside the adult leadership.")]),
("publicprivate","Public site vs. Adult Leaders portal",[
 ("p","<b>Public, no sign-in:</b> the home page, the troop calendar (with a subscribable .ics feed), the Library (forms, official links and the Quartermaster section), the Grubmaster &amp; Quartermaster Patrol Binders (blank template plus patrol versions), Scribe's Corner (the monthly newsletter, which also appears in Community Newsletter) and Scribe's Notes."),
 ("p","<b>Private, sign-in required:</b> everything under /leaders: training and YPT records, positions, merit badge counselors, swim and health dates, follow-up, advancement, finances, committee documents and notes, reports and exports."),
 ("ul",["<b>PII policy:</b> Scouts appear as first name + last initial (for example \"Scout W.\"), on public pages and inside the portal too. No phone numbers, emails or addresses are published.",
        "<b>RSVPs stay in the Stack App.</b> The site doesn't take RSVPs. The calendar says \"RSVP in the Stack App\".",
        "<b>Gear tracking is on paper.</b> Print the blank Gear Sign-Out Sheet from Library &rarr; Quartermaster. The physical binder lives in the trailer or with the Quartermaster.",
        "<b>Scout accounts:</b> there are none. Only adult accounts (admin, leader, committee) exist."]),
 ("tip","Before you publish anything public (a calendar event, a note), make sure it contains no Scout's full name and no contact details.")]),
("signin","Signing in, passwords, roles and lockout",[
 ("ul",["<b>Sign in:</b> example.org/leaders, or the Adult Leaders link in the site menu.",
        "<b>New account:</b> use \"Request an account\" on the sign-in page. The portal admin approves each request.",
        "<b>Change your password:</b> Settings (top bar) &rarr; current password, then the new one twice. At least 8 characters. Changing it signs out your other sessions.",
        "<b>Lockout:</b> after 5 failed attempts for one username (or 20 from one network) in 15 minutes, sign-in pauses for 15 minutes.",
        "<b>Sessions:</b> a browser session lasts about 14 days. The installed home-screen app stays signed in for up to 90 days."]),
 ("p","<b>Roles</b> (enforced on the server; every change is logged):"),
 ("table",["Permission","Admin","SM / ASM","Committee"],[["View portal pages, reports, exports","Yes","Yes","Yes"],["Calendar admin + annual planner (publish)","Yes","Yes","Yes"],["SM / ASM documents (upload)","Yes","Yes","Yes"],["Committee documents (upload)","Yes","Yes","Yes"],["Finances: receipts and finance docs","Yes","Yes","Yes"],["Scoutbook data uploads; training / MBC / follow-up edits","Yes","Yes","Yes"],["Accounts, audit log, access matrix","Yes","No","No"]]),
 ("p","Scoutmaster / Assistant Scoutmasters and every committee position (Committee Chair, COR, Treasurer, Advancement Chair, New Member Coordinator and the rest) have identical access. Only account management and the audit log are admin-only."),
 ("tip","If you see \"Not permitted\", your role doesn't include that action. Ask the portal admin.")]),
("pages","The portal, page by page",[
 ("img","g_home.jpg","Dashboard (desktop). On a phone, the sidebar becomes a bottom tab bar with Home, Calendar, Training, Reports and More."),
 ("qa","Dashboard (Home)","KPI tiles (events in the next 30 days, documents filed, receipts this year), quick links, a Baden-Powell tribute, the knot of the day, next events and recently filed documents."),
 ("qa","My Action Items","Your own expiring or expired trainings, outstanding position courses, and follow-up items with your name. If it matched the wrong Scoutbook record, use \"Fix the match\"."),
 ("qa","Who's Who","Adult and youth positions from Scoutbook (youth as first name + last initial). It flags when no Senior Patrol Leader is recorded. Has a CSV button."),
 ("qa","Training Tracker","Grid of registered adults &times; courses (YPT, Hazardous Weather, Safe Swim Defense, Safety Afloat, Climb On Safely, IOLS, position-specific, CPR/AED, WFA and more). Colors: Current (green), Expiring within 90 days (amber), Expired (red), Missing (gray). Also activity-readiness flags and a training reference table with sources. Parent-only adults are listed separately and never counted or flagged. You can edit by hand or import a CSV."),
 ("qa","MB Counselors","Troop counselors by badge, and Eagle-required coverage: OK (2+), Thin (1), Gap (0). Also the number of area counselors per Eagle badge, with a list of names (no contact info) for each badge."),
 ("qa","Swim &amp; Health","Swim classification and test expiration, plus Annual Health &amp; Medical Record Part A/B and C dates, with missing or expired ones flagged."),
 ("qa","Follow-up","The committee checklist built from Scoutbook's missing-data export, grouped by category. Click the box to mark an item done. Checkmarks survive a fresh upload while the item is still listed. Items for parent-only adults are left out."),
 ("qa","Advancement","Each Scout's current rank, merit badge count and Eagle-required badges earned, plus a rank chart. For the Eagle countdown, a leader enters the Scout's Eagle deadline (18th birthday) from Scoutbook. The portal shows only the countdown, never a birth date."),
 ("qa","Committee Meeting Kit","Pick a meeting date and the agenda builds itself: minutes on file, Treasurer, advancement in the last 31 days, YPT and training, recharter, next 60 days of events, old business and follow-up. Download it as a PDF."),
 ("qa","Finances","Log receipts (date, vendor, amount, category, event) and upload finance documents. The Finance report summarizes them. With no receipts logged, it says so; the Treasurer's books remain the official record."),
 ("qa","Recruiting &amp; recharter","New Scouts per program year (September to August), the tenure and grade mix of current Scouts, and days until unit registrations expire. Departed Scouts aren't in the export, so this shows how long current Scouts have stayed, not a drop-out rate."),
 ("qa","Succession","Every registered adult position, who holds it, a planned successor and readiness (Ready now, Ready in 1 year, Developing, No successor)."),
 ("qa","Annual Planner","A September-to-August program-year board. Add items as <b>drafts</b> (leader-only). <b>Publish</b> puts an item on the public calendar and .ics feed, and <b>Unpublish</b> removes it. Publishing is blocked if the description looks like it contains a person's name."),
 ("img","g_planner.jpg","Annual planner"),
 ("qa","Calendar admin","Add or edit any event directly. Events appear on the public calendar."),
 ("qa","Reports","Committee Snapshot, Trained Leader (required training), Activity Certifications, MBC Coverage, Missing Data, Swim &amp; Health and Finance. Each has interactive charts on screen, a CSV export and a print-ready PDF."),
 ("img","g_report.jpg","Activity Certifications report"),
 ("qa","Scoutbook data","Upload fresh Scoutbook / my.scouting CSV exports. Each file is recognized by its column headers and replaces the previous version of that dataset (positions, Trained Leader, YPT, course matrix, swim, health, missing data, area counselors, Scout roster, advancement)."),
 ("qa","Documents, Notes, Templates","Committee docs and SM/ASM docs (uploads with a category and date), Committee notes (leader-only) and Scribe's Notes (public), Scribe's Corner publishing (public Library), plus T456 templates for minutes, PLC notes and event plans."),
 ("qa","Audit log (admin)","Every sign-in, edit, upload, export and publish, filterable by action and user. Passwords are never logged."),
 ("qa","Digest preview","What a weekly leader email would contain (your items, the next two weeks, troop health). <b>Sending is disabled.</b> The portal sends no email."),
 ("qa","Wood Badge","Beaded leaders (with bead icons) and leaders working their ticket. The participant or Training Chair enters ticket items and progress."),
 ("qa","Critters toggle","Small original patrol-animal silhouettes wander the portal. Turn them off in the sidebar (Critters: on/off) or with More &rarr; Toggle critters. Reduced-motion settings are always honored."),
 ("qa","Privacy FAQ","Q&amp;A on what's public, Youth Protection digital rules, COPPA and data retention, with official sources."),
 ("qa","Help / FAQ","This guide, with a PDF download.")]),
("howto","Common tasks",[
 ("how","Refresh the Scoutbook data",["In Scoutbook / my.scouting, export the reports you need as CSV (Trained Leader, YPT, course matrix, swim, health, roster, advancement).","Portal &rarr; Scoutbook data &rarr; choose the files (you can select several) &rarr; Upload &amp; import.","Check the results list: each file shows the dataset it matched and its row count. \"Not recognized\" means the headers changed."]),
 ("how","Run a Trained Leader report",["Reports &rarr; Trained Leader.","Review the summary tiles and charts on screen.","Click PDF for the print version, or CSV for a spreadsheet. Only registered adults are included; parent-only adults are excluded."]),
 ("how","Publish to Scribe's Corner (public)",["Documents &rarr; Scribe's Corner. Enter a title, pick a category (PLC Notes, Newsletter or Other), the meeting or document date, and attach a PDF, Word (DOCX) or image file (up to 20 MB). Add a short description if you like.","It's PUBLIC: anyone can read it at Library &rsaquo; Scribe's Corner. Scouts must be first name + last initial only. No phone numbers, addresses, birthdays, medical or other personal details. Tick the privacy check, then Publish.","Each item can be edited (title, category), unpublished (hidden from the public site, kept in the portal) or published again. The uploader or an admin can delete it. Every action is in the audit log."]),
 ("how","Prep a committee meeting",["Refresh the Scoutbook data a day or two before.","Meeting kit &rarr; pick the date &rarr; Build agenda &rarr; review.","Download the Agenda PDF and the Snapshot PDF. Use Templates &rarr; Committee minutes for the notes, then upload the minutes in Committee docs."]),
 ("how","Publish an event to the public calendar",["Annual planner &rarr; Plan an event: title, dates, location, type and a public description with no names.","It appears as a Draft. Click Publish to put it on the public calendar and .ics feed.","Unpublish takes it down. To edit published details, use Calendar admin."]),
 ("tip","Every page that shows a table has a CSV button where you need one: Training, MB Counselors, Swim &amp; Health, Follow-up and Who's Who.")]),
("data","Where the data comes from",[
 ("ul",["<b>Scoutbook / my.scouting CSV exports</b> uploaded by leaders: training, YPT, positions, swim, health, missing data, area counselors, Scout roster and advancement. The data is only as current as the last upload; every page shows the source file and upload date.",
        "<b>Entered in the portal:</b> calendar events, planner items, receipts, documents, succession plans, Eagle deadlines, Wood Badge progress and follow-up checkmarks.",
        "<b>Official records stay official:</b> my.scouting.org for training and registration, Scoutbook for advancement, the Treasurer's books for money."]),
 ("quote","prepared")]),
("contact","Who to contact",[("p","Questions, account requests, role changes or problems: <b>Unit Member, portal admin.</b>"),
 ("tip","There are a few hidden Wood Badge surprises tucked around the portal. Happy hunting!"),("quote","game")]),
]
def _q(k):
    import portal_ui as P
    return P.QUOTES[k]
def html_page(B):
    toc="".join(f'<li><a href="#{i}">{t}</a></li>' for i,t,_ in S); out=""
    for i,t,bl in S:
        out+=f'<h3 id={i}>{t}</h3>'
        for b in bl:
            k=b[0]
            if k=="p": out+=f"<p>{b[1]}</p>"
            elif k=="ul": out+="<ul>"+"".join(f"<li>{x}</li>" for x in b[1])+"</ul>"
            elif k=="tip": out+=f'<div class=gtip>&#128161; {b[1]}</div>'
            elif k=="qa": out+=f'<details class=box><summary><b>{b[1]}</b></summary><p>{b[2]}</p></details>'
            elif k=="how": out+=f'<div class=lcardl><h4>How to: {b[1]}</h4><ol>'+"".join(f"<li>{x}</li>" for x in b[2])+"</ol></div>"
            elif k=="quote": t2,src,u=_q(b[1]); out+=f'<blockquote class=bpq>&ldquo;{esc(t2)}&rdquo;<br><a href="{esc(u)}" target=_blank rel=noopener><small>{esc(src)}</small></a></blockquote>'
            elif k=="table": out+='<div class="box tw"><table class=lt><thead><tr>'+"".join(f"<th>{h}</th>" for h in b[1])+"</tr></thead>"+"".join("<tr>"+"".join(f"<td>{c}</td>" for c in r)+"</tr>" for r in b[2])+"</table></div>"
    return f'<style>.gtip{{background:rgba(56,214,255,.1);border-left:3px solid #38d6ff;padding:8px 12px;border-radius:6px;margin:8px 0}}</style><h2>Help / FAQ: Leader Portal Guide</h2><p><a class=csvb href="{B}/leaders/help.pdf">&#128196; Download the guide (PDF)</a></p><div class=box><b>Contents</b><ol>{toc}</ol></div>{out}'
import re
def _plain(t): return html.unescape(re.sub(r"<[^>]+>","",t))
def build_pdf(imgdir,out):
    import pdfgen as P
    def render(tocpages):
        p=P.PDF("Leader Portal Guide","What's on the Troop 456 site and how to use the Adult Leader Portal",source="Troop 456 live site and portal code, verified October 2026",asof="October 20, 2026")
        p._sum=True; p.h2("Contents")
        for n,(i,t,_) in enumerate(S):
            pg=str(tocpages.get(i,"")); p.text(48,p.y+10,f"{n+1}.  {_plain(t)}",10.5); w=P.tw(f"{n+1}.  {_plain(t)}",10.5)
            p._o(f"{P._c((190,196,205))} RG .5 w [1 2] 0 d {54+w:.1f} {p.H-p.y-9:.1f} m {p.W-60:.1f} {p.H-p.y-9:.1f} l S [] 0 d"); p.text(p.W-40,p.y+10,pg,10.5,True,P.NAVY,align="r"); p.y+=18
        p.y+=8; pages={}
        for n,(i,t,bl) in enumerate(S):
            if n>0: p.ensure(260) if i!="pages" else p.new_page()
            pages[i]=len(p.pages); p.h2(f"{n+1}. {_plain(t)}")
            for b in bl:
                k=b[0]
                if k=="p": p.para(_plain(b[1]),9.5)
                elif k=="ul":
                    for x in b[1]:
                        ls=p.wrap(_plain(x),9.5,p.W-90)
                        for j,l in enumerate(ls): p.ensure(14); (p.rect(44,p.y+5,3.5,3.5,P.RED) if j==0 else None); p.text(54,p.y+10,l,9.5); p.y+=13.5
                        p.y+=3
                    p.y+=4
                elif k=="tip":
                    ls=p.wrap(_plain(b[1]),9,p.W-110); h=len(ls)*13+14; p.ensure(h+8)
                    p.rect(36,p.y,p.W-72,h,(234,246,252)); p.rect(36,p.y,3,h,P.CYAN); p.text(48,p.y+14,"TIP",7.5,True,P.CYAN)
                    for j,l in enumerate(ls): p.text(72,p.y+14+j*13,l,9,False,(30,50,70))
                    p.y+=h+10
                elif k=="qa":
                    ls=p.wrap(_plain(b[2]),9,p.W-90); p.ensure(len(ls)*12.5+26); p.text(36,p.y+10,_plain(b[1]),10.5,True,P.NAVY); p.y+=15
                    for l in ls: p.ensure(13); p.text(44,p.y+9,l,9,False,(45,45,45)); p.y+=12.5
                    p.y+=7
                elif k=="how":
                    ls=[p.wrap(_plain(x),9,p.W-120) for x in b[2]]; h=sum(len(x) for x in ls)*12.5+len(ls)*5+30; p.ensure(h+6)
                    p.rect(36,p.y,p.W-72,h,(247,248,251),(214,220,229)); p.rect(36,p.y,p.W-72,3,P.GOLD); p.text(48,p.y+19,"HOW TO: "+_plain(b[1]).upper(),9,True,P.NAVY); y=p.y+34
                    for n2,x in enumerate(ls):
                        p.rect(50,y-8,13,13,P.NAVY); p.text(56.5,y+1.5,str(n2+1),7.5,True,(255,255,255),align="c")
                        for l in x: p.text(72,y+1,l,9); y+=12.5
                        y+=5
                    p.y+=h+10
                elif k=="quote":
                    t2,src,_=_q(b[1]); ls=p.wrap("\u201c"+t2+"\u201d",10.5,p.W-130); h=len(ls)*14+26; p.ensure(h+8)
                    p.rect(56,p.y,2.5,h-6,P.GOLD); p.fleur(p.W-70,p.y+18,22,(225,205,150))
                    for j,l in enumerate(ls): p.text(68,p.y+12+j*14,l,10.5,False,(60,50,30))
                    p.text(68,p.y+12+len(ls)*14+2,"- "+src,7.5,True,P.GRAY); p.y+=h+8
                elif k=="img":
                    f=os.path.join(imgdir,b[1])
                    if os.path.exists(f): p.image(f,p.W-120,b[2])
                elif k=="table":
                    p.table(b[1],b[2],[240,90,90,100],colors=lambda r,c,_b=b: (P.OK if _b[2][r][c]=="Yes" else P.BAD) if c>0 else None)
        p.source_line(); return p,pages
    _,pages=render({}); p,pages2=render(pages)
    open(out,"wb").write(p.output()); return pages2
