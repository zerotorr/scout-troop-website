"""Adult Leader Portal, phase 2: reports (ECharts + PDF/CSV), advancement, action items, readiness, meeting kit,
recruiting/recharter, succession, annual planner, audit/RBAC, digest preview. Leader-only. Python 3.9 compatible."""
import os, re, csv, io, json, time, html, datetime as dt, urllib.parse
import app as A, leaders as L, pdfgen as P
esc=lambda v: html.escape(str(v if v is not None else ""))
def TODAY():
    """Today in the troop's zone (the container clock is UTC, so date.today() rolls over at 7 PM ET)."""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/New_York")).date()
    except Exception: return dt.date.today()
# ---------------- shared data ----------------
def rows(kind):
    rs,meta=L.sbrows(kind)
    return [{(k or "").strip():(v or "").strip() for k,v in r.items() if k} for r in rs], meta
def parent_only():
    """Names whose every YPT / matrix row lists only Parent (or nothing). A second Scoutbook member ID that is
    Parent-only (e.g. Sample Adult Q) must not hide that person's registered position."""
    po=set(); reg=set()
    for k,col in (("ypt","Position"),("matrix","Position(s)")):
        for r in rows(k)[0]:
            n=r.get("Name","")
            ps=[p.strip() for p in r.get(col,"").split(";") if p.strip()]
            if not ps or all(p=="Parent" for p in ps): po.add(n)
            else: reg.add(n)
    return po-reg
def registered_names():
    po=parent_only(); out=set()
    for r in rows("ypt")[0]:
        if r.get("Name") and r["Name"] not in po: out.add(r["Name"])
    for r in rows("leaders")[0]:
        if r.get("Role Group")=="Adult": out.add(r.get("Name",""))
    out.discard(""); return out-po
def ypt_counts():
    po=parent_only(); c={"current":0,"expiring":0,"expired":0,"missing":0}; per=[]
    for r in rows("ypt")[0]:
        if r.get("Name") in po: continue
        st,d=L.tstatus(L._date(r.get("YPT Expiration","")))
        c[st]+=1; per.append((r["Name"],"; ".join(x.strip() for x in r.get("Position","").split(";") if x.strip() and x.strip()!="Parent"),st,d))
    return c,per
def position_trained():
    """Registered adults trained for ALL their positions (Trained Leader report) vs not (partial/none/not on report)."""
    lr=leader_req(); req={n:e for n,e in lr.items() if e["ps_status"]}
    return {n for n,e in req.items() if e["ps_status"][0]=="current"},{n for n,e in req.items() if e["ps_status"][0]!="current"}
# ---------------- required training model (registered leaders only) ----------------
# Position -> position-specific requirement: (label, course-matrix column or None). Positions not listed need no position-specific course.
PS_MAP=[("assistant scoutmaster",("Scoutmaster & Assistant Scoutmaster Position-Specific","Scoutmaster/ASM Specific")),
 ("scoutmaster",("Scoutmaster & Assistant Scoutmaster Position-Specific","Scoutmaster/ASM Specific")),
 ("committee chair",("Troop Committee Challenge / Committee position-specific","Troop Committee Challenge")),
 ("committee member",("Troop Committee Challenge / Committee position-specific","Troop Committee Challenge")),
 ("unit advancement chair",("Troop Committee Challenge / Committee position-specific","Troop Committee Challenge")),
 ("unit treasurer",("Troop Committee Challenge / Committee position-specific","Troop Committee Challenge")),
 ("unit training chair",("Troop Committee Challenge / Committee position-specific","Troop Committee Challenge")),
 ("new member coordinator",("New Member Coordinator position-specific",None)),
 ("chartered organization re",("Chartered Organization Representative (COR) training","COR Training"))]
NO_PS=("unit scouter reserve","merit badge counselor","parent","executive officer")
REQ_ALL=("SYT","HazWx")
def _pos_list(txt):
    out=[]
    for p in re.split(r"[;,]",txt or ""):
        p=p.strip().split(". ")[0].strip(" .")
        if p.lower().startswith("chartered organization re"): p="Chartered Organization Rep."
        if p and p not in out: out.append(p)
    return out
def ps_for(pos):
    pl=pos.lower()
    if any(pl.startswith(x) for x in NO_PS): return None
    return next((v for k,v in PS_MAP if pl.startswith(k)),None)
def leader_req():
    """name -> {"positions":[...], "ps":[(position,label,col)], "ps_status":(st,detail) or None}"""
    tl=rows("training")[0]; mx={r.get("Name",""):r for r in rows("matrix")[0]}; yp={r.get("Name",""):r for r in rows("ypt")[0]}
    out={}
    with A.db() as c: ovr=[dict(r) for r in c.execute("SELECT * FROM ps_override")]
    for n in registered_names():
        pos=_pos_list((yp.get(n) or {}).get("Position",""))+_pos_list((mx.get(n) or {}).get("Position(s)",""))+[r.get("Position","") for r in tl if r.get("Name")==n]
        pos=list(dict.fromkeys(p for p in pos if p and p!="Parent"))
        tlp=[r.get("Position","") for r in tl if r.get("Name")==n]
        # Trained Leader report is authoritative: when the leader is on it, only its registered positions carry position-specific requirements
        # (Scoutbook functional roles such as Advancement Chair / Treasurer / Training Chair from the YPT export are informational).
        req={}
        for p in (tlp if tlp else pos):
            v=ps_for(p)
            if v: req.setdefault(v,[]).append(p)
        sts=[]
        for (lab,col),ps in req.items():
            tr=[r.get("Trained")=="YES" for r in tl if r.get("Name")==n and ps_for(r.get("Position",""))==(lab,col)]
            mv=L._ex((mx.get(n) or {}).get(col,"")) if col else ""
            ok=all(tr) if tr else bool(mv)
            if not ok and any(L.mbc_norm(o["name"])==L.mbc_norm(n) and ps_for(o["position"])==(lab,col) for o in ovr): ok=True
            sts.append(("current" if ok else "missing",lab))
        pst=None
        if sts: pst=("missing" if any(x[0]=="missing" for x in sts) else "current","; ".join(f"{l}: {'done' if st=='current' else 'not complete'}" for st,l in sts))
        out[n]={"positions":pos,"ps":[(", ".join(ps),lab) for (lab,_),ps in req.items()],"ps_status":pst}
    return out
def _has_ovr(n):
    with A.db() as c: return any(L.mbc_norm(o[0])==L.mbc_norm(n) for o in c.execute("SELECT name FROM ps_override"))
def req_status(name,rec,lr=None):
    """Required courses only -> {code:(status,date)}. Position-specific only when the position requires it."""
    lr=lr if lr is not None else leader_req(); e=lr.get(name)
    if e is None: return {}
    d={k:L.tstatus(rec.get(k)) for k in REQ_ALL}
    if e["ps_status"]: d["PositionSpecific"]=(e["ps_status"][0],"")
    return d
def req_counts(reg,rec):
    lr=leader_req(); c={"current":0,"expiring":0,"expired":0,"missing":0}; per={}
    for l in reg:
        st=req_status(l["name"],rec.get(l["id"],{}),lr); per[l["id"]]=st
        for k,(x,_) in st.items(): c[x]+=1
    return c,per,lr
def tracker():
    with A.db() as c:
        ls=c.execute("SELECT * FROM tleaders ORDER BY name").fetchall(); rec={}
        for r in c.execute("SELECT * FROM trecs"): rec.setdefault(r["leader_id"],{})[r["code"]]=r["val"]
    rn=registered_names(); reg=[l for l in ls if l["name"] in rn] if rn else ls
    return reg,[l for l in ls if l not in reg],rec
def followups():
    po=parent_only(); rs,meta=rows("missing")
    return [r for r in rs if r.get("Name") not in po], meta
def recharter():
    ds=[L._date(L.reg_exp(r)) for r in rows("training")[0]]
    ds=[d for d in ds if d]
    if not ds: return None,None
    d=max(set(ds),key=ds.count); return d,(dt.date.fromisoformat(d)-TODAY()).days
RANKS=["Scout","Tenderfoot","Second Class","First Class","Star","Life","Eagle"]
EAGLE_REQ=["Camping","Citizenship in the Community","Citizenship in the Nation","Citizenship in the World","Communication","Cooking","Family Life","First Aid","Personal Fitness","Personal Management"]
EAGLE_OPT=[("Emergency Preparedness","Lifesaving"),("Environmental Science","Sustainability"),("Swimming","Hiking","Cycling")]
def scouts():
    rs,meta=rows("scouts"); adv,am=rows("advancement"); out=[]
    by={}
    for a in adv: by.setdefault(a.get("BSA Member ID"),[]).append(a)
    for r in rs:
        bid=r.get("BSA Member ID",""); name=(r.get("First Name","")+" "+r.get("Last Name","")).strip()
        rank=""; mbs=set()
        for a in by.get(bid,[]):
            if a.get("Approved")!="True" and a.get("Awarded")!="True": continue
            if a.get("Advancement Type")=="Rank":
                nm=a.get("Advancement","").replace(" Rank","").replace(" Scout","") if a.get("Advancement","") not in ("Scout Rank",) else "Scout"
                if nm in RANKS and (not rank or RANKS.index(nm)>RANKS.index(rank)): rank=nm
            elif a.get("Advancement Type")=="Merit Badges": mbs.add(a.get("Advancement","").replace(" MB","").strip())
        req=sum(1 for b in EAGLE_REQ if b in mbs)+sum(1 for g in EAGLE_OPT if any(b in mbs for b in g))
        out.append({"id":bid,"name":L.yname(name),"rank":rank or "None","mbs":len(mbs),"eagle_req":req,"joined":L._date(r.get("Date Joined","")),"patrol":r.get("Patrol Name","")})
    return out,meta,am
