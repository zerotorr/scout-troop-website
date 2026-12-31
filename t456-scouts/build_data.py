"""Build T456 scout-portal JSON from Troop 456 Scoutbook exports (t456-site/data/seed)."""
import csv, json, re, glob, datetime as dt
from pathlib import Path
SEED = Path.home()/"apps/t456-site/data/seed"; SB = SEED/"scoutbook"; OUT = Path(__file__).parent/"data"
def rows(p): return [{k.strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(open(p, encoding="utf-8-sig"))]
latest = lambda pat: sorted(glob.glob(str(SB/pat)))[-1]
scf, adf = latest("Troop_0456_B_scouts_*.csv"), latest("Troop0456B_Advancement_*.csv")
sc = [s for s in rows(scf) if s["Patrol Name"] != "Inactive"]
def nm(f, l): return f"{f} {l[:1]}."
ids = {s["BSA Member ID"]: nm(s["Nickname"] or s["First Name"], s["Last Name"]) for s in sc}
RO = ["Scout", "Tenderfoot", "Second Class", "First Class", "Star", "Life", "Eagle"]
RMAP = {"Scout Rank": "Scout", "Tenderfoot Rank": "Tenderfoot", "Second Class Rank": "Second Class", "First Class Rank": "First Class", "Star Scout Rank": "Star", "Life Scout Rank": "Life", "Eagle Scout Rank": "Eagle"}
ad = rows(adf); rank = {}; done = set()
for r in ad:
    i = r["BSA Member ID"]
    if i not in ids: continue
    if r["Advancement Type"] == "Rank" and r["Advancement"] in RMAP and (r["Awarded"] == "True" or r["Approved"] == "True"):
        k = RMAP[r["Advancement"]]
        if RO.index(k) > RO.index(rank.get(i, "Scout")) or i not in rank: rank[i] = k
    m = re.match(r"(Scout|Tenderfoot|Second Class|First Class) Rank Requirements$", r["Advancement Type"])
    if m and r["Date Completed"]: done.add((i, m.group(1), r["Advancement"].lower()))
asof = re.search(r"_(\d{8})\.csv$", adf).group(1); asof = f"{asof[:4]}-{asof[4:6]}-{asof[6:]}"
T = json.load(open(OUT/"_template_sessions.json")); S = []
for s in T["sessions"]:
    items = []; who = set()
    for it in s["items"]:
        need = sorted(n for i, n in ids.items() if (i not in rank or RO.index(rank[i]) < RO.index(it["rank"])) and (i, it["rank"], it["code"].lower()) not in done)
        if need: items.append({**it, "need": need}); who |= set(need)
    if items: S.append({"title": s["title"], "hint": s.get("hint", ""), "youth": s.get("youth", ""), "who": sorted(who), "items": items})
S.sort(key=lambda s: -len(s["who"]))
json.dump({"as_of": asof, "source": Path(adf).name, "sessions": S}, open(OUT/"sessions.json", "w"), indent=1)
json.dump({"as_of": asof, "ranks": {ids[i]: rank.get(i, "No rank yet") for i in ids}}, open(OUT/"ranks.json", "w"), indent=1)
pat = {}
for s in sorted(sc, key=lambda s: ids[s["BSA Member ID"]]):
    if s["Patrol Name"]: pat.setdefault(s["Patrol Name"], []).append(ids[s["BSA Member ID"]])
pos = rows(latest("t456_roster_positions_*.csv")); pl = {}; yl = []
for p in pos:
    if p["Type"] != "YOUTH": continue
    f, *_, l = p["Name"].split(); n = nm(f, l)
    if p["Position"] == "Patrol Leader": pl[p["Patrol"]] = n
    elif p["Position"] and p["Position"] != "Youth Member": yl.append((p["Position"], n))
json.dump({"as_of": Path(scf).name, "patrols": dict(sorted(pat.items())), "pl": pl, "youth_leaders": sorted(set(yl)),
           "unassigned": sum(1 for s in sc if not s["Patrol Name"])}, open(OUT/"patrols.json", "w"), indent=1)
EAGLE = ["Camping","Citizenship in Society","Citizenship in the Community","Citizenship in the Nation","Citizenship in the World","Communication","Cooking","Environmental Science","Sustainability","Family Life","First Aid","Personal Fitness","Personal Management","Emergency Preparedness","Lifesaving","Swimming","Hiking","Cycling"]
tc = [{"name": r["counselor"], "badges": sorted(b.strip() for b in r["badges"].split(";") if b.strip())} for r in rows(SEED/"mbc_counselors.csv") if r.get("t456_adult", "").lower() == "yes"]
_ldr = {}
for r in rows(latest("t456_leaders_*.csv")):
    if r.get("Role Group") == "Adult" and r.get("Name"): _ldr[r["Name"].split()[0].lower()[:4] + " " + r["Name"].split()[-1].lower()] = r["Name"]
_have = {c["name"].split()[0].lower()[:4] + " " + c["name"].split()[-1].lower(): c for c in tc}
for f in ("mbc_area_00000.csv", "mbc_area_00000_extra.csv"):
    if not (SEED/f).exists(): continue
    for r in rows(SEED/f):
        n = r.get("Counselor", "")
        if "," not in n: continue
        l, fn = n.split(",", 1); nick = re.search(r"\((.*?)\)", fn); fn = re.sub(r"\(.*?\)", "", fn).strip()
        k = fn.split()[0].lower()[:4] + " " + l.strip().lower()
        if k not in _ldr: continue
        c = _have.setdefault(k, {"name": f"{(nick.group(1) if nick else fn.split()[0])} {l.strip()}", "badges": []})
        b = re.sub(r"\s*\(AI\)$", "", r.get("Badge", "")).strip()
        if b and b not in c["badges"]: c["badges"] = sorted(c["badges"] + [b])
tc = sorted(_have.values(), key=lambda c: c["name"].split()[-1])
json.dump({"source": "mbc_counselors.csv + T456 adults found in Scoutbook area MBC lists", "counselors": tc, "eagle": EAGLE}, open(OUT/"mbc.json", "w"), indent=1)
with open(OUT/"mbc_area.csv", "w", newline="") as fo:
    w = csv.writer(fo); w.writerow(["Badge", "Counselor", "City"]); seen = set()
    for f in ("mbc_area_00000.csv", "mbc_area_00000_extra.csv"):
        if (SEED/f).exists():
            for r in rows(SEED/f):
                k = (r["Badge"], r["Counselor"])
                if k not in seen: seen.add(k); w.writerow([r["Badge"], r["Counselor"], r.get("City", "")])
print("scouts", len(ids), "ranked", len(rank), "sessions", len(S), "patrols", {k: len(v) for k, v in pat.items()}, "pl", pl, "yl", yl, "tc", len(tc), "asof", asof)

# --- v4: per-scout requirement gaps (Scoutbook advancement export) ---
UP = {"Star": {"1": "Active 4 months as First Class", "2": "Demonstrate Scout spirit", "3": "Earn 6 merit badges (4 Eagle-required)", "4": "6 hours of service (3 conservation)", "5": "Position of responsibility, 4 months", "6": "Personal Safety Awareness", "7": "Scoutmaster conference", "8": "Board of review"},
      "Life": {"1": "Active 6 months as Star", "2": "Demonstrate Scout spirit", "3": "Earn 5 more merit badges (3 Eagle-required)", "4": "6 hours of service (3 conservation)", "5": "Position of responsibility, 6 months", "6": "Teach a skill with the EDGE method", "7": "Scoutmaster conference", "8": "Board of review"},
      "Eagle": {"1": "Active 6 months as Life", "2": "Demonstrate Scout spirit", "3": "Earn 21 merit badges (14 Eagle-required)", "4": "Position of responsibility, 6 months", "5": "Eagle service project", "6": "Scoutmaster conference", "7": "Board of review"}}
CAT = {r: {} for r in RO}
for s in T["sessions"]:
    for it in s["items"]: CAT[it["rank"]][it["code"].lower()] = (it["code"], it["title"])
for r, d in UP.items(): CAT[r] = {k: (k, v) for k, v in d.items()}
# --- v6: full official requirement wording (data/req_text.json, from Scouting America rank requirements) ---
FULL = json.load(open(OUT/"req_text.json"))["ranks"]
for r in ("Star", "Life", "Eagle"): CAT[r] = {k.lower(): (k, v) for k, v in FULL[r].items()}
for r in CAT:
    for c, (code, title) in list(CAT[r].items()):
        if c in FULL.get(r, {}): CAT[r][c] = (code, FULL[r][c])
for s in S:
    for it in s["items"]:
        f = FULL.get(it["rank"], {}).get(it["code"].lower())
        if f: it["text"] = f
json.dump({"as_of": asof, "source": Path(adf).name, "sessions": S}, open(OUT/"sessions.json", "w"), indent=1)
st_ = {}
for r in ad:
    i = r["BSA Member ID"]; m = re.match(r"(Scout|Tenderfoot|Second Class|First Class|Star Scout|Life Scout|Eagle Scout) Rank Requirements$", r["Advancement Type"])
    if i in ids and m and r["Advancement"]:
        k = (i, m.group(1).replace(" Scout", "") if m.group(1) != "Scout" else "Scout", r["Advancement"].lower())
        if r["Approved"] == "True" or r["Awarded"] == "True": st_[k] = "ok"
        elif r["Date Completed"] and st_.get(k) != "ok": st_[k] = "signoff"
def _key(c): m = re.match(r"(\d+)(.*)", c); return (int(m.group(1)), m.group(2)) if m else (99, c)
G = {}
for i, n in ids.items():
    cur = rank.get(i); idx = RO.index(cur) + 1 if cur else 0
    tgt = RO[idx:RO.index("First Class") + 1] if idx <= RO.index("First Class") else RO[idx:idx + 1]
    out = []
    for rk in tgt:
        need, wait = [], []
        for c, (code, title) in sorted(CAT[rk].items(), key=lambda x: _key(x[0])):
            s = st_.get((i, rk, c))
            if s == "ok": continue
            (wait if s == "signoff" else need).append([code, title])
        if need or wait: out.append({"rank": rk, "total": len(CAT[rk]), "need": need, "signoff": wait})
    G[n] = out
json.dump({"as_of": asof, "note": "Scout-First Class requirements can be worked together; Star+ shows the next rank.", "gaps": G}, open(OUT/"gaps.json", "w"), indent=1)

# --- v5: full Star/Life/Eagle gaps for First Class+ scouts, and merit badge progress (merit_badges.json) ---
G = {}
for i, n in ids.items():
    cur = rank.get(i); idx = RO.index(cur) + 1 if cur else 0
    tgt = RO[idx:RO.index("First Class") + 1] if idx <= RO.index("First Class") else RO[idx:]
    out = []
    for rk in tgt:
        need, wait = [], []
        for c, (code, title) in sorted(CAT[rk].items(), key=lambda x: _key(x[0])):
            s = st_.get((i, rk, c))
            if s == "ok": continue
            (wait if s == "signoff" else need).append([code, title])
        if need or wait: out.append({"rank": rk, "total": len(CAT[rk]), "need": need, "signoff": wait})
    G[n] = out
json.dump({"as_of": asof, "note": "Below First Class: Scout-First Class requirements (worked together). First Class and up: all remaining Star, Life and Eagle requirements.", "gaps": G}, open(OUT/"gaps.json", "w"), indent=1)
EFIX = ["Camping", "Citizenship in Society", "Citizenship in the Community", "Citizenship in the Nation", "Citizenship in the World", "Communication", "Cooking", "Family Life", "First Aid", "Personal Fitness", "Personal Management"]
EGRP = [["Emergency Preparedness", "Lifesaving"], ["Environmental Science", "Sustainability"], ["Swimming", "Hiking", "Cycling"]]
ESET = set(EFIX) | {b for g in EGRP for b in g}
def _mbn(s): return re.sub(r"\s+MB$", "", re.sub(r"\s+Merit Badge Requirements$", "", s)).strip()
def _d(s):
    try: return dt.datetime.strptime(s, "%m/%d/%Y").date().isoformat()
    except Exception: return ""
earned, reqs = {}, {}
for r in ad:
    i = r["BSA Member ID"]
    if i not in ids: continue
    if r["Advancement Type"] == "Merit Badges" and r["Advancement"]:
        b = _mbn(r["Advancement"]); ok = r["Approved"] == "True" or r["Awarded"] == "True"
        e = earned.setdefault(i, {}); prev = e.get(b)
        if not prev or (ok and prev["status"] == "pending"):
            e[b] = {"name": b, "date": _d(r["Date Completed"]), "eagle": b in ESET, "status": "awarded" if r["Awarded"] == "True" else "approved" if ok else "pending"}
    elif r["Advancement Type"].endswith(" Merit Badge Requirements") and r["Advancement"] and r["Date Completed"]:
        reqs.setdefault(i, {}).setdefault(_mbn(r["Advancement Type"]), {})[r["Advancement"]] = r["Approved"] == "True" or reqs.get(i, {}).get(_mbn(r["Advancement Type"]), {}).get(r["Advancement"], False)
MB = {}
for i, n in ids.items():
    e = earned.get(i, {}); got = {b for b, v in e.items() if v["status"] != "pending"}
    slots, extra = [b for b in EFIX if b in got], []
    miss = [b for b in EFIX if b not in got]
    for g in EGRP:
        h = [b for b in g if b in got]
        if h: slots.append(h[0]); extra += h[1:]
        else: miss.append(" or ".join(g))
    ereq = len(slots); tot = len(got)
    prog = []
    for b, rq in sorted(reqs.get(i, {}).items()):
        if b in e: continue
        prog.append({"name": b, "eagle": b in ESET, "reqs_done": len(rq), "reqs_approved": sum(rq.values()), "codes": sorted(rq, key=_key)})
    goals = [{"rank": rk, "need_total": t, "need_eagle": ne, "have_total": tot, "have_eagle": min(ereq, ne) if False else ereq,
              "met": tot >= t and ereq >= ne} for rk, t, ne in (("Star", 6, 4), ("Life", 11, 7), ("Eagle", 21, 14))]
    MB[n] = {"earned": sorted(e.values(), key=lambda v: (not v["eagle"], v["name"])), "eagle_count": ereq, "elective_count": tot - ereq,
             "eagle_missing": miss, "in_progress": sorted(prog, key=lambda p: (not p["eagle"], -p["reqs_done"])), "goals": goals}
json.dump({"as_of": asof, "source": Path(adf).name,
           "note": "earned = Scoutbook 'Merit Badges' rows (status awarded/approved/pending = completed but not yet approved, not counted). in_progress = badges with signed requirement rows but no badge row; Scoutbook export has no per-badge requirement totals, so reqs_done is a count, not a %. Eagle count uses one badge per either/or group; extras count as electives.",
           "scouts": MB}, open(OUT/"merit_badges.json", "w"), indent=1)
print("v5 gaps", sum(len(v) for v in G.values()), "mb scouts with earned", sum(1 for v in MB.values() if v["earned"]))

# ---- Awards (Scouts BSA era; Cub Scout awards filtered) ----
CUB = re.compile(r"Cub Scout|Pack Award|Shooting Sports Award -|Grades [1-5]|Whittling|Arrow of Light|Webelos|Tiger|Wolf|Bear|Lion|Den Chief", re.I)
def _awn(s): return re.sub(r"\s+Award Requirements$", "", s).strip()
AE, AR = {}, {}
for r in ad:
    i = r["BSA Member ID"]
    if i not in ids or not r["Advancement"]: continue
    t = r["Advancement Type"]
    if t == "Awards" and not CUB.search(r["Advancement"]):
        ok = r["Approved"] == "True" or r["Awarded"] == "True"
        AE.setdefault(i, {})[r["Advancement"]] = {"name": r["Advancement"], "date": _d(r["Date Completed"]), "status": "awarded" if r["Awarded"] == "True" else "approved" if ok else "pending"}
    elif t.endswith(" Award Requirements") and r["Date Completed"] and not CUB.search(t):
        AR.setdefault(i, {}).setdefault(_awn(t), set()).add(r["Advancement"])
AW = {}
for i, n in ids.items():
    e = AE.get(i, {})
    # Match earned awards on the full name, but keep stripping bracketed/version suffixes
    # (e.g. "Unit Member (2024)") except for NOAA segments like (Camping), which are distinct awards.
    def base(s):
        if s.strip().lower().startswith("national outdoor achievement award"):
            return re.sub(r"\s+v\d.*$", "", s).strip().lower()
        return re.sub(r"\s*\(.*$|\s+v\d.*$", "", s).strip().lower()
    have = {base(k) for k in e}
    prog = [{"name": b, "reqs_done": len(c), "codes": sorted(c, key=_key)} for b, c in sorted(AR.get(i, {}).items()) if base(b) not in have and b not in e]
    AW[n] = {"earned": sorted(e.values(), key=lambda v: v["date"], reverse=True), "in_progress": sorted(prog, key=lambda p: -p["reqs_done"])}
json.dump({"as_of": asof, "source": Path(adf).name, "note": "Scoutbook 'Awards' rows + signed '* Award Requirements' rows without a completed award; Cub Scout awards filtered out. No per-award totals in export.", "scouts": AW}, open(OUT/"awards.json", "w"), indent=1)
print("awards scouts with any", sum(1 for v in AW.values() if v["earned"] or v["in_progress"]))