# ---------------- ECharts helpers ----------------
EC_JS="""<script src="{B}/leaders/assets/echarts-5.5.1.min.js" defer></script><script>addEventListener('DOMContentLoaded',function(){var M=innerWidth<=700;document.querySelectorAll('.ec').forEach(function(el){var o=JSON.parse(el.getAttribute('data-o'));
o.backgroundColor='transparent';o.textStyle={color:'#cfe3f5',fontFamily:'Inter,Segoe UI,system-ui,sans-serif'};if(o.legend){o.legend.textStyle={color:'#cfe3f5'};o.legend.type='scroll'}
if(o.series)o.series.forEach(function(s){if(s.label&&s.label.formatter==='__NZ__')s.label.formatter=function(p){return p.value?p.value:''}});if(M&&o.series)o.series.forEach(function(s){if(s.type==='pie'){s.radius=['42%','68%'];s.center=['50%','46%']}});var c=echarts.init(el,null,{renderer:'svg'});c.setOption(o);addEventListener('resize',function(){c.resize()})})});</script>"""
def chart(opt,h=300): return f'<div class=ec style="height:{h}px;width:100%" data-o="{esc(json.dumps(opt))}"></div>'
STC={"current":"#10b981","expiring":"#f59e0b","expired":"#ef4444","missing":"#6b7280"}
def donut(title,data):
    return {"title":{"text":title,"left":"center","textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{"trigger":"item"},"legend":{"bottom":0},
     "series":[{"type":"pie","radius":["45%","70%"],"avoidLabelOverlap":True,"label":{"show":True,"color":"#e8f1fa","formatter":"{b}: {c}"},"data":[{"name":n,"value":v,"itemStyle":{"color":c}} for n,v,c in data]}]}
def bars(title,cats,vals,color="#38d6ff",horiz=True):
    ax={"type":"category","data":cats,"axisLabel":{"color":"#cfe3f5","fontSize":10}}; vx={"type":"value","axisLabel":{"color":"#9fb3c8"},"splitLine":{"lineStyle":{"color":"rgba(159,179,200,.15)"}}}
    return {"title":{"text":title,"textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{},"grid":{"left":8,"right":24,"top":36,"bottom":8,"containLabel":True},
     "xAxis":vx if horiz else ax,"yAxis":ax if horiz else vx,"series":[{"type":"bar","data":vals,"itemStyle":{"color":color,"borderRadius":3},"label":{"show":True,"position":"right" if horiz else "top","color":"#e8f1fa"}}]}
def stacked(title,cats,series):
    return {"title":{"text":title,"textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{"trigger":"axis"},"legend":{"bottom":0},"grid":{"left":8,"right":16,"top":36,"bottom":36,"containLabel":True},
     "xAxis":{"type":"value","axisLabel":{"color":"#9fb3c8"},"splitLine":{"lineStyle":{"color":"rgba(159,179,200,.15)"}}},"yAxis":{"type":"category","data":cats,"axisLabel":{"color":"#cfe3f5","fontSize":10}},
     "series":[{"name":n,"type":"bar","stack":"s","data":v,"itemStyle":{"color":c}} for n,v,c in series]}
def heatmap(title,xs,ys,cells):
    return {"title":{"text":title,"textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{"formatter":"__HM__"},"grid":{"left":8,"right":8,"top":36,"bottom":8,"containLabel":True},
     "xAxis":{"type":"category","data":xs,"axisLabel":{"color":"#cfe3f5","rotate":45,"fontSize":9}},"yAxis":{"type":"category","data":ys,"axisLabel":{"color":"#cfe3f5","fontSize":9}},
     "visualMap":{"type":"piecewise","show":True,"orient":"horizontal","bottom":-4,"left":"center","textStyle":{"color":"#cfe3f5"},"pieces":[{"value":-1,"label":"Not required","color":"#2a3644"},{"value":3,"label":"Current","color":"#10b981"},{"value":2,"label":"Expiring","color":"#f59e0b"},{"value":1,"label":"Expired","color":"#ef4444"},{"value":0,"label":"Missing","color":"#374151"}]},
     "series":[{"type":"heatmap","data":cells,"itemStyle":{"borderColor":"#071422","borderWidth":1}}]}
SV={"current":3,"expiring":2,"expired":1,"missing":0}
# ---------------- report builders: each returns (kpis, charts_html, tables, csv_rows, pdf_fn) ----------------
ACERT=[("SSD","Safe Swim Defense"),("SafetyAfloat","Safety Afloat"),("ClimbOn","Climb On Safely"),("TrekSafely","Trek Safely"),("RSO","Range Safety Officer"),("WFA","Wilderness First Aid"),("CPR","CPR / AED"),("IOLS","IOLS"),("WoodBadge","Wood Badge")]
ACST=[("current","Current"),("expiring","Expiring"),("expired","Expired"),("missing","Not taken")]
def rep_training():
    reg,po,rec=tracker(); codes=[c for c,_ in ACERT]; names=[n for _,n in ACERT]
    st=lambda l,c: L.tstatus(rec.get(l["id"],{}).get(c))
    counts={c:{k:0 for k,_ in ACST} for c in codes}
    for l in reg:
        for c in codes: counts[c][st(l,c)[0]]+=1
    q=lambda c: counts[c]["current"]+counts[c]["expiring"]
    kp=[("Registered leaders",len(reg),"info")]+[(f"{n}: current",q(c),"ok" if q(c) else "mute") for c,n in ACERT]
    ch=[stacked("Certification status (registered leaders)",names,[(lbl,[counts[c][k] for c in codes],STC[k]) for k,lbl in ACST])]
    def lab(l,c):
        k,d=st(l,c); t=dict(ACST)[k]
        if c in ("IOLS","WoodBadge") and k=="current": t="Completed"
        return t+(" "+d if d and k!="missing" else "")
    lr=leader_req(); head=["Leader","Position(s)"]+names; tab=[[l["name"],", ".join(lr.get(l["name"],{}).get("positions") or [l["position"] or ""])]+[lab(l,c) for c in codes] for l in reg]
    def pdf(p):
        p.kpis([(a,b,{"ok":P.OK,"warn":P.AMB,"bad":P.BAD,"mute":P.MUTE}.get(c,P.CYAN)) for a,b,c in kp[:5]])
        p.kpis([(a,b,{"ok":P.OK,"warn":P.AMB,"bad":P.BAD,"mute":P.MUTE}.get(c,P.CYAN)) for a,b,c in kp[5:]])
        p.h2("Status by certification"); p.stacked([(n,[counts[c][k] for k,_ in ACST]) for c,n in ACERT],[x for _,x in ACST],[P.OK,P.AMB,P.BAD,P.MUTE])
        p.table(head,tab,[74,66]+[44]*9,size=6.5,colors=lambda r,c: {"Expired":P.BAD,"Expiring":P.AMB,"Current":P.OK,"Completed":P.OK}.get(tab[r][c].split()[0]) if c>=2 else None)
        p.para(f"Activity and optional certifications only. These are not required for registration; they qualify a leader to supervise specific activities. Required training (SYT, Hazardous Weather, position-specific) is on the Trained Leader report; AHMR and swim classification are on Swim & Health. Parent-only adults ({len(parent_only())}) are excluded.",8,P.GRAY)
    return kp,ch,[("Activity certifications (registered leaders)",head,tab)],[head]+tab,pdf
def rep_mbc():
    area,ar=L.area_mbc()
    with A.db() as c:
        cov={}
        for r in c.execute("SELECT badge,COUNT(*) n FROM mbc GROUP BY badge"): cov[r["badge"].lower()]=r["n"]
        tcs=c.execute("SELECT l.name,l.position,group_concat(m.badge,'; ') b,COUNT(*) n FROM mbc m JOIN mleaders l ON l.id=m.leader_id GROUP BY l.id ORDER BY l.name").fetchall()
    trow=[[r["name"],r["position"] or "",r["n"],"; ".join(sorted((r["b"] or "").split("; ")))] for r in tcs]; th=["Troop counselor","Position","Badges","Merit badges"]
    byb={}
    for r in tcs:
        for b in (r["b"] or "").split("; "):
            if b.strip(): byb.setdefault(b.strip(),[]).append(r["name"])
    def _ln(n): return (n.split()[-1].lower(), n.lower())
    allh=["Badge","#","Troop counselors"]; allr=[[b,len(byb[b]),", ".join(sorted(byb[b], key=_ln))] for b in sorted(byb, key=str.lower)]
    eg=L.eagle(); rowsx=[]
    for b,g in eg:
        n=cov.get(b.lower(),0); st="OK" if n>=2 else ("Thin" if n==1 else "Gap"); rowsx.append([b,"Required" if g=="required" else "Option "+g.split()[0],n,st,len(area.get(b,[]))])
    stc={"OK":0,"Thin":0,"Gap":0}
    for r in rowsx: stc[r[3]]+=1
    ac=[r[4] for r in rowsx]
    kp=[("Eagle badges",len(rowsx),"info"),("Troop OK",stc["OK"],"ok"),("Troop Thin",stc["Thin"],"warn"),("Troop Gap",stc["Gap"],"bad"),("Area counselors (min-max)",f"{min(ac) if ac else 0}-{max(ac) if ac else 0}","info"),("Troop counselors",len(trow),"info"),("Eagle badges with 10 or fewer area counselors",sum(1 for r in rowsx if r[4]<=10),"warn")]
    sr=sorted(rowsx,key=lambda r:r[4])
    ch=[donut("Troop coverage",[("OK",stc["OK"],STC["current"]),("Thin",stc["Thin"],STC["expiring"]),("Gap",stc["Gap"],STC["expired"])]),bars("Area counselors per Eagle badge",[r[0] for r in sr],[r[4] for r in sr],"#3b82f6")]
    retained_flags={L.mbc_norm(n):f for n,(f,_) in L.mbc_retained()}
    if retained_flags:
        def mark(n): return n+(f" ({retained_flags[L.mbc_norm(n)]})" if L.mbc_norm(n) in retained_flags else "")
        trow=[[mark(r[0])]+list(r[1:]) for r in trow]
        allr=[[b,len(byb[b]),", ".join(mark(n) for n in sorted(byb[b],key=str.lower))] for b,_,_ in allr]
    head=["Badge","Eagle","Troop counselors","Troop status","Area counselors"]
    def pdf(p):
        p.kpis([(a,b,{"ok":P.OK,"warn":P.AMB,"bad":P.BAD}.get(c,P.CYAN)) for a,b,c in kp])
        y=p.y; p.donut(36,y,46,[("OK",stc["OK"],P.OK),("Thin",stc["Thin"],P.AMB),("Gap",stc["Gap"],P.BAD)],"Troop coverage"); p.y=y+124
        p.h2("Area counselors per Eagle badge"); p.hbars([(r[0],r[4],P.CYAN) for r in sr])
        p.table(head,[[str(x) for x in r] for r in rowsx],[170,80,90,80,90],colors=lambda r,c: {"Gap":P.BAD,"Thin":P.AMB,"OK":P.OK}.get(rowsx[r][3]) if c==3 else None)
        p.h2("Troop counselors by badge")
        if allr: p.table(allh,[[str(x) for x in r] for r in allr],[170,40,300])
        p.h2("Troop 456 merit badge counselors")
        if trow: p.table(th,[[str(x) for x in r] for r in trow],[110,110,40,250])
        else: p.para("No troop counselors recorded yet.",9,P.GRAY)
        ret=L.mbc_retained()
        scope=L.mbc_search_scope()
        if scope or ret:
            p.para(("Search scope: "+scope+". " if scope else "")+
                   (f"{len(ret)} earlier area counselors retained: "+"; ".join(dict.fromkeys(f for _,(f,_) in ret))+"." if ret else ""),8,P.GRAY)
        p.para("Area counselor names are listed on the MB Counselors page (names and district only). Troop counselors include the dean-approved troop list. Area sources: "+(ar["fname"] if ar else "district export not loaded")+(" + Scoutbook MBC search within 10 mi of 00000 (Oct 20, 2026, incl. a 00000 re-search)" if L.area_extra() and not L.mbc_search_scope() else ""),8,P.GRAY)
    return kp,ch,[("Eagle-required coverage",head,rowsx),("Troop counselors by badge",allh,allr),("Troop 456 merit badge counselors",th,trow)],[head]+rowsx+[[]]+[allh]+allr+[[]]+[th]+trow,pdf
def rep_missing():
    fu,meta=followups(); adl=L.adult_ids()
    with A.db() as c: done={r["k"] for r in c.execute("SELECT k FROM followup")}
    cats={}
    for r in fu: cats.setdefault(r["Category"],[0,0]); cats[r["Category"]][1 if L.followup_resolved(r, done) else 0]+=1
    cs=sorted(cats.items(),key=lambda kv:sum(kv[1]))
    kp=[("Open items",sum(v[0] for _,v in cs),"bad"),("Done",sum(v[1] for _,v in cs),"ok"),("Categories",len(cs),"info"),("Parent-only items dropped",sum(1 for r in rows("missing")[0] if r.get("Name") in parent_only()),"mute")]
    ch=[stacked("Follow-up by category",[k for k,_ in cs],[("Open",[v[0] for _,v in cs],"#ef4444"),("Done",[v[1] for _,v in cs],"#10b981")])]
    head=["Category","Name","Role/Position","Detail","Done"]
    def _done_lab(r):
        if L.fkey(r) in done: return "Yes"
        if L.followup_overridden(r): return "Yes (override, pending Scoutbook sync)"
        return ""
    tab=[[r["Category"],L.nm(r.get("Name",""),r.get("BSA ID"),adl),r.get("Role/Position",""),r.get("Detail","")[:160],_done_lab(r)] for r in fu]
    def pdf(p):
        p.kpis([(a,b,{"ok":P.OK,"bad":P.BAD,"mute":P.MUTE}.get(c,P.CYAN)) for a,b,c in kp])
        p.h2("Follow-up by category"); p.stacked([(k,v) for k,v in cs],["Open","Done"],[P.BAD,P.OK],label_w=230)
        p.table(head,tab,[120,95,80,190,55])
    return kp,ch,[("Follow-up items (registered adults and youth)",head,tab)],[head]+tab,pdf
def rep_swimhealth():
    sw,_=rows("swim"); he,_=rows("health"); adl=L.adult_ids(); po=parent_only()
    sc={"Youth":{},"Adult":{}}
    for r in sw:
        if r.get("Name") in po: continue
        k=L.swim_st(r)[0]; g=r.get("Youth/Adult") or "Youth"; sc.setdefault(g,{}); sc[g][k]=sc[g].get(k,0)+1
    hc={}
    for r in he: k=(r.get("A/B Status") or "MISSING").title(); hc[k]=hc.get(k,0)+1
    need=sum(1 for r in he if (r.get("Needs Update (missing or >12 months)") or "").upper()=="YES")
    kp=[("Youth swim current",sc.get("Youth",{}).get("current",0),"ok"),("Youth swim expired",sc.get("Youth",{}).get("expired",0),"bad"),("Youth no swim date",sc.get("Youth",{}).get("missing",0),"mute"),("Health forms need update",f"{need}/{len(he)}","bad")]
    ch=[stacked("Swim classification (parent-only adults excluded)",["Youth","Adult"],[(k.title(),[sc.get("Youth",{}).get(k,0),sc.get("Adult",{}).get(k,0)],STC[k]) for k in ("current","expiring","expired","missing")]),
        donut("Health form Part A/B (youth)",[(k,v,{"Current":STC["current"],"Expiring":STC["expiring"],"Expired":STC["expired"]}.get(k,STC["missing"])) for k,v in hc.items()])]
    head=["Name","Y/A","Swim class","Swim expires","Swim status"]
    tab=[[L.nm(r["Name"],r.get("BSA ID"),adl),r.get("Youth/Adult",""),r.get("Swim Classification",""),r.get("Swim Test Expires",""),L.swim_st(r)[1]] for r in sw if r.get("Name") not in po]
    ht=[[L.nm(r["Name"],r.get("BSA ID"),adl),r.get("Health A/B Date",""),r.get("A/B Status",""),r.get("Health C Date",""),r.get("C Status","")] for r in he]
    def pdf(p):
        p.kpis([(a,b,{"ok":P.OK,"bad":P.BAD,"mute":P.MUTE}.get(c,P.CYAN)) for a,b,c in kp])
        p.h2("Swim classification"); p.stacked([(g,[sc.get(g,{}).get(k,0) for k in ("current","expiring","expired","missing")]) for g in ("Youth","Adult")],["Current","Expiring","Expired","No date"],[P.OK,P.AMB,P.BAD,P.MUTE])
        y=p.y; p.donut(36,y,44,[(k,v,{"Current":P.OK,"Expired":P.BAD}.get(k,P.MUTE)) for k,v in hc.items()],"Health A/B"); p.y=y+118
        p.h2("Health forms"); p.table(["Name","A/B date","A/B","C date","C"],ht,[150,90,90,90,90])
        p.h2("Swim classification"); p.table(head,tab,[150,60,100,100,100])
    return kp,ch,[("Health forms",["Name","A/B date","A/B status","C date","C status"],ht),("Swim classification",head,tab)],[head]+tab,pdf
def rep_finance():
    with A.db() as c: rs=c.execute("SELECT * FROM receipts ORDER BY date").fetchall()
    tot=sum(r["cents"] for r in rs); bc={}
    for r in rs: bc[r["category"]]=bc.get(r["category"],0)+r["cents"]
    kp=[("Receipts logged",len(rs),"info"),("Total logged",L.money(tot),"ok"),("Categories",len(bc),"mute")]
    ch=[donut("Spending by category"+("" if rs else " (no data logged yet)"),[(k,round(v/100,2),"#38d6ff") for k,v in bc.items()])]
    head=["Date","Vendor","Amount","Category","Event"]; tab=[[r["date"],r["vendor"],L.money(r["cents"]),r["category"],r["event"]] for r in rs]
    def pdf(p):
        p.kpis([(a,b,P.CYAN) for a,b,_ in kp])
        if not rs: p.para("NO FINANCE DATA: no receipts have been logged in the portal yet. The Treasurer's books are the official record.",11,P.BAD)
        else: p.hbars([(k,round(v/100),P.CYAN) for k,v in bc.items()],unit=" $"); p.table(head,tab,[70,150,80,120,120])
    return kp,ch,[("Receipt register",head,tab)],[head]+tab,pdf
# ---------------- Committee Snapshot: consolidated executive summary ----------------
POS_REQ=[("Chartered Organization Rep.","Required",("chartered organization rep",)),("Committee Chair","Required",("committee chair",)),("Scoutmaster","Required",("scoutmaster",)),
 ("Committee members (2 minimum: Committee Member or New Member Coordinator)","Required",("committee member","new member coordinator")),("Executive Officer (chartered org head)","Required",("executive officer",))]
POS_REC=[("Assistant Scoutmaster(s)","Program",("assistant scoutmaster",)),("New-Scout patrol ASM / Troop Guide adult","Program",("new scout",)),("Venturing / Older Scout Advisor","Optional",("venturing","older scout")),
 ("Unit Treasurer","Committee",("treasurer",)),("Unit Secretary","Committee",("secretary",)),("Unit Advancement Chair","Committee",("advancement chair",)),("Outdoor / Activities Coordinator","Committee",("outdoor","activit")),
 ("New Member Coordinator","Committee",("new member coordinator",)),("Unit Training Chair","Committee",("training chair",)),("Equipment Coordinator","Committee",("equipment",)),
 ("Fundraising Chair","Committee",("fundrais",)),("Religious Emblems Coordinator / Chaplain","Committee",("religious","chaplain")),("Friends of Scouting","Committee",("friends of scouting",)),
 ("Unit Scouting Ambassador / Life-to-Eagle Coordinator","Committee",("ambassador","life-to-eagle","life to eagle","eagle coach"))]
def position_coverage():
    rs,meta=rows("leaders"); ad=[r for r in rs if r.get("Role Group")=="Adult"]; yo=[r for r in rs if r.get("Role Group")=="Youth"]
    def who(keys,exclude=()):
        return sorted({r["Name"] for r in ad if any(r.get("Position","").lower().startswith(k) or (k in r.get("Position","").lower() and len(k)>8) for k in keys) and not any(r.get("Position","").lower().startswith(x) for x in exclude)})
    out=[]
    for lab,kind,keys in POS_REQ+POS_REC:
        ex=("assistant scoutmaster",) if keys==("scoutmaster",) else ()
        w=who(keys,ex); need=2 if lab.startswith("Committee members") else 1
        st="Filled" if len(w)>=need else ("Short" if w else "Vacant")
        out.append([lab,"Required" if kind=="Required" else ("Optional" if kind=="Optional" else "Recommended"),st,", ".join(w) or "-"])
    with A.db() as c: mbn=sorted({r[0] for r in c.execute("SELECT l.name FROM mbc m JOIN mleaders l ON l.id=m.leader_id")})
    out.append(["Merit Badge Counselors (troop)","Recommended","Filled" if mbn else "Vacant",", ".join(mbn) or "-"])
    spl=[r for r in yo if r.get("Position","").lower().startswith("senior patrol leader")]
    out.append(["Senior Patrol Leader (youth)","Required for program","Filled" if spl else "Missing in Scoutbook",", ".join(L.yname(r["Name"]) for r in spl) or "-"])
    return out,meta

def _org_who(ad, keys, exclude=()):
    return sorted({r["Name"] for r in ad if any(r.get("Position","").lower().startswith(k) or (k in r.get("Position","").lower() and len(k)>8) for k in keys) and not any(r.get("Position","").lower().startswith(x) for x in exclude)})
def _org_box(label, kind, names, youth=False):
    names=[n for n in (names or []) if n and n!="-"]
    return {"label":label,"kind":kind,"names":names,"vacant":not names,"who":", ".join(names) if names else "Vacant","youth":youth}
def org_chart_data():
    """XO -> COR, then Program and Committee charts, from the same leaders/MBC data as Position coverage."""
    rs,meta=rows("leaders"); ad=[r for r in rs if r.get("Role Group")=="Adult"]; yo=[r for r in rs if r.get("Role Group")=="Youth"]
    def who(keys, exclude=()): return _org_who(ad, keys, exclude)
    xo=_org_box("Executive Officer (XO)","Required", who(("executive officer",)))
    cor=_org_box("Chartered Organization Rep.","Required", who(("chartered organization re",)))
    sm=_org_box("Scoutmaster","Required", who(("scoutmaster",), ("assistant scoutmaster",)))
    asms=who(("assistant scoutmaster",))
    asm_boxes=[_org_box("Assistant Scoutmaster","Program",[n]) for n in asms] or [_org_box("Assistant Scoutmaster","Program",[])]
    news=_org_box("New-Scout patrol ASM / Troop Guide adult","Program", who(("new scout","troop guide")))
    vent=_org_box("Venturing / Older Scout Advisor","Optional", who(("venturing","older scout")))
    with A.db() as c: mbn=sorted({r[0] for r in c.execute("SELECT l.name FROM mbc m JOIN mleaders l ON l.id=m.leader_id")})
    mbc=_org_box("Merit Badge Counselors (troop)","Recommended", mbn)
    spl=_org_box("Senior Patrol Leader (youth)","Required for program",[L.yname(r["Name"]) for r in yo if r.get("Position","").lower().startswith("senior patrol leader")], youth=True)
    program={"title":"Program","head":sm,"roles":asm_boxes+[news,vent,mbc,spl]}
    cc=_org_box("Committee Chair","Required", who(("committee chair",)))
    comm=[
        ("Committee Member","Required",("committee member",)),
        ("Unit Treasurer","Recommended",("treasurer",)),
        ("Unit Secretary","Recommended",("secretary",)),
        ("Unit Advancement Chair","Recommended",("advancement chair",)),
        ("New Member Coordinator","Recommended",("new member coordinator",)),
        ("Unit Training Chair","Recommended",("training chair",)),
        ("Outdoor / Activities Coordinator","Recommended",("outdoor","activit")),
        ("Equipment Coordinator","Recommended",("equipment",)),
        ("Fundraising Chair","Recommended",("fundrais",)),
        ("Religious Emblems Coordinator / Chaplain","Recommended",("religious","chaplain")),
        ("Friends of Scouting","Recommended",("friends of scouting",)),
        ("Unit Scouting Ambassador / Life-to-Eagle Coordinator","Recommended",("ambassador","life-to-eagle","life to eagle","eagle coach")),
    ]
    committee={"title":"Committee","head":cc,"roles":[_org_box(lab,kind,who(keys)) for lab,kind,keys in comm]}
    return {"xo":xo,"cor":cor,"program":program,"committee":committee,"meta":meta}
def _org_box_html(b):
    kind=b["kind"]
    kcls="req" if kind=="Required" or kind.startswith("Required") else ("opt" if kind=="Optional" else "rec")
    cls="ob " + ("vacant" if b["vacant"] else "filled") + " k-"+kcls
    return '<div class="%s"><span class="ob-role">%s</span><span class="ob-who">%s</span><span class="ob-tag">%s</span></div>' % (cls, esc(b["label"]), esc(b["who"]), esc("Vacant" if b["vacant"] else kind))
def org_html():
    d=org_chart_data()
    def col(ch):
        boxes=_org_box_html(ch["head"])+"".join(_org_box_html(b) for b in ch["roles"])
        return '<div class="orgcol"><h4>%s</h4><div class="orgstack">%s</div></div>' % (esc(ch["title"]), boxes)
    return (
        "<h3>Troop organization</h3>"
        "<p class=meta>Built from the current Who's Who (Scoutbook positions) and the troop merit badge counselor list. Required roles have a gold bar; recommended and program roles have a quieter edge. Vacant roles are outlined in dashed red.</p>"
        '<div class="orgwrap"><div class="orgtop">'
        + _org_box_html(d["xo"]) + '<div class="orgv" aria-hidden="true"></div>'
        + _org_box_html(d["cor"]) + '<div class="orgv orgv-split" aria-hidden="true"></div></div>'
        '<div class="orgsplit">'+col(d["program"])+col(d["committee"])+"</div></div>"
    )
def org_pdf(p):
    """Draw XO -> COR and the Program / Committee charts on the Snapshot PDF."""
    d=org_chart_data()
    RED,GOLD,NAVY,GRAY,LIGHT,BAD=P.RED,P.GOLD,P.NAVY,P.GRAY,(246,248,251),(205,50,50)
    MUTE=(150,158,170); PALE=(255,246,246); LINE=(190,198,208)
    def barcol(b):
        if b["vacant"]: return BAD
        if b["kind"]=="Required" or b["kind"].startswith("Required"): return GOLD
        return MUTE
    def measures(b,bw):
        role=p.wrap(b["label"],7,bw-14,True)
        who=p.wrap(b["who"],7.5,bw-14, not b["vacant"])
        return 8+len(role)*9+len(who)*10+6, role, who
    def draw_box(x,y,bw,b):
        h,role,who=measures(b,bw)
        if b["vacant"]:
            p.rect(x,y,bw,h,PALE)
            p._o("[4 3] 0 d %s RG 1.15 w %.2f %.2f %.2f %.2f re S [] 0 d" % (P._c(BAD), x, p.H-y-h, bw, h))
        else:
            p.rect(x,y,bw,h,LIGHT,(210,216,224),.6)
            p.rect(x,y,4,h,barcol(b))
        yy=y+11
        for ln in role:
            p.text(x+10,yy,ln,7,True,NAVY); yy+=9
        for ln in who:
            p.text(x+10,yy,ln,7.5, not b["vacant"], BAD if b["vacant"] else NAVY); yy+=10
        return h
    def col_h(ch,bw):
        h=14
        h+=measures(ch["head"],bw)[0]+6
        for b in ch["roles"]: h+=measures(b,bw)[0]+5
        return h
    W=p.W; mid=W/2.0; top_w=240; col_w=255
    left_x=36; right_x=W-36-col_w
    top_block=90
    body_h=max(col_h(d["program"],col_w), col_h(d["committee"],col_w))+36
    p.ensure(top_block+min(body_h, 200))
    p.h2("Troop organization")
    p.para("Built from the current Who's Who (Scoutbook positions) and the troop merit badge counselor list. Gold bar = required; grey bar = recommended or program. Dashed red outline = vacant.",7.5,(110,110,110))
    # If the two columns will not fit under the top boxes, start the charts on a fresh page.
    if p.y+top_block+body_h>p.H-50:
        p.new_page(); p.h2("Troop organization")
    x0=(W-top_w)/2.0; y=p.y
    h1=draw_box(x0,y,top_w,d["xo"])
    p.line(mid,y+h1,mid,y+h1+8,LINE,.8)
    h2=draw_box(x0,y+h1+8,top_w,d["cor"])
    fork=y+h1+8+h2
    p.line(mid,fork,mid,fork+8,LINE,.8)
    p.line(left_x+col_w/2.0,fork+8,right_x+col_w/2.0,fork+8,LINE,.8)
    p.line(left_x+col_w/2.0,fork+8,left_x+col_w/2.0,fork+18,LINE,.8)
    p.line(right_x+col_w/2.0,fork+8,right_x+col_w/2.0,fork+18,LINE,.8)
    p.text(left_x+col_w/2.0,fork+28,"Program",9,True,NAVY,align="c")
    p.text(right_x+col_w/2.0,fork+28,"Committee",9,True,NAVY,align="c")
    def draw_col(x,y,ch):
        y+=draw_box(x,y,col_w,ch["head"])+5
        for b in ch["roles"]:
            y+=draw_box(x,y,col_w,b)+5
        return y
    y0=fork+36
    yp=draw_col(left_x,y0,d["program"])
    yc=draw_col(right_x,y0,d["committee"])
    p.y=max(yp,yc)+8

def activity_status():
    rs,meta=rows("activity")
    if not meta: return None
    t456=[r for r in rs if r.get("Unit","").startswith("Troop 0456")]
    def d(x):
        try: return dt.datetime.strptime(x[:10],"%m/%d/%Y").date()
        except Exception: return None
    out={}
    for lt,key in (("Camping Log","Camping nights"),("Hiking Log","Hiking miles"),("Service Log","Service hours")):
        xs=[r for r in t456 if r.get("Log Type")==lt]; ds=[d(r.get("Start Date","")) for r in xs]; ds=[x for x in ds if x]
        last=max(ds) if ds else None; ev90=len({(r.get("Name"),r.get("Start Date","")[:10]) for r in xs if d(r.get("Start Date","")) and d(r.get("Start Date",""))>=TODAY()-dt.timedelta(days=90)})
        out[key]={"last":last,"days":(TODAY()-last).days if last else None,"events90":ev90}
    with A.db() as c: cps=c.execute("SELECT title,start FROM events WHERE substr(start,1,10) BETWEEN ? AND ? AND (lower(title) LIKE '%camp%' OR lower(title) LIKE '%camporee%' OR lower(title) LIKE '%overnight%')",((TODAY()-dt.timedelta(days=90)).isoformat(),TODAY().isoformat())).fetchall()
    cd={d(r.get("Start Date","")) for r in t456 if r.get("Log Type")=="Camping Log"}
    unl=[(e["start"][:10],e["title"]) for e in cps if not any(x and abs((x-dt.date.fromisoformat(e["start"][:10])).days)<=3 for x in cd)]
    return out,unl,meta
def exec_summary():
    tiles=[]; att=[]
    reg,_,rec=tracker(); rc,per,lr=req_counts(reg,rec)
    by={"SYT":[0,0],"HazWx":[0,0],"PositionSpecific":[0,0]}
    for st in per.values():
        for k,(x,_) in st.items():
            if x=="expired": by[k][0]+=1
            elif x=="missing": by[k][1]+=1
    gaps=rc["expired"]+rc["missing"]
    tiles.append(("Required training gaps",gaps,"bad" if by["SYT"][0] else ("warn" if gaps else "ok"),f'SYT {by["SYT"][0]} expired / {by["SYT"][1]} missing; Hazardous Weather {by["HazWx"][0]} expired / {by["HazWx"][1]} missing; position {by["PositionSpecific"][1]} incomplete',"trained"))
    if by["SYT"][0]: att.append((f'{by["SYT"][0]} registered leader(s) with expired Safeguarding Youth Training',by["SYT"][0],"Trained Leader","trained"))
    if sum(by["HazWx"]): att.append((f'Hazardous Weather: {by["HazWx"][0]} expired, {by["HazWx"][1]} missing',sum(by["HazWx"]),"Trained Leader","trained"))
    if by["PositionSpecific"][1]: att.append((f'Position-specific training incomplete',by["PositionSpecific"][1],"Trained Leader","trained"))
    sw,swm=rows("swim"); po=parent_only()
    if swm:
        sc={}
        for r in sw:
            if r.get("Name") in po: continue
            k=L.swim_st(r)[0]; sc[k]=sc.get(k,0)+1
        n=sc.get("expired",0)+sc.get("missing",0)
        tiles.append(("Swim tests missing / expired",n,"bad" if sc.get("expired",0) else ("warn" if n else "ok"),f'{sc.get("expired",0)} expired, {sc.get("missing",0)} no swim date, {sc.get("current",0)} current',"swimhealth"))
        if n: att.append((f'Swim classification: {sc.get("expired",0)} expired, {sc.get("missing",0)} never tested',n,"Swim & Health","swimhealth"))
    else: tiles.append(("Swim tests missing / expired","No data","mute","Swim export not uploaded","swimhealth"))
    he,hem=rows("health")
    if hem:
        ab=sum(1 for r in he if (r.get("A/B Status") or "MISSING").upper()!="CURRENT"); cc=sum(1 for r in he if (r.get("C Status") or "MISSING").upper()!="CURRENT")
        tiles.append(("Health forms not current",f"{ab} A/B · {cc} C","bad" if ab or cc else "ok",f"of {len(he)} people on the health export (Part A/B and Part C)","swimhealth"))
        if ab or cc: att.append((f'Health forms: Part A/B not current for {ab}, Part C not current for {cc}',max(ab,cc),"Swim & Health","swimhealth"))
    else: tiles.append(("Health forms not current","No data","mute","Health export not uploaded","swimhealth"))
    mk=rep_mbc(); rowsx=mk[2][0][2]; gap=[r[0] for r in rowsx if r[2]==0]
    tiles.append(("Eagle MB with no troop counselor",len(gap),"warn" if gap else "ok",", ".join(gap) or "All covered","mbc"))
    if gap: att.append(("Eagle-required merit badges with no troop counselor: "+", ".join(gap),len(gap),"MBC Coverage","mbc"))
    fu,fm=followups()
    with A.db() as c: done={r["k"] for r in c.execute("SELECT k FROM followup")}; sp=c.execute("SELECT COALESCE(SUM(cents),0),COUNT(*) FROM receipts WHERE substr(date,1,4)=?",(str(TODAY().year),)).fetchone()
    op=sum(1 for r in fu if not L.followup_resolved(r, done))
    tiles.append(("Missing-data items open",op if fm else "No data","warn" if op else ("ok" if fm else "mute"),f"{len(fu)} total, {len(fu)-op} done","missing"))
    if op: att.append((f"Scoutbook missing-data follow-ups open",op,"Missing Data","missing"))
    tiles.append(("Finance (receipts "+str(TODAY().year)+")",L.money(sp[0]) if sp[1] else "No data","ok" if sp[1] else "mute",f"{sp[1]} receipt(s) logged in the portal" if sp[1] else "No receipts logged in the portal; Treasurer's books are the record","finance"))
    rd,rdays=recharter()
    tiles.append(("Recharter countdown",f"{rdays} days" if rd else "No data","bad" if rd and rdays<=30 else ("warn" if rd and rdays<=90 else ("ok" if rd else "mute")),f"Unit charter (recharter) date {rd}" if rd else "Trained Leader export not uploaded","snapshot"))
    if rd and rdays<=90: att.append((f"Recharter due {rd} ({rdays} days)",rdays,"Recruiting & recharter","snapshot"))
    try:
        ps_=lapse_people(lapse_rows()); due=sorted((x for x in ps_.values() if x["days"]<=60),key=lambda x:(x["exp"],x["name"]))
        if ps_:
            nm_=", ".join(x["name"]+(" (expired)" if x["days"]<0 else " "+dt.date.fromisoformat(x["exp"]).strftime("%m/%d")) for x in due)
            tiles.append(("Registrations expiring in next 60 days",len(due),"bad" if any(x["days"]<=30 for x in due) else ("warn" if due else "ok"),nm_ if due else "No adult registrations expire in the next 60 days","lapses"))
            if due: att.append(("Adult registrations expired or expiring in the next 60 days: "+nm_,len(due),"Registration Lapses","lapses"))
    except Exception: pass
    try:
        ys_=youth_lapse_rows(); ydue=sorted((x for x in ys_ if x["days"] is not None and x["days"]<=60 and x["st"] not in YOUTH_SKIP_DUE),key=lambda x:(x["exp"],x["name"]))
        if ys_:
            ynm_=", ".join(x["name"]+(" (expired)" if x["days"]<0 else " "+dt.date.fromisoformat(x["exp"]).strftime("%m/%d")) for x in ydue)
            tiles.append(("Scouts expiring in next 60 days",len(ydue),"bad" if any(x["days"]<=30 for x in ydue) else ("warn" if ydue else "ok"),ynm_ if ydue else "No Scout registrations expire in the next 60 days","lapses"))
            if ydue: att.append(("Scout registrations expired or expiring in the next 60 days: "+ynm_,len(ydue),"Registration Lapses","lapses"))
        else:
            tiles.append(("Scouts expiring in next 60 days","No data","mute","Youth registration roster not uploaded","lapses"))
    except Exception: pass
    a=activity_status()
    if a:
        out,unl,_=a
        for key,v in out.items():
            if v["last"] is None: tiles.append((key+" logged","No data","mute","No Troop 456 entries in the activity log export","activity")); continue
            st="bad" if v["days"]>90 else ("warn" if v["days"]>60 else "ok")
            tiles.append((key+": last logged",v["last"].strftime("%m/%d/%Y"),st,f'{v["days"]} days ago; {v["events90"]} entries in the last 90 days (Troop 456 only)',"activity"))
            if st!="ok": att.append((f'{key} not logged in {v["days"]} days (last {v["last"].strftime("%m/%d/%Y")})',v["days"],"Annual Activity Report","activity"))
        if unl: att.append(("Campouts on the calendar with no camping nights logged: "+"; ".join(f"{t} ({d})" for d,t in unl),len(unl),"Annual Activity Report","activity"))
    else: tiles.append(("Camping / hiking / service logs","No data","mute","Activity log export not uploaded","activity"))
    pc,_=position_coverage(); vac=[r for r in pc if r[2]!="Filled"]; rv=[r for r in vac if r[1].startswith("Required")]
    tiles.append(("Required positions",f"{sum(1 for r in pc if r[1]=='Required' and r[2]=='Filled')}/{sum(1 for r in pc if r[1]=='Required')} filled","bad" if any(r[1]=="Required" for r in rv) else "ok","Recharter minimum: COR, Committee Chair, Scoutmaster, 2 committee members, Executive Officer","snapshot"))
    tiles.append(("Recommended roles vacant",sum(1 for r in vac if r[1]=="Recommended"),"warn" if any(r[1]=="Recommended" for r in vac) else "ok",", ".join(r[0] for r in vac if r[1]=="Recommended")[:160] or "None","snapshot"))
    for r in rv: att.append((f"{r[0]}: {r[2]}",1,"Position coverage (Who's Who)","whoswho"))
    if any(r[1]=="Recommended" for r in vac): att.append(("Recommended committee/program roles vacant: "+", ".join(r[0] for r in vac if r[1]=="Recommended"),sum(1 for r in vac if r[1]=="Recommended"),"Position coverage (Who's Who)","whoswho"))
    return tiles,att,pc
SUMCSS="""<style>.xs{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:10px;margin:10px 0 14px}
.lpmain .xt{position:relative;display:block;text-decoration:none;color:#fff;border-radius:12px;padding:10px 26px 10px 14px;background:rgba(10,18,32,.9)!important;-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.1);border-left:6px solid var(--s,#94a3b8);box-shadow:0 6px 18px rgba(0,0,0,.4)}
.lpmain .xt::after{content:"";position:absolute;right:10px;top:12px;width:9px;height:9px;border-radius:50%;background:var(--s,#94a3b8);box-shadow:0 0 8px var(--s,#94a3b8)}
.lpmain .xt[data-s=ok]{--s:#34d399}.lpmain .xt[data-s=warn]{--s:#fbbf24}.lpmain .xt[data-s=bad]{--s:#f87171}.lpmain .xt[data-s=mute]{--s:#94a3b8}
.lpmain .xt b{display:block;font-size:1.35em;color:#fff}.lpmain .xt span{display:block;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;color:#e8f1fa}.lpmain .xt small{display:block;font-size:12.5px;color:#d6dee8;margin-top:4px;line-height:1.35}
.lpmain .xt:hover{border-color:rgba(56,214,255,.6)}
.na li{margin:4px 0;color:#e8f1fa}.na .cnt{display:inline-block;min-width:28px;text-align:center;border-radius:8px;background:#b91c1c;color:#fff;font-weight:bold;margin-right:6px;padding:0 6px}@media(max-width:520px){.xs{grid-template-columns:1fr 1fr}.lpmain .xt b{font-size:1.1em}}
.orgwrap{margin:8px 0 18px}
.orgtop{display:flex;flex-direction:column;align-items:center}.orgtop .ob{min-width:340px;max-width:440px;width:100%}
.orgv{width:2px;height:16px;background:rgba(255,210,0,.55);margin:0 auto}
.orgv-split{height:20px}
.orgsplit{display:grid;grid-template-columns:1fr 1fr;gap:22px;position:relative}
.orgsplit::before{content:"";position:absolute;top:-20px;left:25%;right:25%;height:2px;background:rgba(255,210,0,.55)}
.orgcol{background:rgba(10,18,32,.55);border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:12px 12px 14px;min-width:0}
.orgcol h4{margin:0 0 10px;text-align:center;color:#ffd200;font-size:13px;letter-spacing:.08em;text-transform:uppercase}
.orgstack{display:flex;flex-direction:column;align-items:stretch;gap:8px}
.ob{position:relative;border-radius:10px;padding:8px 86px 8px 14px;background:rgba(7,20,34,.88);border:1px solid rgba(255,255,255,.12);color:#e8f1fa}
.ob .ob-role{display:block;font-size:11px;font-weight:700;letter-spacing:.03em;text-transform:uppercase;color:#9fb3c8}
.ob .ob-who{display:block;font-size:14px;font-weight:700;color:#fff;margin-top:2px;line-height:1.3}
.ob .ob-tag{position:absolute;top:7px;right:8px;font-size:10px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#9fb3c8}
.ob.filled.k-req{border-left:5px solid #ffd200}
.ob.filled.k-rec,.ob.filled.k-opt{border-left:5px solid rgba(159,179,200,.7)}
.ob.vacant{background:rgba(80,10,16,.35);border:2px dashed #f87171;border-left:2px dashed #f87171}
.ob.vacant .ob-who{color:#f87171;font-style:italic;font-weight:800}
.ob.vacant .ob-tag{color:#f87171}
@media(max-width:800px){.orgsplit{grid-template-columns:1fr}.orgsplit::before{display:none}}
@media print{
  .orgwrap,.orgcol{background:#fff!important;color:#111;border-color:#ccc}
  .orgcol h4{color:#7a0000}
  .ob{background:#fff!important;color:#111;border-color:#ccc;break-inside:avoid}
  .ob .ob-role{color:#555}.ob .ob-who{color:#111}
  .ob.filled.k-req{border-left-color:#c8102e}
  .ob.vacant{border:2px dashed #c8102e;background:#fff5f5!important}
  .ob.vacant .ob-who,.ob.vacant .ob-tag{color:#c8102e}
  .orgv,.orgsplit::before{background:#c8102e}
}
</style>"""
def exec_html(B):
    tiles,att,pc=exec_summary()
    t="".join(f'<a class="xt" data-s="{k}" href="{B}/leaders/{"reports/"+l if l!="whoswho" else l}"><span>{esc(a)}</span><b>{esc(v)}</b><small>{esc(d)}</small></a>' for a,v,k,d,l in tiles)
    na="".join(f'<li><span class=cnt>{esc(n)}</span>{esc(x)} <span class=meta>· <a href="{B}/leaders/{"reports/"+l if l!="whoswho" else l}">{esc(r)}</a></span></li>' for x,n,r,l in att) or "<li>Nothing needs attention.</li>"
    pr="".join(f'<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{L.pill({"Filled":"current","Short":"expiring"}.get(c,"expired"),c)}</td><td style="white-space:normal">{esc(d)}</td></tr>' for a,b,c,d in pc)
    return SUMCSS+f'<h3>Executive summary</h3><p class=meta>Consolidated from every report. Green = OK, amber = needs work, red = urgent, grey = no data source. Tap a tile for the detailed report.</p><div class=xs>{t}</div><h3>Needs attention ({len(att)})</h3><div class=box><ul class=na>{na}</ul></div>'+org_html()+f'<h3>Position coverage</h3><div class="box tw"><table class=lt><thead><tr><th>Role</th><th>Type</th><th>Status</th><th>Who</th></tr></thead>{pr}</table></div><p class=meta>Recharter minimum per Scouting America: Executive Officer, Chartered Organization Rep., Committee Chair, Scoutmaster and two committee members (Committee Member or New Member Coordinator). Positions are as they appear in Scoutbook.</p>'
def exec_pdf(p):
    tiles,att,pc=exec_summary(); col={"ok":P.OK,"warn":P.AMB,"bad":P.BAD,"mute":P.MUTE}
    p.para("Data as of — "+sources("snapshot")[1]+". Sources older than 7 days are marked stale.",7.5,(110,110,110))
    for i in range(0,len(tiles),4): p.kpis([(a,v,col.get(k,P.CYAN)) for a,v,k,_,_ in tiles[i:i+4]])
    p.h2("Needs attention")
    p.table(["#","Item","Source report"],[[str(n),x,r] for x,n,r,_ in att] or [["","Nothing needs attention",""]],[40,360,140],size=7.5,colors=lambda r,c: P.BAD if c==0 else None)
    org_pdf(p)
    p.h2("Position coverage")
    p.table(["Role","Type","Status","Who"],pc,[190,85,85,180],size=7.5,colors=lambda r,c: ({"Filled":P.OK,"Short":P.AMB}.get(pc[r][2],P.BAD) if c==2 else None))
    p.para("Recharter minimum per Scouting America: Executive Officer, Chartered Organization Rep., Committee Chair, Scoutmaster and two committee members (Committee Member or New Member Coordinator). Activity staleness: amber over 60 days, red over 90 days since the last Troop 456 entry.",7.5,(110,110,110))
    p.new_page()
def rep_snapshot():
    yc,_=ypt_counts(); yes,no=position_trained(); fu,_=followups(); rd,rdays=recharter(); sc,_,_=scouts()
    with A.db() as c:
        done={r["k"] for r in c.execute("SELECT k FROM followup")}
        ev=c.execute("SELECT title,start FROM events WHERE substr(start,1,10)>=? ORDER BY start LIMIT 5",(TODAY().isoformat(),)).fetchall()
    mk=rep_mbc()[0]; gap=mk[3][1]
    rk={}
    for s in sc: rk[s["rank"]]=rk.get(s["rank"],0)+1
    reg=yc["current"]+yc["expiring"]+yc["expired"]+yc["missing"]
    _r,_,_rec=tracker(); rc,_,_=req_counts(_r,_rec)
    kp=[("Registered leaders",len(_r),"info"),("Required training current",f"{rc['current']}/{sum(rc.values())}","ok"),("YPT current",f"{yc['current']}/{reg}","ok"),("YPT expired",yc["expired"],"bad"),("Position-trained",f"{len(yes)}/{len(yes|no)}","info"),("Scouts on roster",len(sc),"info"),("Follow-up open",sum(1 for r in fu if not L.followup_resolved(r, done)),"bad"),("Eagle MB gaps (troop)",gap,"bad"),("Recharter (days)",rdays if rdays is not None else "n/a","warn")]
    order=["None"]+RANKS
    ch=[donut("YPT",[("Current",yc["current"],STC["current"]),("Expiring",yc["expiring"],STC["expiring"]),("Expired",yc["expired"],STC["expired"])]),bars("Scouts by rank",[r for r in order if r in rk],[rk[r] for r in order if r in rk],"#38d6ff",False)]
    evt=[[e["start"][:10],e["title"]] for e in ev]
    def pdf(p):
        exec_pdf(p); p.h2("Troop snapshot")
        p.kpis([(a,b,{"ok":P.OK,"bad":P.BAD,"warn":P.AMB}.get(c,P.CYAN)) for a,b,c in kp[:5]]); p.kpis([(a,b,{"ok":P.OK,"bad":P.BAD,"warn":P.AMB}.get(c,P.CYAN)) for a,b,c in kp[5:]])
        y=p.y; p.donut(36,y,42,[("Current",yc["current"],P.OK),("Expiring",yc["expiring"],P.AMB),("Expired",yc["expired"],P.BAD)],"YPT (registered adults)")
        p.y=y; xs=330; mx=max(rk.values() or [1])
        for i,r in enumerate([r for r in order if r in rk]):
            h=70*rk[r]/mx; p.rect(xs+i*34,y+80-h,22,h,P.CYAN); p.text(xs+i*34+11,y+76-h,str(rk[r]),7,True,P.NAVY,align="c"); p.text(xs+i*34+11,y+90,r[:8],6,False,P.GRAY,align="c")
        p.text(xs,y+104,"SCOUTS BY RANK",7,True,P.GRAY); p.y=y+118
        p.h2("Next events"); p.table(["Date","Event"],evt or [["-","No upcoming events"]],[90,450])
        p.para(f"Unit charter (recharter) date: {rd or 'n/a'}. Parent-only adults are excluded from compliance counts.",8,P.GRAY)
    return kp,ch,[("Next events",["Date","Event"],evt)],[["Metric","Value"]]+[[a,str(b)] for a,b,_ in kp],pdf
SRCK={"activity":["activity","scouts","advancement"],"snapshot":["ypt","training","matrix","missing","scouts","advancement","swim","health","leaders","activity","youthreg","adultreg","mbcarea"],"trained":["training","ypt"],"lapses":["training","youthreg","adultreg"],"training":["ypt","matrix","training"],"mbc":["mbcarea"],"missing":["missing"],"swimhealth":["swim","health"],"finance":[]}

SRC_GROUPS=[
    ("Trained Leader/YPT",("training","ypt")),
    ("Positions (Who's Who)",("leaders",)),
    ("Course matrix",("matrix",)),
    ("Youth positions screen",("roster",)),
    ("Advancement/activity",("advancement","activity")),
    ("Scout roster",("scouts",)),
    ("Registration expirations (Roster Report)",("youthreg","adultreg")),
    ("Swim",("swim",)),
    ("Health forms",("health",)),
    ("Missing-data follow-up",("missing",)),
    ("Area MBC list",("mbcarea",)),
]
# Derived datasets: the missing-data list is rebuilt from fresh exports, but its health-form and course items
# still come from these inputs. If one of them is stale, the group is flagged "partly stale".
SRC_DEPENDS={"missing":("health","matrix")}
def _data_date(m):
    """Data date of an upload: the YYYYMMDD in the file name when present (export date), else the upload time."""
    import re as _re
    up=L._et(m["uploaded"]).date()
    g=_re.search(r"(20\d{6})",m["fname"] or "")
    if g:
        try:
            d=dt.datetime.strptime(g.group(1),"%Y%m%d").date()
            return min(d,up)
        except ValueError: pass
    return up
def _fmt_d(d): return d.strftime("%b %d, %Y").replace(" 0"," ")
STALE_DAYS=7
def source_freshness(kinds=None):
    """Grouped as-of dates for Scoutbook uploads. kinds=None means every loaded group."""
    out=[]
    for lab,ks in SRC_GROUPS:
        use=[k for k in ks if kinds is None or k in kinds]
        if not use: continue
        metas=[]
        for k in use:
            _,m=L.sbrows(k)
            if m: metas.append(m)
        if not metas: continue
        d=min(_data_date(m) for m in metas)  # oldest member of the group, so a stale file is never hidden by a fresh one
        part={"label":lab,"date":_fmt_d(d),"iso":d.isoformat(),"stale":(TODAY()-d).days>STALE_DAYS,"days":(TODAY()-d).days,"files":[m["fname"] for m in metas],"partial":""}
        deps=[]
        for k in use:
            for dk in SRC_DEPENDS.get(k,()):
                _,dm=L.sbrows(dk)
                if dm:
                    dd=_data_date(dm)
                    if (TODAY()-dd).days>STALE_DAYS: deps.append((dk,dd))
        if deps and not part["stale"]:
            lab2={"health":"health-form","matrix":"course"}
            part["partial"]=" and ".join(lab2.get(k,k) for k,_ in deps)+" items from "+_fmt_d(min(d for _,d in deps))
        out.append(part)
    return out
def sources(k):
    """Return (source file list, as-of line with per-group dates and stale flags)."""
    if k=="finance": return "portal receipt register (leader-entered)", TODAY().strftime("%B %d, %Y")
    kinds=SRCK.get(k,[]); parts=source_freshness(kinds)
    fs=[]
    for kind in kinds:
        _,m=L.sbrows(kind)
        if m: fs.append(m["fname"])
    if not parts: return ("no Scoutbook data uploaded","n/a")
    asof=" · ".join(p["label"]+": "+p["date"]+(" (stale)" if p["stale"] else (" (partly stale: "+p["partial"]+")" if p.get("partial") else "")) for p in parts)
    return (("Scoutbook / my.scouting exports: "+", ".join(fs)) if fs else "no Scoutbook data uploaded"), asof
def sources_html(k):
    sty='<style>.asof-banner{margin:8px 0 10px;line-height:1.55}.asof-banner .stale{display:inline-block;margin-left:4px;padding:0 6px;border-radius:6px;background:#92400e;color:#fde68a;font-weight:700;font-size:10px;letter-spacing:.04em;text-transform:uppercase;vertical-align:1px}@media print{.asof-banner .stale{border:1px solid #92400e;background:#fff7ed;color:#92400e}}</style>'
    if k=="finance":
        return sty+f'<p class="asof asof-banner">Data as of {esc(TODAY().strftime("%B %d, %Y"))} · portal receipt register (leader-entered)</p>'
    parts=source_freshness(SRCK.get(k,[]))
    if not parts: return sty+'<p class=asof>No Scoutbook data uploaded yet.</p>'
    bits=[]; stale_n=0
    for p in parts:
        if p["stale"]:
            stale_n+=1
            bits.append(esc(p["label"]+": "+p["date"])+' <span class="stale" title="Export more than 7 days old">stale</span>')
        elif p.get("partial"):
            stale_n+=1
            bits.append(esc(p["label"]+": "+p["date"])+' <span class="stale" title="Rebuilt from fresh exports, but some inputs are older than 7 days">partly stale</span> <span class=meta>('+esc(p["partial"])+')</span>')
        else:
            bits.append(esc(p["label"]+": "+p["date"]))
    note=" Sources older than 7 days are marked stale." if stale_n else ""
    return sty+'<p class="asof asof-banner">Data as of — '+" · ".join(bits)+esc(note)+"</p>"

REPORTS={"snapshot":("Committee Snapshot","One-page troop health summary for the committee",rep_snapshot),"training":("Activity Certifications","Who is qualified for which activities (optional certifications), registered adults only",rep_training),
 "mbc":("MBC Coverage","Eagle-required merit badge counselor coverage",rep_mbc),"missing":("Missing Data","Follow-up items by category",rep_missing),
 "swimhealth":("Swim & Health","Swim classification and health forms",rep_swimhealth),"finance":("Finance","Receipt register summary",rep_finance)}
def kpi_html(kp): return "<div class=kpis>"+"".join(f'<div class=kpi data-k={k}><b>{esc(v)}</b><span>{esc(l)}</span></div>' for l,v,k in kp)+"</div>"
def tab_html(t,h,rs,limit=400):
    return f'<h3>{esc(t)}</h3><div class="box tw"><table class=lt><thead><tr>'+"".join(f"<th>{esc(x)}</th>" for x in h)+"</tr></thead>"+"".join("<tr>"+"".join(f"<td>{esc(x)}</td>" for x in r)+"</tr>" for r in rs[:limit])+"</table></div>"
def pg_reports(s,u):
    B=A.G["BASE"]
    cards="".join(f'<div class=lcardl><h3>{esc(t)}</h3><p>{esc(d)}</p><div class=subt><a href="{B}/leaders/reports/{k}">Open</a><a href="{B}/leaders/reports/{k}?fmt=pdf">PDF</a><a href="{B}/leaders/reports/{k}?fmt=csv">CSV</a></div></div>' for k,(t,d,_) in REPORTS.items())
    s._mtitle="Reports"
    return A.shell(s,u,"reports",f'<h2>Reports</h2><p>Consolidated reports from the latest Scoutbook uploads and portal data. Each one has interactive charts, a CSV export and a printable PDF. Training and certification counts include registered adults only, not parent-only adults.</p><div class=lgrid>{cards}</div>')
def report(s,u,k,q):
    B=A.G["BASE"]; t,d,fn=REPORTS[k]; res=fn(q) if getattr(fn,"wantsq",False) else fn(); kp,ch,tabs,csvrows,pdf=res[:5]; xh=res[5] if len(res)>5 else ""; fmt=q.get("fmt",[""])[0]; qy=("&y="+urllib.parse.quote(q.get("y",[""])[0])) if q.get("y") else ""
    with A.db() as c: A.audit(c,u["id"],"report_"+(fmt or "view"),k)
    if fmt=="csv":
        o=io.StringIO(); csv.writer(o).writerows(csvrows)
        return s.send(200,o.getvalue().encode("utf-8-sig"),"text/csv; charset=utf-8",hdr=[("Content-Disposition",f'attachment; filename="T456_{k}_{TODAY().isoformat()}.csv"'),("Cache-Control","no-store")])
    if fmt=="pdf":
        src,asof=sources(k); p=P.PDF(t,d,source=src,asof=asof); pdf(p)
        p.ensure(30)
        if not getattr(pdf,"own_legend",False): p.legend([("Current / OK",P.OK),("Expiring / Thin",P.AMB),("Expired / Gap",P.BAD),("Missing / no data",P.MUTE),("Count",P.CYAN)])
        p.source_line()
        return s.send(200,p.output(),"application/pdf",hdr=[("Content-Disposition",f'inline; filename="T456_{k}_{TODAY().isoformat()}.pdf"'),("Cache-Control","no-store")])
    hm='function(p){return p.name? "":""}'
    charts="".join(f'<div class=lcardl>{chart(o,360 if i==0 else max(300,min(900,24*len(o.get("yAxis",{}).get("data",[]) or [0])+90)))}</div>' for i,o in enumerate(ch))
    s._mtitle=t
    return A.shell(s,u,"reports",f'<p class=meta><a href="{B}/leaders/reports">&larr; Reports</a></p><h2>{esc(t)}</h2><p>{esc(d)}</p>{sources_html(k)}{L.mbc_report_note_html() if k=="mbc" else ""}<div class=subt><a href="?fmt=pdf{qy}">&#128196; PDF</a><a href="?fmt=csv{qy}">&#11015; CSV</a></div>{xh}{exec_html(B) if k=="snapshot" else ""}{kpi_html(kp)}<div class=lgrid>{charts}</div>'+"".join(tab_html(*x) for x in tabs)+EC_JS.replace("{B}",str(B)))
# ---------------- course-code catalog (BSA Position-Trained Requirements, Oct 2025; Scouts BSA facilitator guide 2025) ----------------
COURSE_NAMES={"S24":"Scoutmaster and Assistant Scoutmaster Position-Specific (classroom)","S11":"Introduction to Outdoor Leader Skills (IOLS)",
 "D72":"Chartered Organization Representative training (classroom)","D76":"Merit Badge Counselor Orientation (classroom)","WS10":"Troop Committee Position-Specific (classroom)",
 "SCO_471":"Advancement","SCO_472":"Aims and Methods of Scouts BSA","SCO_473":"Annual Troop Program Planning","SCO_474":"Introduction to Merit Badges","SCO_475":"Outdoor Ethics",
 "SCO_476":"Outdoor Programs","SCO_477":"Patrol Leaders' Council Meeting","SCO_478":"Patrol Method","SCO_479":"Role of the Unit Key 3","SCO_480":"Roles of the Scoutmaster and SPL",
 "SCO_481":"Scouting Organization","SCO_482":"Troop Committee","SCO_483":"Troop Committee Meetings","SCO_484":"Troop Meeting","SCO_485":"Scouts BSA Uniforms","SCO_486":"What Is a Merit Badge Counselor",
 "SCO_530":"Journey to Excellence","SCO_800":"Hazardous Weather","SCO_3008":"SYT: Overview and Policies","SCO_3009":"SYT: Sexual Abuse","SCO_3010":"SYT: Bullying","SCO_3011":"SYT: Certification Test"}
COURSE_GROUPS=[("Scoutmaster Position-Specific online modules",lambda c: c.startswith("SCO_4") and 471<=int(c[4:] or 0)<=486),
 ("Chartered Org Rep online modules",lambda c: c in ("SCO_267","SCO_268","SCO_269","SCO_270")),("Safeguarding Youth modules",lambda c: c in ("SCO_3008","SCO_3009","SCO_3010","SCO_3011"))]
def course_name(c): return COURSE_NAMES.get(c,c)
def course_list(codes,full=False):
    """Readable outstanding courses. full=False groups runs of online modules ('... (N remaining)')."""
    out=[]; left=list(codes)
    for g,f in COURSE_GROUPS:
        try: m=[c for c in left if f(c)]
        except ValueError: m=[]
        if not m: continue
        left=[c for c in left if c not in m]
        if full or len(m)<3: out+= [f"{course_name(c)} ({c})" if course_name(c)!=c else f"{g[:-8]} module {c}" for c in m]
        else: out.append(f"{g} ({len(m)} remaining)")
    return [course_name(c) for c in left]+out
# ---------------- Trained Leader report ----------------
def trained_leader_rows():
    po=parent_only(); yp={r["Name"]:r for r in rows("ypt")[0]}; by={}
    for r in rows("training")[0]:
        n=r.get("Name","")
        if not n or n in po: continue
        e=by.setdefault(n,{"pos":[],"trained":[],"out":set(),"dc":False,"reg":L.reg_exp(r)})
        e["pos"].append(r.get("Position","")); e["trained"].append(r.get("Trained")=="YES"); e["dc"]|=r.get("Direct_Contact_Leader")=="YES"
        for col in ("Incomplete_Mandatory","Incomplete_Classroom","Incomplete_Online"):
            for x in (r.get(col) or "").split(","):
                if x.strip(): e["out"].add(x.strip())
    for n,y in yp.items():   # registered adults in the YPT export but not on the Trained Leader report
        if n in po or n in by: continue
        by[n]={"pos":[p.strip() for p in y.get("Position","").split(";") if p.strip()],"trained":[],"out":set(),"dc":False,"reg":""}
    out=[]
    for n,e in sorted(by.items(),key=lambda kv:kv[0].split()[-1]):
        y=yp.get(n,{}); st,d=L.tstatus(L._date(y.get("YPT Expiration","")))
        pt="Yes" if e["trained"] and all(e["trained"]) else ("Partial" if any(e["trained"]) else ("No" if e["trained"] else "Not on report"))
        out.append({"name":n,"pos":"; ".join(dict.fromkeys(e["pos"])),"pt":pt,"ypt":st,"yexp":d or L._date(y.get("YPT Expiration","")),"out":sorted(e["out"]),"dc":e["dc"],"reg":e["reg"]})
    return out
def rep_trained():
    tl=trained_leader_rows(); pc={}; lr=leader_req(); reg,_,rec=tracker(); byn={l["name"]:l for l in reg}
    for r in tl:
        e=lr.get(r["name"]); ps=e and e["ps_status"]
        r["pt"]=("Yes" if ps[0]=="current" else "No") if ps else "Not required"
        r["req"]="; ".join(x[1] for x in e["ps"]) if e and e["ps"] else "None for position"
        if r["pt"]=="Yes" and _has_ovr(r["name"]): r["out"]=[]; r["req"]+=" (complete by manual override, pending Scoutbook sync)"
        l=byn.get(r["name"]); hz=L.tstatus(rec.get(l["id"],{}).get("HazWx")) if l else ("missing","")
        r["hz"]=hz[0]
    for r in tl: pc[r["pt"]]=pc.get(r["pt"],0)+1
    yc={}
    for r in tl: yc[r["ypt"]]=yc.get(r["ypt"],0)+1
    kp=[("Registered leaders",len(tl),"info"),("Position-trained",f'{pc.get("Yes",0)}/{pc.get("Yes",0)+pc.get("No",0)}',"ok"),("Position training incomplete",pc.get("No",0),"bad"),("No position course required",pc.get("Not required",0),"mute"),("SYT expired",yc.get("expired",0),"bad"),("Parent-only (excluded)",len(parent_only()),"mute")]
    pcol={"Yes":"#10b981","No":"#ef4444","Not required":"#6b7280"}
    top=sorted(tl,key=lambda r:-len(r["out"]))
    ch=[]  # charts removed per Unit Leader: names table is the main content
    head=["Name","Position(s)","Required position course","Position-trained","SYT status","SYT expires","Hazardous Weather","Outstanding courses"]
    tab=[[r["name"],r["pos"],r["req"],r["pt"],r["ypt"].title(),r["yexp"],r["hz"].title(),"; ".join(course_list(r["out"])) or "None"] for r in tl]
    def pdf(p):
        p.kpis([(a,b,{"ok":P.OK,"warn":P.AMB,"bad":P.BAD,"mute":P.MUTE}.get(c,P.CYAN)) for a,b,c in kp[:5]])
        p.table(head,tab,[74,74,92,50,46,52,52,100],size=7,colors=lambda r,c: ({"Yes":P.OK,"No":P.BAD}.get(tab[r][3]) if c==3 else ({"Expired":P.BAD,"Expiring":P.AMB,"Current":P.OK,"Missing":P.BAD}.get(tab[r][c]) if c in (4,6) else None)))
        p.para("Required training: SYT and Hazardous Weather for every registered leader, plus position-specific training where the position requires it (Unit Scouter Reserve and MBC have none). Course codes are learning-plan IDs from the Trained Leader report. Parent-only adults are excluded.",7.5,(110,110,110))
    ch_=[head[:-1]+["Outstanding courses","Outstanding course codes"]]+[t[:-1]+["; ".join(course_list(r["out"],True)) or "None","; ".join(r["out"])] for t,r in zip(tab,tl)]
    return kp,ch,[("Trained Leader detail (registered adults)",head,tab)],ch_,pdf
# ---------------- Annual Activity Report (Scoutbook activity log, Troop 456 rows only) ----------------
ACT_T=[("Camping Log","Camping nights","Nights","#38d6ff"),("Hiking Log","Hiking miles","Miles","#10b981"),("Service Log","Service hours","Hours","#f59e0b"),("Conservation Service Log","Conservation hours","Hours","#a3e635")]
RANK_ORDER=["Scout Rank","Tenderfoot Rank","Second Class Rank","First Class Rank","Star Scout Rank","Life Scout Rank","Eagle Scout Rank"]
RANK_SVC={"Tenderfoot Rank":(1,0),"Second Class Rank":(2,0),"First Class Rank":(3,0),"Star Scout Rank":(6,0),"Life Scout Rank":(6,3)}  # (service hours, of which conservation)
def _adate(x):
    try: return dt.datetime.strptime((x or "")[:10],"%m/%d/%Y").date()
    except Exception: return None
def act_rows():
    rs,meta=rows("activity"); out=[]
    for r in rs:
        if not r.get("Unit","").startswith("Troop 0456"): continue
        d=_adate(r.get("Start Date"))
        if not d: continue
        lt=r.get("Log Type",""); t=next((x for x in ACT_T if x[0]==lt),None)
        if t: mk,lab,col=t[2],t[1],t[3]
        else:
            mk=next((k for k in ("Nights","Miles","Hours","Days") if (r.get(k) or "").strip() not in ("","0","0.00")),"Days"); lab=lt.replace(" Log","")+" ("+mk.lower()+")"; col="#c084fc"
        try: v=float(r.get(mk) or 0)
        except ValueError: v=0.0
        out.append({"type":lt,"label":lab,"metric":mk,"color":col,"val":v,"date":d,"id":r.get("BSA Member ID",""),"first":r.get("First Name",""),"last":r.get("Last Name",""),"event":r.get("Name",""),"loc":r.get("Location","")})
    return out,meta
def act_people():
    nm={}; rk={}; cmb=set()
    for r in rows("scouts")[0]:
        if r.get("BSA Member ID"): nm[r["BSA Member ID"]]=((r.get("Nickname") or r.get("First Name","")).strip(),r.get("Last Name",""))
    for r in rows("advancement")[0]:
        i=r.get("BSA Member ID","")
        if i and i not in nm and r.get("First Name"): nm[i]=(r["First Name"],r.get("Last Name",""))
        if r.get("Advancement Type")=="Rank" and r.get("Advancement") in RANK_ORDER:
            d=_adate(r.get("Date Completed"))
            if d and (i not in rk or RANK_ORDER.index(r["Advancement"])>RANK_ORDER.index(rk[i][0])): rk[i]=(r["Advancement"],d)
        if r.get("Advancement Type")=="Merit Badges" and r.get("Advancement","").replace(" MB","").strip()=="Camping": cmb.add(i)
    return nm,rk,cmb
def act_period(q,ar):
    ys=sorted({a["date"].year for a in ar}); sel=(q.get("y",[""])[0] if q else "") or str(TODAY().year)
    if sel.startswith("py"):
        y=int(sel[2:]); return sel,f"Program year {y}-{str(y+1)[2:]} (Sep {y} to Aug {y+1})",dt.date(y,9,1),dt.date(y+1,8,31),"py",ys
    y=int(sel) if sel.isdigit() else TODAY().year; return str(y),f"Calendar year {y}",dt.date(y,1,1),dt.date(y,12,31),"cy",ys
def _fmt(v): return f"{v:.0f}" if float(v).is_integer() else f"{v:.1f}"
def rep_activity(q=None):
    ar,meta=act_rows(); sel,plab,d0,d1,mode,ys=act_period(q,ar); nm,rk,cmb=act_people()
    def who(i,a=None):
        f,l=nm.get(i,(a["first"],a["last"]) if a else ("",""))
        return L.yname((f+" "+l).strip()) if f else "Scout not on current roster"
    cur=[a for a in ar if d0<=a["date"]<=d1]
    labs=[t[1] for t in ACT_T]+sorted({a["label"] for a in ar}-{t[1] for t in ACT_T}); cols={a["label"]:a["color"] for a in ar}; cols.update({t[1]:t[3] for t in ACT_T})
    tot=lambda xs,l: sum(a["val"] for a in xs if a["label"]==l)
    ev=lambda xs: {(a["type"],a["event"],a["date"]) for a in xs}
    pd0,pd1=(d0.replace(year=d0.year-1),d1.replace(year=d1.year-1)); prev=[a for a in ar if pd0<=a["date"]<=pd1]
    kp=[]
    for l in labs:
        v=tot(cur,l); pv=tot(prev,l)
        if v or pv or l in [t[1] for t in ACT_T[:3]]: kp.append((l,_fmt(v)+(f" (prior {_fmt(pv)})" if pv or v else ""),"info" if v else "mute"))
    kp+=[("Events logged",len(ev(cur)),"info"),("Scouts with entries",len({a["id"] for a in cur}),"info")]
    # by month
    ms=[(d0.year+(d0.month-1+i)//12,(d0.month-1+i)%12+1) for i in range(12)]; mlab=[dt.date(y,m,1).strftime("%b") for y,m in ms]
    mser=[(l,[round(sum(a["val"] for a in cur if a["label"]==l and (a["date"].year,a["date"].month)==ym),1) for ym in ms],cols[l]) for l in labs if tot(cur,l)]
    # year over year
    if mode=="py":
        pys=sorted({(a["date"].year if a["date"].month>=9 else a["date"].year-1) for a in ar}); yl=[f"{y}-{str(y+1)[2:]}" for y in pys]
        inyr=lambda a,y: (a["date"].year if a["date"].month>=9 else a["date"].year-1)==y; yk=pys
    else: yl=[str(y) for y in ys]; inyr=lambda a,y: a["date"].year==y; yk=ys
    yser=[(l,[round(sum(a["val"] for a in ar if a["label"]==l and inyr(a,y)),1) for y in yk],cols[l]) for l in labs if any(a["label"]==l for a in ar)]
    def grouped(title,cats,series):
        return {"title":{"text":title,"textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{"trigger":"axis"},"legend":{"bottom":0,"textStyle":{"color":"#cfe3f5"}},"grid":{"left":8,"right":16,"top":36,"bottom":40,"containLabel":True},
         "xAxis":{"type":"category","data":cats,"axisLabel":{"color":"#cfe3f5","fontSize":10}},"yAxis":{"type":"value","axisLabel":{"color":"#9fb3c8"},"splitLine":{"lineStyle":{"color":"rgba(159,179,200,.15)"}}},
         "series":[{"name":n,"type":"bar","data":v,"itemStyle":{"color":c,"borderRadius":2},"label":{"show":True,"position":"top","color":"#e8f1fa","fontSize":9,"formatter":"__NZ__"}} for n,v,c in series]}
    ch=[grouped(f"By month: {plab}",mlab,mser or [("No entries",[0]*12,"#6b7280")]),grouped("Year over year ("+("program years" if mode=="py" else "calendar years")+")",yl,yser)]
    # per scout
    by={}
    for a in cur: by.setdefault(a["id"],[]).append(a)
    car={}
    for a in ar:
        if a["type"]=="Camping Log" and a["date"]<=d1: car[a["id"]]=car.get(a["id"],0)+a["val"]
    th=["Scout","Camping nights","Campouts","Hiking miles","Service hours","Conservation hours","Career nights (T456 log)","Camping MB (20 nights)","Service since last rank / next rank need"]
    trs=[]
    for i,xs in by.items():
        g=lambda lt: sum(a["val"] for a in xs if a["type"]==lt)
        cn=car.get(i,0); cm="Earned" if i in cmb else ("20+ logged" if cn>=20 else f"{_fmt(cn)}/20")
        r=rk.get(i); nx=RANK_ORDER[RANK_ORDER.index(r[0])+1] if r and r[0]!="Eagle Scout Rank" else ("Tenderfoot Rank" if not r else None)
        if nx and nx in RANK_SVC:
            since=r[1] if r else dt.date(1900,1,1); sv=[a for a in ar if a["id"]==i and a["type"] in ("Service Log","Conservation Service Log") and a["date"]>=since]
            h=sum(a["val"] for a in sv); hc=sum(a["val"] for a in sv if a["type"]=="Conservation Service Log"); need,nc=RANK_SVC[nx]
            ok=h>=need and hc>=nc; svc=f'{_fmt(h)}h / {need}h for {nx.replace(" Rank","").replace(" Scout","")}'+(f" ({_fmt(hc)}/{nc}h conservation)" if nc else "")+(" (met)" if ok else "")
        else: svc="-"
        trs.append([who(i,xs[0]),_fmt(g("Camping Log")),len({(a["event"],a["date"]) for a in xs if a["type"]=="Camping Log"}),_fmt(g("Hiking Log")),_fmt(g("Service Log")),_fmt(g("Conservation Service Log")),_fmt(cn),cm,svc])
    trs.sort(key=lambda r:(-float(r[1]),r[0]))
    eh=["Date","Type","Event","Location","Scouts","Total"]
    evs={}
    for a in cur: e=evs.setdefault((a["date"],a["type"],a["event"]),{"ids":set(),"v":0.0,"loc":a["loc"],"m":a["metric"].lower(),"lab":a["label"]}); e["ids"].add(a["id"]); e["v"]+=a["val"]
    ers=[[d.strftime("%m/%d/%Y"),t.replace(" Log",""),n or "(unnamed)",e["loc"],len(e["ids"]),f'{_fmt(e["v"])} {e["m"]}'] for (d,t,n),e in sorted(evs.items(),key=lambda kv:kv[0][0])]
    fh=["Activity type","Last logged","Days ago","Entries (all years)"]; frs=[]
    for l in labs:
        xs=[a for a in ar if a["label"]==l]
        if xs: m=max(a["date"] for a in xs); frs.append([l,m.strftime("%m/%d/%Y"),(TODAY()-m).days,len(xs)])
    yh=["Year"]+[n for n,_,_ in yser]; yrs=[[yl[j]]+[_fmt(v[j]) for _,v,_ in yser] for j in range(len(yl))]
    opts=[(str(y),f"Calendar {y}") for y in sorted(ys,reverse=True)]+[(f"py{y}",f"Program year {y}-{str(y+1)[2:]}") for y in sorted({(a['date'].year if a['date'].month>=9 else a['date'].year-1) for a in ar},reverse=True)]
    sel_html=f'<form method=get class=subt style="margin:6px 0"><label>Period <select name=y onchange="this.form.submit()">'+"".join(f'<option value="{v}"{" selected" if v==sel else ""}>{esc(t)}</option>' for v,t in opts)+f'</select></label> <noscript><button>Go</button></noscript></form><p class=meta>Showing <b>{esc(plab)}</b>, Troop 456 rows of the Scoutbook activity log only (other units in the export are excluded). Scouts are shown as first name and last initial. Data freshness: '+"; ".join(f"{r[0]} last logged {r[1]} ({r[2]} days ago)" for r in frs)+".</p>"
    def pdf(p):
        p.text(36,p.y+8,plab+": Troop 456 rows of the Scoutbook activity log only",9,True,P.NAVY); p.y+=16
        for i in range(0,len(kp),4): p.kpis([(a,b,P.CYAN if c=="info" else P.MUTE) for a,b,c in kp[i:i+4]])
        hx=lambda c: tuple(int(c[k:k+2],16) for k in (1,3,5))
        p.h2("By month"); p.vbars(mlab,[(n,v,hx(c)) for n,v,c in mser] or [("No entries",[0]*12,P.MUTE)])
        p.h2("Year over year"); p.vbars(yl,[(n,v,hx(c)) for n,v,c in yser])
        p.h2("Data freshness"); p.table(fh,frs,[180,110,80,130],size=7.5,colors=lambda r,c: ((P.BAD if frs[r][2]>90 else P.AMB if frs[r][2]>60 else P.OK) if c==2 else None))
        p.h2("Per Scout"); p.table(th,trs or [["No entries"]+[""]*8],[80,45,42,42,45,52,52,62,120],size=6.8)
        p.h2("Events"); p.table(eh,ers or [["","","No entries","","",""]],[55,70,170,110,40,95],size=7)
        p.para("Rank relevance: Camping merit badge requires 20 nights of camping (Troop 456 log only; nights from other units or not logged are not counted). Service hours since the Scout's last rank date versus the next rank's requirement (Tenderfoot 1, Second Class 2, First Class 3, Star 6, Life 6 incl. 3 conservation; Eagle has no hours requirement beyond the project). Scoutbook approval is authoritative.",7,(110,110,110))
    tabs=[("Data freshness",fh,frs),("Year over year totals",yh,yrs),("Per Scout ("+plab+")",th,trs),("Events ("+plab+")",eh,ers)]
    csvrows=[[plab]]+[fh]+frs+[[]]+[yh]+yrs+[[]]+[th]+trs+[[]]+[eh]+ers
    return kp,ch,tabs,csvrows,pdf,sel_html
rep_activity.wantsq=True
# ---------------- Registration Lapses (my.Scouting Trained Leaders export = official registration) ----------------
LAP_ST=[("Expired","#ef4444"),("Due within 30 days","#ef4444"),("31\u201360 days","#f59e0b"),("61\u201390 days","#fcd34d"),("Current (>90 days)","#10b981"),("Superseded","#6b7280")]
LAP_PC={"Expired":P.BAD,"Due within 30 days":P.BAD,"31\u201360 days":P.AMB,"61\u201390 days":(240,190,70),"Current (>90 days)":P.OK,"Superseded":P.MUTE}
YOUTH_LAP_ST=LAP_ST+[("Renewed/Current","#10b981"),("Opted Out","#6b7280"),("Not on roster / unknown","#f59e0b")]
YOUTH_LAP_PC={**LAP_PC,"Renewed/Current":P.OK,"Opted Out":P.MUTE,"Not on roster / unknown":P.AMB}
YOUTH_SKIP_DUE=("Opted Out","Not on roster / unknown","Renewed/Current")
def _yname(r):
    return " ".join(((r.get("First Name") or "").strip()+" "+(r.get("Last Name") or "").strip()).split())
def _yexp_raw(r):
    return (r.get("Registration Expiration Date") or r.get("Registration_Expiration_Date") or r.get("Registration Expiration") or "").strip()
def _fmt_exp(x):
    if x.get("exp"): return dt.date.fromisoformat(x["exp"]).strftime("%m/%d/%Y")
    return "\u2014"
def _fmt_days(x):
    if x.get("days") is None: return "\u2014"
    return str(x["days"]) if x["days"]>=0 else f'{-x["days"]} ago'
def youth_lapse_rows():
    """One row per Scout from the uploaded youth registration roster (merged Scoutbook export with expiration and renewal status)."""
    today=TODAY(); recs=[]
    for r in rows("youthreg")[0]:
        name=_yname(r)
        if not name: continue
        patrol=(r.get("Patrol") or r.get("Patrol Name") or "").strip() or "\u2014"
        raw=_yexp_raw(r); rst=(r.get("Renewal Status") or "").strip(); rst_l=rst.lower(); raw_l=raw.lower()
        d=L._date(raw)
        x={"name":name,"patrol":patrol,"exp":d,"days":None,"st":"","note":"","src":"youth roster"}
        if rst_l=="opted out":
            x["st"]="Opted Out"; x["note"]="Opted out of registration"
            if d: x["days"]=(dt.date.fromisoformat(d)-today).days
        elif raw_l=="future" or rst_l=="renewed":
            x["st"]="Renewed/Current"; x["note"]="Already renewed"; x["exp"]=""
        elif not d:
            x["st"]="Not on roster / unknown"; x["note"]="Not on the Scoutbook roster page; expiration unknown"
        else:
            x["days"]=(dt.date.fromisoformat(d)-today).days
            if x["days"]<0: x["st"]="Expired"; x["note"]="Registration lapsed"
            elif x["days"]<=30: x["st"]="Due within 30 days"; x["note"]="Renew now in my.Scouting"
            elif x["days"]<=60: x["st"]="31\u201360 days"; x["note"]="Renew soon"
            elif x["days"]<=90: x["st"]="61\u201390 days"
            else: x["st"]="Current (>90 days)"
        recs.append(x)
    def sk(x):
        pri=0 if x["st"]=="Not on roster / unknown" else (2 if x["st"]=="Renewed/Current" else 1)
        return (pri, x["exp"] or "9999-99-99", x["name"].split()[-1], x["name"])
    recs.sort(key=sk)
    return recs
def youth_year_end_count(recs, today=None):
    today=today or TODAY(); ye=dt.date(today.year,12,31)
    return ye, sum(1 for x in recs if x.get("exp") and x["exp"]<=ye.isoformat() and x["st"] not in YOUTH_SKIP_DUE)
def lapse_rows():
    """One row per person+position from the uploaded my.Scouting Trained Leaders export (YPT export only as a fallback when it carries a
    registration-expiry column). Status depends only on each record's own date. Returns rows."""
    po=parent_only(); today=TODAY(); recs=[]; seen=set()
    # 2026-12-30: prefer the my.Scouting Roster Report (adultreg: one row per adult, main registered position,
    # permission rows such as Activity Approver excluded). Falls back to the Trained Leader export.
    _ar=rows("adultreg")[0]
    if _ar:
        for r in _ar:
            n=r.get("Name",""); d=L._date(r.get("Registration Expiration Date",""))
            if not n or n in po or not d: continue
            recs.append({"name":n,"pos":r.get("Position","") or "(no position)","exp":d,"src":"Roster Report"})
        return _finish_lapses(recs, today)
    for r in rows("training")[0]:
        n=r.get("Name",""); d=L._date(L.reg_exp(r))
        if not n or n in po or not d: continue
        recs.append({"name":n,"pos":r.get("Position","") or "(no position)","exp":d,"src":"my.Scouting"}); seen.add(n)
    for r in rows("ypt")[0]:
        n=r.get("Name",""); d=L._date(L.reg_exp(r))
        if not n or n in po or n in seen or not d: continue
        for p in (_pos_list(r.get("Position","")) or ["(no position)"]):
            if p!="Parent": recs.append({"name":n,"pos":p,"exp":d,"src":"YPT export"})
    return _finish_lapses(recs, today)
def _finish_lapses(recs, today):
    best={}
    for x in recs:
        if x["exp"]>=today.isoformat() and (x["name"] not in best or x["exp"]>best[x["name"]]["exp"]): best[x["name"]]=x
    for x in recs:
        dd=dt.date.fromisoformat(x["exp"]); x["days"]=(dd-today).days; x["note"]=""
        if x["days"]<0 and x["name"] in best:
            b=best[x["name"]]; x["st"]="Superseded"; x["note"]=f'Old record; still registered as {b["pos"]} through {dt.date.fromisoformat(b["exp"]).strftime("%m/%d/%Y")}'
        elif x["days"]<0: x["st"]="Expired"; x["note"]="Registration lapsed; not registered in any position"
        elif x["days"]<=30: x["st"]="Due within 30 days"; x["note"]="Renew now in my.Scouting"
        elif x["days"]<=60: x["st"]="31\u201360 days"; x["note"]="Renew soon"
        elif x["days"]<=90: x["st"]="61\u201390 days"
        else: x["st"]="Current (>90 days)"
        if x["src"] not in ("my.Scouting","Roster Report"): x["note"]=(x["note"]+"; " if x["note"] else "")+"from YPT export"
    recs.sort(key=lambda x:(x["st"]=="Superseded",x["exp"],x["name"].split()[-1],x["name"]))
    return recs
def lapse_people(recs):
    """name -> that person's soonest live record (superseded records ignored)."""
    out={}
    for x in recs:
        if x["st"]=="Superseded": continue
        if x["name"] not in out or x["exp"]<out[x["name"]]["exp"]: out[x["name"]]=x
    return out
def rep_lapses():
    recs=lapse_rows(); today=TODAY(); ps=lapse_people(recs)
    yrecs=youth_lapse_rows(); ye,nye=youth_year_end_count(yrecs, today)
    ylbl=f"Scouts expiring by {ye.strftime('%m/%d/%Y')}"
    cnt=lambda *sts: sum(1 for x in ps.values() if x["st"] in sts)
    ycnt=lambda *sts: sum(1 for x in yrecs if x["st"] in sts)
    kp=[("Registered adults",sum(1 for x in ps.values() if x["st"]!="Expired"),"info"),("Expired",cnt("Expired"),"bad"),("Due within 30 days",cnt("Due within 30 days"),"bad"),
        ("Due in 31\u201360 days",cnt("31\u201360 days"),"warn"),("Due in 61\u201390 days",cnt("61\u201390 days"),"warn"),("Current (>90 days)",cnt("Current (>90 days)"),"ok"),("Superseded records",sum(1 for x in recs if x["st"]=="Superseded"),"mute"),
        ("Scouts on roster",len(yrecs),"info"),(ylbl,nye,"warn" if nye else "ok"),
        ("Scouts current / renewed",ycnt("Current (>90 days)","Renewed/Current"),"ok"),
        ("Scout unknown / opted out",ycnt("Not on roster / unknown","Opted Out"),"mute")]
    def month_chart(title, live):
        dated=[x for x in live if x.get("exp")]
        ms=sorted({x["exp"][:7] for x in dated}); ml=[dt.date.fromisoformat(m+"-01").strftime("%b %Y") for m in ms]
        pal=dict(YOUTH_LAP_ST)
        sts=[s for s,_ in YOUTH_LAP_ST if s!="Superseded" and any(x["st"]==s for x in dated)]
        mc={(m,s):sum(1 for x in dated if x["exp"][:7]==m and x["st"]==s) for m in ms for s in sts}
        opt={"title":{"text":title,"textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{"trigger":"axis"},"legend":{"bottom":0},
             "grid":{"left":8,"right":16,"top":36,"bottom":36,"containLabel":True},"xAxis":{"type":"category","data":ml,"axisLabel":{"color":"#cfe3f5","fontSize":10}},
             "yAxis":{"type":"value","minInterval":1,"axisLabel":{"color":"#9fb3c8"},"splitLine":{"lineStyle":{"color":"rgba(159,179,200,.15)"}}},
             "series":[{"name":s,"type":"bar","stack":"m","data":[mc[(m,s)] for m in ms],"itemStyle":{"color":pal[s]},"label":{"show":True,"color":"#fff","formatter":"__NZ__"}} for s in sts]} if ms else None
        return ms,ml,sts,mc,opt
    live=[x for x in recs if x["st"]!="Superseded"]
    ms,ml,sts,mc,opt=month_chart("Adult registration expirations by month (person + position)", live)
    ylive=[x for x in yrecs if x["st"]!="Superseded"]
    yms,yml,ysts,ymc,yopt=month_chart("Scout registration expirations by month", ylive)
    head=["Name","Position (my.Scouting)","Expires","Days left","Status","Note"]
    tab=[[x["name"],x["pos"],dt.date.fromisoformat(x["exp"]).strftime("%m/%d/%Y"),str(x["days"]) if x["days"]>=0 else f'{-x["days"]} ago',x["st"],x["note"]] for x in recs]
    yhead=["Name","Patrol","Expires","Days left","Status","Note"]
    ytab=[[x["name"],x["patrol"],_fmt_exp(x),_fmt_days(x),x["st"],x["note"]] for x in yrecs]
    leg="".join(f'<span class=lapleg><i style="background:{c}"></i>{esc(s)}</span>' for s,c in YOUTH_LAP_ST)
    xh=(f'<style>.lapleg{{display:inline-flex;align-items:center;gap:5px;margin:0 14px 6px 0;font-size:.85em}}.lapleg i{{width:11px;height:11px;border-radius:3px;display:inline-block}}</style>'
        f'<p class=meta>Source of truth for adults is my.Scouting registration (Roster Report, main registered position); Scoutbook positions are labels only. Scout expirations come from the my.Scouting Roster Report. Status is based on each person\'s registration expiration date. Superseded = an older expired record for someone who is still registered in another position. {esc(ylbl)}: <b>{nye}</b>.</p><div>{leg}</div>')
    def _draw_month(p, title, ms, ml, sts, mc, pal):
        if not ms: return
        p.h2(title); h=110; p.ensure(h+50); x0=60; w=p.W-96; top=p.y+6; base=top+h; n=len(ms); gw=w/n; bw=min(46,gw*.6)
        mx=max(sum(mc[(m,s)] for s in sts) for m in ms) or 1
        p.line(x0,base,x0+w,base,(190,198,208),.6)
        for i,m in enumerate(ms):
            yy=base; bx=x0+i*gw+(gw-bw)/2; tot=0
            for s in sts:
                v=mc[(m,s)]
                if not v: continue
                bh=(h-16)*v/mx; p.rect(bx,yy-bh,bw,bh,pal[s]); yy-=bh; tot+=v
            p.text(bx+bw/2,yy-3,str(tot),7.5,True,P.NAVY,align="c"); p.text(bx+bw/2,base+10,ml[i],7,False,P.GRAY,align="c")
        p.y=base+20
    def pdf(p):
        col={"ok":P.OK,"warn":P.AMB,"bad":P.BAD,"mute":P.MUTE}
        p.kpis([(a,b,col.get(c,P.CYAN)) for a,b,c in kp[:7]])
        p.kpis([(a,b,col.get(c,P.CYAN)) for a,b,c in kp[7:]])
        p.para(f"Status is based on each person's registration expiration date, as of {today.strftime('%m/%d/%Y')}. my.Scouting is the official adult registration; Scoutbook positions are labels only. Scout expirations come from the my.Scouting Roster Report. {ylbl}: {nye}.",8.5,P.GRAY)
        _draw_month(p, "Adult expirations by month", ms, ml, sts, mc, LAP_PC)
        p.h2("Adult registration expirations, soonest first")
        p.table(head,tab or [["No Trained Leader export uploaded","","","","",""]],[96,108,56,46,74,160],size=7.2,colors=lambda r,c: LAP_PC.get(tab[r][4]) if tab and c in (3,4) else None)
        _draw_month(p, "Scout expirations by month", yms, yml, ysts, ymc, YOUTH_LAP_PC)
        p.h2("Scouts")
        p.para(f"{ylbl}: {nye}. Patrol is shown; member IDs are not.",8.5,P.GRAY)
        p.table(yhead,ytab or [["No youth registration roster uploaded","","","","",""]],[120,70,56,46,90,158],size=7.2,colors=lambda r,c: YOUTH_LAP_PC.get(ytab[r][4]) if ytab and c in (3,4) else None)
        p.ensure(36); _leg=[(s.replace("\u2013","-"),YOUTH_LAP_PC[s]) for s,_ in YOUTH_LAP_ST]; p.legend(_leg[:5]); p.legend(_leg[5:])
        p.para("Status (each person's own date): Expired = no current registration; Due within 30 days = renew now; 31-60 days = renew soon; 61-90 days = coming up; Current = more than 90 days left; Renewed/Current = already renewed; Opted Out = opted out of registration; Not on roster / unknown = no expiration on the roster. Superseded = an older expired record for someone still registered in another position (no action). Parent-only adults are excluded.",7.5,(110,110,110))
    pdf.own_legend=True
    charts=[o for o in (opt,yopt) if o]
    tabs=[("Adult registration expirations, soonest first",head,tab or [["No Trained Leader export uploaded","","","","",""]]),
          ("Scouts",yhead,ytab or [["No youth registration roster uploaded","","","","",""]])]
    csvrows=[["As of",today.strftime("%m/%d/%Y")],[]]+[head]+tab+[[]]+[["Scouts"],[ylbl,str(nye)],[]]+[yhead]+ytab
    return kp,charts,tabs,csvrows,pdf,xh
REPORTS["trained"]=("Trained Leader","Position(s), position-trained, YPT and outstanding courses, registered adults only",rep_trained)
REPORTS["activity"]=("Annual Activity Report","Camping, hiking and service totals by year, month, Scout and event",rep_activity)
REPORTS["lapses"]=("Registration Lapses","When each registered adult's and Scout's registration expires, soonest first",rep_lapses)
REPORTS={k:REPORTS[k] for k in ("snapshot","trained","lapses","training","mbc","missing","swimhealth","activity","finance")}
# ---------------- CSV exports for on-screen tables ----------------
def csv_resp(s,name,rs):
    o=io.StringIO(); csv.writer(o).writerows(rs)
    return s.send(200,o.getvalue().encode("utf-8-sig"),"text/csv; charset=utf-8",hdr=[("Content-Disposition",f'attachment; filename="T456_{name}_{TODAY().isoformat()}.csv"'),("Cache-Control","no-store")])
def exp_whoswho():
    rs,_=rows("leaders"); return [["Role Group","Position","Name"]]+[[r.get("Role Group",""),r.get("Position",""),r.get("Name","") if r.get("Role Group")=="Adult" else L.yname(r.get("Name",""))] for r in rs]
def exp_mbc():
    area,_=L.area_mbc()
    with A.db() as c: rs=c.execute("SELECT l.name,l.position,m.badge FROM mbc m JOIN mleaders l ON l.id=m.leader_id ORDER BY l.name").fetchall()
    out=[["Counselor (troop)","Position","Badge"]]+[[r[0],r[1],r[2]] for r in rs]+[[]]+[["Eagle badge","Area counselor","District/Unit"]]
    for b,xs in sorted(area.items()):
        for x in xs: out.append([b,x.get("Counselor","")+(f' ({x["Flag"]})' if x.get("Flag") else ""),x.get("District","") or x.get("Unit","")])
    return out
EXP_WHO=["leaders"]
RQC=[("SYT","Safeguarding Youth (SYT)"),("HazWx","Hazardous Weather"),("PositionSpecific","Position-specific")]
def exp_training():
    who=EXP_WHO[0]; reg,oth,rec=tracker(); po=parent_only(); _,per,lr=req_counts(reg,rec); codes=[c for c,_,_ in L.TCODES]
    def fmt(l,c,rq):
        if c in rq: st,d=rq[c]; return "REQUIRED "+st+(" "+d if d else "")
        st,d=L.tstatus(rec.get(l["id"],{}).get(c)); return "" if st=="missing" else ("optional "+("done" if not d else "exp "+d))
    out=[["Leader","Group","Position(s)","Required courses"]+codes]
    if who in ("leaders","all"):
        for l in reg:
            e=lr.get(l["name"],{}); rq=per.get(l["id"],{})
            out.append([l["name"],"Leader",", ".join(e.get("positions") or [l["position"]]),"; ".join(n for c,n in RQC if c in rq)]+[fmt(l,c,rq) for c in codes])
    if who in ("parents","all"):
        for l in oth:
            if l["name"] in po: out.append([l["name"],"Parent","Parent","None"]+[fmt(l,c,{}) for c in codes])
    return out
def exp_trained():
    who=EXP_WHO[0]; out=rep_trained()[3] if who in ("leaders","all") else [rep_trained()[3][0]]
    if who in ("parents","all"):
        for n in sorted(parent_only()): out.append([n,"Parent","None","Not required","Not required","","Not required","None"])
    return out
def exp_swimhealth():
    _,_,_,cr,_=rep_swimhealth(); he,_=rows("health"); adl=L.adult_ids()
    return cr+[[]]+[["Name","Health A/B date","A/B status","Health C date","C status"]]+[[L.nm(r["Name"],r.get("BSA ID"),adl),r.get("Health A/B Date",""),r.get("A/B Status",""),r.get("Health C Date",""),r.get("C Status","")] for r in he]
def exp_followup(): return rep_missing()[3]
EXPORTS={"whoswho":exp_whoswho,"mbc":exp_mbc,"training":exp_training,"swimhealth":exp_swimhealth,"followup":exp_followup,"trained":exp_trained}
def csv_btn(B,k,label="CSV"): return f'<a class=csvb href="{B}/leaders/export/{k}.csv" download>&#11015; {label}</a>'
# ================= tables =================
def init_tables(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS eagle_deadline(bsa_id TEXT PRIMARY KEY, deadline TEXT, set_by INTEGER, ts INTEGER);
CREATE TABLE IF NOT EXISTS succession(position TEXT PRIMARY KEY, successor TEXT DEFAULT '', readiness TEXT DEFAULT '', notes TEXT DEFAULT '', updated INTEGER);
CREATE TABLE IF NOT EXISTS plan(id INTEGER PRIMARY KEY, title TEXT NOT NULL, start TEXT NOT NULL, end TEXT, allday INTEGER DEFAULT 1, location TEXT DEFAULT '', category TEXT DEFAULT 'other', notes TEXT DEFAULT '', event_id INTEGER, created_by INTEGER, updated INTEGER);""")
    sd=os.path.join(A.G["D"],"data","seed","scoutbook")   # load seed datasets that are new to this DB (e.g. scouts, advancement)
    if os.path.isdir(sd):
        have={r[0] for r in c.execute("SELECT kind FROM sbdata")}
        for fn in sorted(os.listdir(sd)):
            if fn.endswith(".csv"):
                t=open(os.path.join(sd,fn),encoding="utf-8-sig").read(); k=L.sbkind(t)
                if k and k not in have: L.sbstore(c,None,fn,t); have.add(k)
# ================= RBAC =================
ROLE_LBL={"admin":"Admin","leader":"SM / ASM","committee":"Committee"}
PERMS=[("View portal pages, reports, exports",{"admin","leader","committee"},None),
 ("Calendar admin + annual planner (publish to public calendar)",{"admin","leader","committee"},r"/leaders/(events|planner)"),
 ("SM / ASM documents (upload)",{"admin","leader","committee"},r"/leaders/smasm"),
 ("Scribe's Corner: publish documents to the public Library",{"admin","leader","committee"},r"/leaders/scribe"),
 ("Committee documents (upload)",{"admin","leader","committee"},r"/leaders/committee"),
 ("Finances: receipts and finance docs",{"admin","leader","committee"},r"/leaders/(finance|receipts)"),
 ("Payments tracker: charges and payments (who has paid)",{"admin","leader","committee"},r"/leaders/payments"),
 ("Scoutbook data uploads",{"admin","committee","leader"},r"/leaders/data"),
 ("Training / MBC / Wood Badge / follow-up edits",{"admin","committee","leader"},r"/leaders/(training|mbc|woodbadge|followup|succession|advancement)"),
 ("Accounts, audit log, access matrix",{"admin"},r"/leaders/(admin|audit)")]
def allowed(u,path,method):
    if u["role"]=="admin": return True
    for _,roles,rx in PERMS:
        if rx and re.match(rx,path) and (method=="POST" or rx.endswith("audit)")) and u["role"] not in roles: return False
    return True
def pg_access(s,u):
    rs="".join(f'<tr><td>{esc(n)}</td>'+"".join(f'<td>{L.pill("current","Yes") if r in roles else L.pill("missing","No")}</td>' for r in ROLE_LBL)+"</tr>" for n,roles,_ in PERMS)
    s._mtitle="Access"
    return A.shell(s,u,"access",f'<h2>Role-based access</h2><p>Enforced on the server. Every change is written to the audit log.</p><div class="box tw"><table class=lt><thead><tr><th>Permission</th>'+"".join(f"<th>{v}</th>" for v in ROLE_LBL.values())+f'</tr></thead>{rs}</table></div>')
def pg_audit(s,u,q):
    act=q.get("a",[""])[0][:40]; who=q.get("u",[""])[0]
    with A.db() as c:
        un=L.users(c); sql="SELECT * FROM audit WHERE 1=1"; ar=[]
        if act: sql+=" AND action LIKE ?"; ar.append("%"+act+"%")
        if who.isdigit(): sql+=" AND user_id=?"; ar.append(int(who))
        rs=c.execute(sql+" ORDER BY id DESC LIMIT 300",ar).fetchall()
        acts=[r[0] for r in c.execute("SELECT DISTINCT action FROM audit ORDER BY action")]
    tr="".join(f'<tr><td>{dt.datetime.fromtimestamp(r["ts"]).strftime("%m/%d %I:%M %p")}</td><td>{esc(un.get(r["user_id"],"system"))}</td><td><code>{esc(r["action"])}</code></td><td>{esc(r["detail"])[:200]}</td></tr>' for r in rs)
    opts="".join(f'<option {"selected" if a==act else ""}>{esc(a)}</option>' for a in acts); uo="".join(f'<option value={i} {"selected" if str(i)==who else ""}>{esc(n)}</option>' for i,n in un.items())
    s._mtitle="Audit log"
    return A.shell(s,u,"audit",f'<h2>Audit log</h2><p>Admin only. The last 300 matching actions. Passwords are never logged.</p><form class="f inlf" method=get><label>Action <select name=a><option value="">All</option>{opts}</select></label><label>User <select name=u><option value="">All</option>{uo}</select></label><button>Filter</button></form><div class="box tw"><table class=lt><thead><tr><th>When</th><th>User</th><th>Action</th><th>Detail</th></tr></thead>{tr or "<tr><td colspan=4 class=empty>No entries.</td></tr>"}</table></div>')
# ================= Advancement pipeline =================
def pg_advancement(s,u):
    B=A.G["BASE"]; sc,meta,am=scouts()
    with A.db() as c: dl={r["bsa_id"]:r["deadline"] for r in c.execute("SELECT * FROM eagle_deadline")}
    order=["None"]+RANKS; rk={r:0 for r in order}
    for x in sc: rk[x["rank"]]+=1
    def cd(bid):
        d=dl.get(bid)
        if not d: return '<span class=meta>not set</span>'
        n=(dt.date.fromisoformat(d)-TODAY()).days
        if n<0: return L.pill("expired","Passed")
        st="expired" if n<180 else ("expiring" if n<365 else "current")
        return L.pill(st,f"{n//30} mo ({n} days)")
    tr=""
    for x in sorted(sc,key=lambda x:(-order.index(x["rank"]),x["name"])):
        tr+=f'<tr><td><b>{esc(x["name"])}</b><br><small>{esc(x["patrol"])}</small></td><td>{esc(x["rank"])}</td><td>{x["mbs"]}</td><td>{x["eagle_req"]}/13</td><td>{cd(x["id"])}</td><td><form class=inl method=post action="{B}/leaders/advancement/{esc(x["id"])}">{A.hidden_csrf(s)}<input type=date name=d aria-label="Eagle deadline (18th birthday)" style="width:9.5em"><button>Set</button></form></td></tr>'
    ch=chart(bars("Scouts by current rank",order,[rk[r] for r in order],"#38d6ff",False),280)
    s._mtitle="Advancement"
    return A.shell(s,u,"advancement",f'''<h2>Advancement pipeline</h2><p>Current rank and merit badges from the Scoutbook advancement export. <b>Eagle deadline countdown:</b> a leader enters the Scout's 18th birthday (the Eagle deadline) from Scoutbook. The portal stores only that date and shows only the countdown. No date of birth is displayed, and none is in the uploaded exports.</p>{L.asof(meta)}{L.asof(am) if am else ""}
<div class=kpis><div class=kpi data-k=info><b>{len(sc)}</b><span>Scouts</span></div><div class=kpi data-k=ok><b>{rk["Life"]+rk["Star"]}</b><span>Star / Life</span></div><div class=kpi data-k=warn><b>{sum(1 for x in sc if x["eagle_req"]>=7)}</b><span>7+ Eagle-req MBs</span></div><div class=kpi data-k=mute><b>{len(dl)}</b><span>Deadlines entered</span></div></div>
<div class=lcardl>{ch}</div><div class="box tw"><table class=lt><thead><tr><th>Scout</th><th>Rank</th><th>MBs</th><th>Eagle-req</th><th>Eagle countdown</th><th>Set deadline</th></tr></thead>{tr or "<tr><td colspan=6 class=empty>Upload the Scoutbook scouts + advancement CSVs on the Scoutbook data page.</td></tr>"}</table></div>{EC_JS.replace("{B}",str(B))}''')
# ================= Recruiting / retention / recharter =================
def pg_recruiting(s,u):
    B=A.G["BASE"]; sc,meta,_=scouts(); rd,rdays=recharter(); py={}
    for x in sc:
        if x["joined"]:
            d=dt.date.fromisoformat(x["joined"]); y=d.year if d.month>=9 else d.year-1; py[y]=py.get(y,0)+1
    ys=list(range(min(py),max(py)+1)) if py else []
    ten={"<1 yr":0,"1-2 yrs":0,"2-3 yrs":0,"3+ yrs":0}
    for x in sc:
        if x["joined"]:
            t=(TODAY()-dt.date.fromisoformat(x["joined"])).days/365.25; ten["<1 yr" if t<1 else "1-2 yrs" if t<2 else "2-3 yrs" if t<3 else "3+ yrs"]+=1
    gr={}
    for r in rows("scouts")[0]: g=r.get("School Grade") or "?"; gr[g]=gr.get(g,0)+1
    tl={"title":{"text":"New Scouts joined per program year (Sep-Aug)","textStyle":{"color":"#7fe3ff","fontSize":13}},"tooltip":{"trigger":"axis"},"grid":{"left":8,"right":16,"top":40,"bottom":8,"containLabel":True},"xAxis":{"type":"category","data":[f"{y}-{str(y+1)[2:]}" for y in ys],"axisLabel":{"color":"#cfe3f5"}},"yAxis":{"type":"value","axisLabel":{"color":"#9fb3c8"},"splitLine":{"lineStyle":{"color":"rgba(159,179,200,.15)"}}},"series":[{"type":"line","smooth":True,"areaStyle":{"opacity":.15},"data":[py.get(y,0) for y in ys],"itemStyle":{"color":"#38d6ff"},"label":{"show":True,"color":"#e8f1fa"}}]}
    rc=L.pill("expired" if rdays is not None and rdays<30 else "expiring" if rdays is not None and rdays<90 else "current",f"{rdays} days") if rdays is not None else L.pill("missing","unknown")
    s._mtitle="Recruiting"
    return A.shell(s,u,"recruiting",f'''<h2>Recruiting, retention &amp; recharter</h2><p>Based on current-roster join dates. <b>Departed Scouts are not in the export</b>, so this is a survivorship view: retention shows how long current Scouts have stayed, not a drop-out rate.</p>{L.asof(meta)}
<div class=kpis><div class=kpi data-k=info><b>{len(sc)}</b><span>Scouts on roster</span></div><div class=kpi data-k=ok><b>{py.get(TODAY().year if TODAY().month>=9 else TODAY().year-1,0)}</b><span>Joined this program year</span></div><div class=kpi data-k=warn><b>{rc}</b><span>Recharter: registrations expire {esc(rd or "n/a")}</span></div></div>
<div class=lgrid><div class=lcardl>{chart(tl,280)}</div><div class=lcardl>{chart(bars("Tenure of current Scouts",list(ten),list(ten.values()),"#10b981",False),280)}</div><div class=lcardl>{chart(bars("By school grade",sorted(gr),[gr[g] for g in sorted(gr)],"#3b82f6",False),280)}</div></div>
<p class=meta>Recharter date is the unit registration expiration shown on the Trained Leader report. Confirm it with the council.</p>{EC_JS.replace("{B}",str(B))}''')
# ================= Succession =================
def pg_succession(s,u):
    B=A.G["BASE"]; ad=[r for r in rows("leaders")[0] if r.get("Role Group")=="Adult" and r.get("Position") not in ("Parent","","Unit Scouting Rep")]
    pos={}
    for r in ad: pos.setdefault(r["Position"],[]).append(r["Name"])
    with A.db() as c: sv={r["position"]:r for r in c.execute("SELECT * FROM succession")}
    tr=""
    for p,ns in sorted(pos.items()):
        x=sv.get(p); rd=x["readiness"] if x else ""
        opt="".join(f'<option {"selected" if o==rd else ""}>{o}</option>' for o in ("","Ready now","Ready in 1 year","Developing","No successor"))
        st={"Ready now":"current","Ready in 1 year":"expiring","Developing":"expiring","No successor":"expired"}.get(rd,"missing")
        tr+=f'<tr><td><b>{esc(p)}</b></td><td>{esc(", ".join(ns))}</td><td>{L.pill(st,rd or "Not set")}</td><td><form class="inl f2" method=post action="{B}/leaders/succession">{A.hidden_csrf(s)}<input type=hidden name=position value="{esc(p)}"><input name=successor value="{esc(x["successor"] if x else "")}" placeholder="Successor" maxlength=80><select name=readiness>{opt}</select><input name=notes value="{esc(x["notes"] if x else "")}" placeholder="Notes" maxlength=200><button>Save</button></form></td></tr>'
    nos=sum(1 for p in pos if not sv.get(p) or sv[p]["readiness"] in ("","No successor"))
    s._mtitle="Succession"
    return A.shell(s,u,"succession",f'<h2>Succession planning</h2><p>Every registered adult position from Who\'s Who, the current incumbent(s), and a planned successor. Successors and readiness are entered by the committee.</p><div class=kpis><div class=kpi data-k=info><b>{len(pos)}</b><span>Positions</span></div><div class=kpi data-k=bad><b>{nos}</b><span>No successor planned</span></div></div><div class="box tw"><table class=lt><thead><tr><th>Position</th><th>Incumbent</th><th>Readiness</th><th>Plan</th></tr></thead>{tr or "<tr><td colspan=4 class=empty>Upload the Who&#39;s Who positions CSV.</td></tr>"}</table></div>')
# ================= Campout readiness / two-deep =================
def pg_readiness(s,u,q):
    B=A.G["BASE"]; reg,_,rec=tracker(); sel=set(q.get("a",[])); acts=set(q.get("act",[])) or {"Campout"}
    with A.db() as c: evs=c.execute("SELECT id,title,start FROM events WHERE substr(start,1,10)>=? AND category IN ('campout','service','other') ORDER BY start LIMIT 20",(TODAY().isoformat(),)).fetchall()
    ev=q.get("ev",[""])[0]
    eo="".join(f'<option value={e["id"]} {"selected" if str(e["id"])==ev else ""}>{esc(e["start"][:10])} {esc(e["title"])}</option>' for e in evs)
    chk="".join(f'<label class=ck><input type=checkbox name=a value="{l["id"]}" {"checked" if str(l["id"]) in sel else ""}> {esc(l["name"])}</label>' for l in reg)
    ac="".join(f'<label class=ck><input type=checkbox name=act value="{a}" {"checked" if a in acts else ""}> {a}</label>' for a,_ in L.READY)
    res=""
    if sel:
        att=[l for l in reg if str(l["id"]) in sel]; ok=lambda l,k: L.tstatus(rec.get(l["id"],{}).get(k))[0] in ("current","expiring")
        chks=[("Two-deep: 2+ registered adults with current YPT",sum(1 for l in att if ok(l,"SYT"))>=2,", ".join(l["name"] for l in att if not ok(l,"SYT")) or "")]
        need={"Campout":[("HazWx","Hazardous Weather")],"Water":[("SSD","Safe Swim Defense"),("SafetyAfloat","Safety Afloat")],"Climbing":[("ClimbOn","Climb On Safely")],"Shooting":[],"High adventure":[("WFA","Wilderness First Aid"),("CPR","CPR/AED")]}
        for a in acts:
            for k,n in need.get(a,[]): chks.append((f"{a}: at least one adult with {n}",any(ok(l,k) for l in att),""))
            if a=="Shooting": chks.append(("Shooting: certified Range Safety Officer / instructor present",None,"Not tracked in Scoutbook exports; confirm manually."))
            if a=="Climbing": chks.append(("Climbing: qualified climbing instructor present",None,"Confirm manually."))
        chks.append(("All attending adults: current Annual Health & Medical Record",None,"Adult AHMR dates are not in the exports; confirm manually."))
        res="<div class=box><ul class=dl>"+"".join(f'<li>{L.pill("current","PASS") if r is True else (L.pill("expired","FAIL") if r is False else L.pill("missing","CHECK"))} {esc(t)}{" <span class=meta>("+esc(n)+")</span>" if n else ""}</li>' for t,r,n in chks)+"</ul></div>"
    s._mtitle="Readiness"
    return A.shell(s,u,"readiness",f'<h2>Campout readiness &amp; two-deep checker</h2><p>Choose the outing, the activities, and the registered adults attending. Checks use the Training Tracker (current or expiring counts). Nothing is saved.</p><form class=f method=get><label>Outing <select name=ev><option value="">(optional)</option>{eo}</select></label><fieldset><legend>Activities</legend>{ac}</fieldset><fieldset><legend>Adults attending</legend><div class=ckg>{chk}</div></fieldset><button>Check readiness</button></form>{res}')
# ================= My Action Items =================
def my_name(u):
    with A.db() as c: m=A.setting(c,f"sbname:{u['id']}")
    if m: return m
    d=u["display"].split(); names={r.get("Name","") for r in rows("ypt")[0]}|{r.get("Name","") for r in rows("leaders")[0]}
    for n in names:
        p=n.split()
        if len(d)>1 and len(p)>1 and p[-1].lower()==d[-1].lower() and p[0][0].lower()==d[0][0].lower(): return n
    return ""
def action_items(u):
    me=my_name(u); out=[]
    if me:
        reg,_,rec=tracker(); l=next((x for x in reg if x["name"]==me),None)
        if l:
            nm=dict((k,n) for k,n,_ in L.TCODES)
            for k,(st,d) in req_status(l["name"],rec.get(l["id"],{})).items():
                if st in ("expired","expiring","missing"): out.append(("Training",f"{nm.get(k,k)} (required) {st}"+(" ("+d+")" if d else ""),st))
        for r in trained_leader_rows():
            if r["name"]==me and r["out"]: out.append(("Training",f"Position training: {len(r['out'])} course(s) outstanding",'expiring'))
        for r in followups()[0]:
            if r.get("Name")==me: out.append(("Follow-up",r.get("Category","")+": "+r.get("Detail","")[:120],"missing"))
    return me,out
def pg_myitems(s,u,msg=""):
    B=A.G["BASE"]; me,it=action_items(u)
    li="".join(f'<li>{L.pill(st,k)} {esc(t)}</li>' for k,t,st in it) or '<li class=empty>Nothing outstanding. Nice work.</li>'
    link=f'<form class="f inlf" method=post action="{B}/leaders/my/link">{A.hidden_csrf(s)}<label>My name as it appears in Scoutbook <input name=n value="{esc(me)}" maxlength=80></label><button>Save</button></form>'
    s._mtitle="My items"; ks={L.mbc_norm(x) for x in (me,u["display"]) if x}
    with A.db() as c: mb=sorted(r["badge"] for r in c.execute("SELECT l.name,m.badge FROM mbc m JOIN mleaders l ON l.id=m.leader_id") if L.mbc_norm(r["name"]) in ks)
    mbh=f'<p class=meta>Merit badges I counsel ({len(mb)}): <b>{esc(", ".join(mb)) if mb else "none recorded"}</b> · <a href="{B}/leaders/mbc">MB Counselors</a></p>'
    return A.shell(s,u,"my",f'<h2>My action items</h2><p>Your own training renewals, outstanding position courses and follow-up items.</p>{msg}<p class=meta>Matched Scoutbook record: <b>{esc(me or "none")}</b></p>{mbh}<div class=box><ul class=dl>{li}</ul></div><details class=box><summary>Fix the match</summary>{link}</details>')
# ================= Committee meeting kit =================
def agenda(mdate):
    yc,_=ypt_counts(); yes,no=position_trained(); fu,_=followups(); rd,rdays=recharter()
    with A.db() as c:
        done={r["k"] for r in c.execute("SELECT k FROM followup")}
        ev=c.execute("SELECT * FROM events WHERE substr(start,1,10) BETWEEN ? AND ? ORDER BY start",(mdate,(dt.date.fromisoformat(mdate)+dt.timedelta(days=60)).isoformat())).fetchall()
        mins=c.execute("SELECT title,date FROM docs WHERE section='committee' AND category LIKE '%inute%' ORDER BY date DESC LIMIT 1").fetchone()
        sp=c.execute("SELECT COALESCE(SUM(cents),0),COUNT(*) FROM receipts WHERE substr(date,1,4)=?",(mdate[:4],)).fetchone()
    adv,_=rows("advancement"); since=(dt.date.fromisoformat(mdate)-dt.timedelta(days=31)).isoformat(); recent=0
    for a in adv:
        d=L._date(a.get("Date Completed",""))
        if d and d>=since and a.get("Advancement Type") in ("Rank","Merit Badges"): recent+=1
    cats={}
    for r in fu:
        if L.fkey(r) not in done: cats[r["Category"]]=cats.get(r["Category"],0)+1
    S=[("1. Opening and welcome",["Call to order, attendance (two committee members minimum for business)"]),
       ("2. Approval of previous minutes",[("Last minutes on file: "+mins["title"]+" ("+mins["date"]+")") if mins else "No minutes uploaded yet in Committee docs"]),
       ("3. Treasurer's report",[f"Receipts logged in portal for {mdate[:4]}: {L.money(sp[0])} across {sp[1]} receipt(s)" if sp[1] else "No receipts logged in the portal. Treasurer to report from the troop books."]),
       ("4. Advancement",[f"{recent} rank/merit badge completions recorded in the last 31 days (Scoutbook export)","Upcoming Boards of Review and Courts of Honor"]),
       ("5. Training and Youth Protection",[f"YPT: {yc['current']} current, {yc['expiring']} expiring within 90 days, {yc['expired']} expired (registered adults)",f"Position-trained: {len(yes)} of {len(yes|no)}"]),
       ("6. Membership and recharter",[f"Unit charter (recharter) date {rd}, {rdays} days out" if rd else "Recharter date unknown"]),
       ("7. Outdoor program (next 60 days)",[f"{e['start'][:10]}: {e['title']}" for e in ev] or ["No events on the calendar"]),
       ("8. Old business (follow-ups from last minutes)",["",""]),
       ("9. Data follow-up",[f"{k}: {v} open" for k,v in sorted(cats.items(),key=lambda kv:-kv[1])] or ["All clear"]),
       ("10. New business",["",""]),("11. Adjourn",["Next meeting date: ________"])]
    return S
def pg_meeting(s,u,q):
    B=A.G["BASE"]; d=L._date(q.get("d",[""])[0]) or TODAY().isoformat(); S=agenda(d)
    if q.get("fmt",[""])[0]=="pdf":
        p=P.PDF("Committee Meeting Agenda","Meeting date "+dt.date.fromisoformat(d).strftime("%A, %B %d, %Y"),source="portal data + Scoutbook exports",asof=sources("snapshot")[1])
        yc,_=ypt_counts(); p.kpis([("YPT current",yc["current"],P.OK),("YPT expired",yc["expired"],P.BAD),("Recharter (days)",recharter()[1] or "n/a",P.CYAN)])
        for t,items in S:
            p.h2(t)
            for it in items: p.ensure(16); p.text(48,p.y+9,"-" if it else "",9); (p.text(58,p.y+9,it[:110],9) if it else p.line(58,p.y+11,p.W-36,p.y+11,(200,205,212),.5)); p.y+=15
        p.h2("Notes"); [p.line(36,p.y+14+i*18,p.W-36,p.y+14+i*18,(200,205,212),.5) for i in range(6)]; p.y+=110; p.source_line()
        with A.db() as c: A.audit(c,u["id"],"agenda_pdf",d)
        return s.send(200,p.output(),"application/pdf",hdr=[("Content-Disposition",f'inline; filename="T456_Committee_Agenda_{d}.pdf"'),("Cache-Control","no-store")])
    body="".join(f'<h3>{esc(t)}</h3><ul class=dl>'+"".join(f"<li>{esc(i) or '&nbsp;'}</li>" for i in items)+"</ul>" for t,items in S)
    s._mtitle="Meeting kit"
    return A.shell(s,u,"meeting",f'<h2>Committee meeting kit</h2><p>The agenda builds itself from live portal data. Pick the meeting date, review it, then download the PDF.</p><form class="f inlf" method=get><label>Meeting date <input type=date name=d value="{d}"></label><button>Build agenda</button> <a class=csvb href="?d={d}&fmt=pdf">&#128196; Agenda PDF</a> <a class=csvb href="{B}/leaders/reports/snapshot?fmt=pdf">&#128196; Snapshot PDF</a> <a class=csvb href="{B}/leaders/templates">Minutes template</a></form><div class=box>{body}</div>')
# ================= Annual planner =================
PCATS=["meeting","campout","service","PLC","other"]
def pg_planner(s,u,q,msg=""):
    B=A.G["BASE"]; t=TODAY(); py=int(q.get("y",[t.year if t.month>=9 else t.year-1])[0]); a,b=f"{py}-09-01",f"{py+1}-08-31"
    with A.db() as c:
        pl=c.execute("SELECT * FROM plan WHERE start BETWEEN ? AND ? ORDER BY start",(a,b)).fetchall()
        ev=c.execute("SELECT id,title,start,category FROM events WHERE substr(start,1,10) BETWEEN ? AND ? ORDER BY start",(a,b)).fetchall()
    can=u["role"] in A.LEADER; months=[]
    for i in range(12):
        m=(9+i-1)%12+1; y=py if m>=9 else py+1; k=f"{y}-{m:02d}"
        its="".join(f'<li class="{"pub" if p["event_id"] else "draft"}">{esc(p["start"][8:10])} {esc(p["title"])} '+(f'<form class=inl method=post action="{B}/leaders/planner/{p["id"]}/{"unpublish" if p["event_id"] else "publish"}">{A.hidden_csrf(s)}<button class=mini>{"Unpublish" if p["event_id"] else "Publish"}</button></form><form class=inl method=post action="{B}/leaders/planner/{p["id"]}/delete" onsubmit="return confirm(\'Delete?\')">{A.hidden_csrf(s)}<button class=mini>&times;</button></form>' if can else "")+"</li>" for p in pl if p["start"][:7]==k)
        evs="".join(f'<li class=cal>{esc(e["start"][8:10])} {esc(e["title"])}</li>' for e in ev if e["start"][:7]==k and not any(p["event_id"]==e["id"] for p in pl))
        months.append(f'<div class=pm><h4>{dt.date(y,m,1).strftime("%b %Y")}</h4><ul>{its}{evs}</ul></div>')
    co="".join(f"<option>{x}</option>" for x in PCATS)
    add=f'<details class=box open><summary><b>+ Plan an event</b></summary><form class=f method=post action="{B}/leaders/planner/new">{A.hidden_csrf(s)}<label>Title <input name=title required maxlength=120></label><label>Start <input type=date name=start required></label><label>End <input type=date name=end></label><label>Location <input name=location maxlength=120></label><label>Type <select name=category>{co}</select></label><label>Public description <input name=notes maxlength=300 placeholder="No names or personal info: this goes on the public calendar"></label><button>Add as draft</button></form></details>' if can else '<p class=meta>Only Admin and SM/ASM roles can edit the planner.</p>'
    s._mtitle="Planner"
    return A.shell(s,u,"planner",f'''<h2>Annual planner {py}-{str(py+1)[2:]}</h2><p>Plan the program year. <b>Drafts</b> stay leader-only. <b>Publish</b> puts the item on the public calendar and its .ics feed. Keep titles and descriptions free of names and personal info.</p>{msg}
<p><a href="?y={py-1}">&larr; {py-1}-{str(py)[2:]}</a> · <a href="?y={py+1}">{py+1}-{str(py+2)[2:]} &rarr;</a> · <span class=legendi><i class=draft></i>Draft <i class=pub></i>Published <i class=cal></i>Already on calendar</span></p>{add}<div class=pgrid>{"".join(months)}</div>''')
PII_RX=re.compile(r"\b[A-Z][a-z]+ [A-Z][a-z]{2,}\b")
def planner_post(s,u,path,f):
    if u["role"] not in A.LEADER: return s.send(403,"Forbidden","text/plain") or True
    m=re.fullmatch(r"/leaders/planner/(new|\d+)(?:/(publish|unpublish|delete))?",path)
    if not m: return False
    with A.db() as c:
        if m.group(1)=="new":
            st=L._date(f.get("start","")); en=L._date(f.get("end","")) or st; ti=str(f.get("title","")).strip()[:120]
            if not st or not ti: return pg_planner(s,u,{},'<p class=err>Title and start date are required.</p>') or True
            c.execute("INSERT INTO plan(title,start,end,allday,location,category,notes,created_by,updated) VALUES(?,?,?,?,?,?,?,?,?)",(ti,st,en,1,str(f.get("location",""))[:120],f.get("category") if f.get("category") in PCATS else "other",str(f.get("notes",""))[:300],u["id"],int(time.time())))
            A.audit(c,u["id"],"plan_add",ti); y=int(st[:4]) if int(st[5:7])>=9 else int(st[:4])-1
            return A.redirect(s,f"/leaders/planner?y={y}") or True
        p=c.execute("SELECT * FROM plan WHERE id=?",(int(m.group(1)),)).fetchone()
        if not p: return A.redirect(s,"/leaders/planner") or True
        act=m.group(2); y=int(p["start"][:4]) if int(p["start"][5:7])>=9 else int(p["start"][:4])-1
        if act=="publish" and not p["event_id"]:
            txt=p["title"]+" "+p["notes"]+" "+p["location"]
            if PII_RX.search(p["notes"] or ""): return pg_planner(s,u,{"y":[y]},'<p class=err>That description looks like it contains a person\'s name. Remove it before publishing to the public calendar.</p>') or True
            eid=c.execute("INSERT INTO events(title,start,end,allday,location,description,category,created_by,updated) VALUES(?,?,?,?,?,?,?,?,?)",(p["title"],p["start"],p["end"] or p["start"],1,p["location"],p["notes"],p["category"],u["id"],int(time.time()))).lastrowid
            c.execute("UPDATE plan SET event_id=? WHERE id=?",(eid,p["id"])); A.audit(c,u["id"],"plan_publish",f"#{p['id']} -> event {eid}")
        elif act=="unpublish" and p["event_id"]:
            c.execute("DELETE FROM events WHERE id=?",(p["event_id"],)); c.execute("UPDATE plan SET event_id=NULL WHERE id=?",(p["id"],)); A.audit(c,u["id"],"plan_unpublish",str(p["id"]))
        elif act=="delete":
            if p["event_id"]: c.execute("DELETE FROM events WHERE id=?",(p["event_id"],))
            c.execute("DELETE FROM plan WHERE id=?",(p["id"],)); A.audit(c,u["id"],"plan_delete",str(p["id"]))
    return A.redirect(s,f"/leaders/planner?y={y}") or True
# ================= Weekly digest preview (disabled) =================
def pg_digest(s,u):
    me,it=action_items(u); yc,_=ypt_counts(); fu,_=followups(); rd,rdays=recharter()
    with A.db() as c:
        ev=c.execute("SELECT title,start FROM events WHERE substr(start,1,10) BETWEEN ? AND ? ORDER BY start",(TODAY().isoformat(),(TODAY()+dt.timedelta(days=14)).isoformat())).fetchall()
        done={r["k"] for r in c.execute("SELECT k FROM followup")}
    mail=f'''<div class=digest><p class=meta>Subject: Troop 456 leader digest for the week of {TODAY().strftime("%b %d, %Y")}</p><p>Hi {esc(u["display"].split()[0])},</p>
<h4>Your items ({len(it)})</h4><ul>{"".join(f"<li>{esc(k)}: {esc(t)}</li>" for k,t,_ in it) or "<li>Nothing outstanding.</li>"}</ul>
<h4>Next two weeks</h4><ul>{"".join(f"<li>{esc(e['start'][:10])} {esc(e['title'])}</li>" for e in ev) or "<li>No events.</li>"}</ul>
<h4>Troop health</h4><ul><li>YPT (registered adults): {yc["current"]} current, {yc["expiring"]} expiring, {yc["expired"]} expired</li><li>Follow-up items open: {sum(1 for r in fu if L.fkey(r) not in done)}</li><li>Recharter: {rdays if rdays is not None else "?"} days</li></ul><p>Yours in Scouting,<br>Troop 456 Adult Leader Portal</p></div>'''
    s._mtitle="Digest"
    return A.shell(s,u,"digest",f'<h2>Weekly digest preview</h2><div class=tmpban style="background:#334155;border-color:#64748b">&#128274; Sending is <b>DISABLED</b>. This page only previews what a weekly email would contain. The portal has no email sending code.</div>{mail}')
# ================= Field Notes (egg list) =================
EGGS=[("Gilwell parade","Type gilwell anywhere, or click the &#9884; in the portal header"),("Wood Badge beads","Triple-click the troop badge logo in the top banner"),("Back to Gilwell","Footer button: plays a short synthesized tune while the critters dance"),
 ("1927 sepia mode","Type 1927 (type it again to turn it off)"),("Morse campfire","Click the campfire in the footer: it flashes BE PREPARED in Morse (with tones)"),("Knot of the day","Dashboard card: a different knot each day"),
 ("Night mode","Automatic after 9 PM local time. The owl hoots once after your first click (never before you interact)"),("High-adventure patches","Konami code: &uarr; &uarr; &darr; &darr; &larr; &rarr; &larr; &rarr; B A"),
 ("Lost hiker","Once a week a tiny hiker wanders the map. Click him to reveal the Scout Law"),("Kudu horn","Type kudu"),("Critter tooltips","Hover or tap any patrol critter"),("Critter toggle","Sidebar &rarr; Critters on/off (respected by every egg). Reduced-motion settings are always honored")]
def pg_fieldnotes(s,u):
    s._mtitle="Field Notes"
    return A.shell(s,u,"fieldnotes",'<h2>Field Notes</h2><p>Private to the Adult Leader Portal. Every easter egg and its trigger. All art and sounds are original and synthesized in the browser. No audio plays until you interact with the page.</p><div class="box tw"><table class=lt><thead><tr><th>Egg</th><th>Trigger</th></tr></thead>'+"".join(f"<tr><td><b>{a}</b></td><td>{b}</td></tr>" for a,b in EGGS)+"</table></div>")
# ================= router =================
def route(s,u,path,method,q,f):
    B=A.G["BASE"]
    if not allowed(u,path,method):
        with A.db() as c: A.audit(c,u["id"],"access_denied",f"{method} {path}")
        return s.send(403,A.G["page"]("Adult Leaders","<h2>Not permitted</h2><p>Your role doesn't allow this action. Ask an admin to see the access matrix.</p>"),hdr=[("Cache-Control","no-store")]) or True
    if path=="/leaders/reports": return pg_reports(s,u) or True
    m=re.fullmatch(r"/leaders/reports/(\w+)",path)
    if m and m.group(1) in REPORTS: return report(s,u,m.group(1),q) or True
    m=re.fullmatch(r"/leaders/export/(\w+)\.csv",path)
    if m and m.group(1) in EXPORTS:
        with A.db() as c: A.audit(c,u["id"],"export_csv",m.group(1))
        EXP_WHO[0]=(q.get("who",["leaders"])[0] if q.get("who",["leaders"])[0] in ("leaders","parents","all") else "leaders")
        return csv_resp(s,m.group(1),EXPORTS[m.group(1)]()) or True
    if path=="/leaders/assets/echarts-5.5.1.min.js":
        return s.send(200,open(os.path.join(os.path.dirname(__file__),"vendor","echarts-5.5.1.min.js"),"rb").read(),"application/javascript",hdr=[("Cache-Control","private, max-age=604800")]) or True
    if path=="/leaders/advancement" and method=="GET": return pg_advancement(s,u) or True
    m=re.fullmatch(r"/leaders/advancement/(\d+)",path)
    if m and method=="POST":
        d=L._date(str(f.get("d","")))
        with A.db() as c:
            if d: c.execute("INSERT OR REPLACE INTO eagle_deadline VALUES(?,?,?,?)",(m.group(1),d,u["id"],int(time.time())))
            A.audit(c,u["id"],"eagle_deadline_set","scout "+m.group(1)[-3:].rjust(6,"*"))
        return A.redirect(s,"/leaders/advancement") or True
    if path=="/leaders/recruiting": return pg_recruiting(s,u) or True
    if path=="/leaders/succession":
        if method=="POST":
            with A.db() as c:
                c.execute("INSERT OR REPLACE INTO succession VALUES(?,?,?,?,?)",(str(f.get("position",""))[:80],str(f.get("successor",""))[:80],str(f.get("readiness",""))[:30],str(f.get("notes",""))[:200],int(time.time()))); A.audit(c,u["id"],"succession_edit",str(f.get("position",""))[:80])
            return A.redirect(s,"/leaders/succession") or True
        return pg_succession(s,u) or True
    if path=="/leaders/readiness" or path.startswith("/leaders/readiness/"): return A.redirect(s,"/leaders/reports") or True   # Campout Readiness retired 2026-10-20 (code/data kept, hidden)
    if path=="/leaders/my": return pg_myitems(s,u) or True
    if path=="/leaders/my/link" and method=="POST":
        with A.db() as c: c.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",(f"sbname:{u['id']}"," ".join(str(f.get("n","")).split())[:80])); A.audit(c,u["id"],"my_link","")
        return A.redirect(s,"/leaders/my") or True
    if path=="/leaders/meeting": return pg_meeting(s,u,q) or True
    if path=="/leaders/planner" and method=="GET": return pg_planner(s,u,q) or True
    if path.startswith("/leaders/planner/") and method=="POST": return planner_post(s,u,path,f)
    if path=="/leaders/digest": return pg_digest(s,u) or True
    if path=="/leaders/audit": return pg_audit(s,u,q) or True
    if path=="/leaders/access": return pg_access(s,u) or True
    if path=="/leaders/fieldnotes": return pg_fieldnotes(s,u) or True
    if path=="/leaders/help":
        import guide; s._mtitle="Help / FAQ"; return A.shell(s,u,"help",guide.html_page(B)) or True
    if path=="/leaders/help.pdf":
        f=os.path.join(os.path.dirname(os.path.abspath(__file__)),"guide","T456_Leader_Portal_Guide.pdf")
        return s.send(200,open(f,"rb").read(),"application/pdf",hdr=[("Content-Disposition",'inline; filename="T456_Leader_Portal_Guide.pdf"'),("Cache-Control","no-store")]) or True
    return False
