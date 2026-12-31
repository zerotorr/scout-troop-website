#!/usr/bin/env python3
"""Troop 456 stale-dataset refresh: swim, missing-data follow-up, registration lapses, area MBC.

Rebuilds the datasets that the weekly refresh never reloaded after the November one-time imports,
from the weekly export folder (refresh-YYYYMMDD) plus the newest daily Scoutbook scout roster.

Usage (normally via ~/bin/t456-refresh-stale.sh):
  t456_refresh_stale.py REFRESH_DIR [--dry-run] [--today YYYY-MM-DD]
                        [--mbc-pages DIR] [--mbc-glob GLOB] [--import-mbc] [--mbc-compare CSV]

Steps
  1 swim      scout roster (Swimming Classification / Date) + Leaders/Parents swim columns.
              Adults in the stored swim data but absent from Leaders/Parents keep their stored value (flagged).
  2 missing   missing-data follow-up list, same rules as the Nov 16 generator (work/tr.py):
              swim, health (stored), leader training, registration (Roster Report main position),
              adults absent from Trained Leader, YPT (stored ypt, re-evaluated as of today),
              SM/ASM IOLS / SM-ASM Specific, unit CPR/WFA coverage and direct-contact HazWx/SSD/SA
              (stored course matrix).
  3 lapses    youthreg rebuilt from MY_RosterReport_Positions youth rows; adultreg (new sbdata kind)
              from the same report, one row per adult using the main registered position
              (permission rows such as Activity Approver are ignored).
  5 mbc       parse Scoutbook MB Counselor search page snapshots (accessibility YAML) into the
              mbcarea format. Written to derived/ only unless --import-mbc is given.
  4 health    SB_HealthForms_*.csv (Scoutbook Custom Roster Report with Health Form Dates, adult and
              youth sections) -> sbdata health, in the stored health format. Expiration is 12 months
              after the Part A/B or Part C date; "(Expired)" markers are respected.
  4 matrix    MY_CourseMatrix_*.csv (my.scouting Specific Training Course Report, combined) -> sbdata
              matrix, in the stored matrix format, plus the Training Tracker (trecs) course dates.
              YPT and position-specific status stay with the YPT / Trained Leader data.
Health forms and the course matrix are imported only when the refresh folder has those files.
Does not touch Scoutbook / my.scouting and sends nothing.
"""
from __future__ import annotations
import argparse, csv, datetime as dt, glob, io, json, os, re, shutil, sqlite3, sys, time
from collections import OrderedDict, defaultdict, Counter

ROOT = os.path.expanduser("~/apps/t456-site")
DB = os.path.join(ROOT, "data", "members.db")
SEED = os.path.join(ROOT, "data", "seed", "scoutbook")
UID = 3

PERMISSION_POSITIONS = {
    "activity approver/creator/remover/editor", "advancement approver", "advancement awarder",
    "advancement editor (includes youth leadership)", "mbc list", "calendar editor",
    "calendar editor by subunit", "advancement viewer", "roster viewer", "unit treasurer delegate",
}
FUNCTIONAL_POSITIONS = {"key 3 delegate", "cor/cur delegate", "unit training chair", "unit advancement chair",
                        "unit treasurer", "youth protection champion", "unit outdoors / activities chair",
                        "new member coordinator", "registration inquiry", "digital product sale manager"}

def log(*a):
    print(*a, flush=True)

def rd(path):
    return open(path, encoding="utf-8-sig", errors="replace").read()

def clean(rows):
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items() if k is not None} for r in rows]

def plain(path):
    return clean(csv.DictReader(io.StringIO(rd(path))))

def with_header(path, token):
    lines = rd(path).splitlines()
    for i, l in enumerate(lines):
        if token in l:
            hdr = l[l.index(token):] if not l.startswith(token) else l
            # roster report header is prefixed with ".."
            hdr = l.lstrip(".")
            return clean(csv.DictReader(io.StringIO("\n".join([hdr] + lines[i + 1:]))))
    raise SystemExit(f"header containing {token!r} not found in {path}")

def mdy(s):
    s = (s or "").strip()
    for f in ("%m/%d/%Y", "%Y-%m-%d", "%m/%d/%y"):
        try:
            return dt.datetime.strptime(s[:10], f).date()
        except ValueError:
            pass
    return None

def us(d):
    return d.strftime("%m/%d/%Y") if d else ""

def plus1y(d):
    try:
        return d.replace(year=d.year + 1)
    except ValueError:
        return d.replace(year=d.year + 1, day=28)

def newest(pattern):
    fs = sorted(glob.glob(pattern))
    return fs[-1] if fs else None

def tag_of(path):
    m = re.search(r"(20\d{6})", os.path.basename(path))
    return m.group(1) if m else None

def csv_text(hdr, rows):
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(hdr)
    w.writerows(rows)
    return b.getvalue()

def db_csv(c, kind):
    r = c.execute("SELECT csv, fname FROM sbdata WHERE kind=?", (kind,)).fetchone()
    if not r:
        return [], None
    return clean(csv.DictReader(io.StringIO(r[0]))), r[1]

def name_of(first, last):
    return " ".join((first or "").split() + (last or "").split())

# ---------------------------------------------------------------- roster report
def load_roster_report(path):
    rows = with_header(path, "memberid,")
    people = OrderedDict()
    for r in rows:
        mid = r.get("memberid", "")
        if not mid:
            continue
        p = people.setdefault(mid, {"id": mid, "first": r.get("firstname", ""), "last": r.get("lastname", ""), "rows": []})
        p["rows"].append(r)
    return people

def is_youth(p):
    return any(r.get("positionname", "").lower() == "youth member" for r in p["rows"])

def main_adult_row(p, tl_pos=None):
    """Main registered position: ignore permission rows (Activity Approver, Advancement Approver, MBC List...).
    Prefer the position the Trained Leader report lists for this adult, then a non-functional registered position."""
    cand = [r for r in p["rows"] if r.get("positionname", "").lower() not in PERMISSION_POSITIONS]
    if not cand:
        cand = list(p["rows"])
    tlp = [r for r in cand if tl_pos and r.get("positionname", "").strip().lower() == tl_pos.strip().lower()]
    nonf = [r for r in cand if r.get("positionname", "").lower() not in FUNCTIONAL_POSITIONS]
    pool = tlp or nonf or cand
    def key(r):
        d = mdy(r.get("expirydtstr", ""))
        return d or dt.date.min
    return max(pool, key=key)

# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("refresh_dir")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--today")
    ap.add_argument("--mbc-pages")
    ap.add_argument("--mbc-glob", default=None, help="default: both 13_mb_counselors_pageNN_* and 13_mb_counselors_Council_pageNN_*")
    ap.add_argument("--mbc-only", action="store_true", help="write only the MBC import; requires --import-mbc")
    ap.add_argument("--import-mbc", action="store_true")
    ap.add_argument("--mbc-compare", help="existing mbcarea CSV to compare the parsed result with")
    ap.add_argument("--skip-mbc", action="store_true")
    a = ap.parse_args()

    R = os.path.abspath(a.refresh_dir)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    rtag = tag_of(newest(os.path.join(R, "MY_RosterReport_Positions_*.csv")) or "") or None
    out = os.path.join(R, "derived-stale")
    os.makedirs(out, exist_ok=True)
    report = {"refresh_dir": R, "today": today.isoformat(), "dry_run": a.dry_run, "flags": []}

    WR = R
    if not newest(os.path.join(R, "MY_RosterReport_Positions_*.csv")):
        cands = [d for d in glob.glob(os.path.join(os.path.dirname(R), "refresh-*"))
                 if os.path.isdir(d) and newest(os.path.join(d, "MY_RosterReport_Positions_*.csv"))
                 and newest(os.path.join(d, "SB_LeadersParents_*.csv")) and newest(os.path.join(d, "MY_TrainedLeader_Details_*.csv"))]
        if cands:
            WR = max(cands, key=lambda d: tag_of(newest(os.path.join(d, "MY_RosterReport_Positions_*.csv"))) or "")
            log(f"No weekly exports in {R}; using weekly exports from {WR}")
            report["weekly_exports_from"] = WR
    rr_path = newest(os.path.join(WR, "MY_RosterReport_Positions_*.csv"))
    lp_path = newest(os.path.join(WR, "SB_LeadersParents_*.csv"))
    tl_path = newest(os.path.join(WR, "MY_TrainedLeader_Details_*.csv"))
    sc_path = newest(os.path.join(SEED, "Troop_0456_B_scouts_*.csv")) or newest(os.path.join(R, "SB_ScoutRoster_*.csv"))
    for p in (rr_path, lp_path, tl_path, sc_path):
        if not p:
            raise SystemExit("missing required export")
    stag = tag_of(sc_path)
    log(f"Sources:\n  roster report: {rr_path}\n  leaders/parents: {lp_path}\n  trained leader: {tl_path}\n  scout roster: {sc_path}")
    report["sources"] = {"roster_report": rr_path, "leaders_parents": lp_path, "trained_leader": tl_path, "scout_roster": sc_path}

    scouts = plain(sc_path)
    adults_lp = plain(lp_path)
    tl = with_header(tl_path, "Direct_Contact_Leader")
    people = load_roster_report(rr_path)

    con = sqlite3.connect(DB)
    old_swim, old_swim_fn = db_csv(con, "swim")
    old_missing, old_missing_fn = db_csv(con, "missing")
    health, health_fn = db_csv(con, "health")
    matrix, matrix_fn = db_csv(con, "matrix")
    ypt, ypt_fn = db_csv(con, "ypt")
    stored_health, stored_health_fn = health, health_fn
    stored_matrix, stored_matrix_fn = matrix, matrix_fn
    health_path = newest(os.path.join(R, "SB_HealthForms_*.csv"))
    matrix_path = newest(os.path.join(R, "MY_CourseMatrix_*.csv"))
    health_new = matrix_new = None
    health_people = None
    if rtag is None:
        rtag = tag_of(health_path or matrix_path or R) or today.strftime("%Y%m%d")
    if health_path:
        health_people = parse_health_export(health_path)
        health_new = build_health(health_people, today)
        health_new["file"] = f"t456_health_forms_{tag_of(health_path) or '20261230'}.csv"
        health = clean(csv.DictReader(io.StringIO(health_new["csv"])))
        health_fn = health_new["file"]
        open(os.path.join(out, health_fn), "w").write(health_new["csv"])
        report["health"] = health_new["report"]
        report["health"]["previous_file"] = stored_health_fn
        report["health"]["before"] = health_counts(stored_health, scout_ids_of(scouts) | {h.get("BSA ID") for h in stored_health if h.get("BSA ID") not in {r.get("BSA Member ID") for r in adults_lp}}, today)
    else:
        report["health"] = {"note": "no SB_HealthForms_*.csv in refresh folder; stored health forms unchanged", "file": stored_health_fn}
    if matrix_path:
        matrix_new = build_matrix(matrix_path, stored_matrix, ypt, tl, report)
        matrix = clean(csv.DictReader(io.StringIO(matrix_new["csv"])))
        matrix_fn = matrix_new["file"]
        open(os.path.join(out, matrix_fn), "w").write(matrix_new["csv"])
        report["matrix"] = matrix_new["report"]
        report["matrix"]["previous_file"] = stored_matrix_fn
    else:
        report["matrix"] = {"note": "no MY_CourseMatrix_*.csv in refresh folder; stored course matrix unchanged", "file": stored_matrix_fn}
    ypt, ypt_fn = db_csv(con, "ypt")
    old_youth, old_youth_fn = db_csv(con, "youthreg")
    old_adultreg, _ = db_csv(con, "adultreg")

    # ---------------- 1 swim ----------------
    swim_rows = []
    scout_ids = set()
    for r in scouts:
        bid = r.get("BSA Member ID", "")
        if not bid or bid in scout_ids:
            continue
        scout_ids.add(bid)
        swim_rows.append([bid, name_of(r.get("First Name"), r.get("Last Name")), "Youth", "",
                          r.get("Swimming Classification", ""), r.get("Swimming Classification Date", "")])
    lp = OrderedDict()
    for r in adults_lp:
        bid = r.get("BSA Member ID", "")
        if not bid:
            continue
        e = lp.setdefault(bid, {"name": name_of(r.get("First Name"), r.get("Last Name")), "cls": "", "date": "", "pos": []})
        if r.get("Swimming Classification") and not e["cls"]:
            e["cls"] = r["Swimming Classification"]
        if r.get("Swimming Classification Date") and not e["date"]:
            e["date"] = r["Swimming Classification Date"]
        pos = r.get("Position", "")
        if pos and pos not in e["pos"]:
            e["pos"].append(pos)
    kept_adults = []
    for bid, e in lp.items():
        swim_rows.append([bid, e["name"], "Adult", "; ".join(e["pos"]), e["cls"], e["date"]])
    for r in old_swim:
        if r.get("Youth/Adult") == "Adult" and r.get("BSA ID") not in lp:
            kept_adults.append(r)
            swim_rows.append([r.get("BSA ID"), r.get("Name"), "Adult", r.get("Position", ""),
                              r.get("Swim Classification", ""), r.get("Swim Date", "")])
            report["flags"].append(f"swim: adult {r.get('Name')} ({r.get('BSA ID')}) is in stored swim data but not in Leaders/Parents; kept stored value "
                                   f"{r.get('Swim Classification') or '(blank)'} {r.get('Swim Date')}".rstrip())
    # adults whose Leaders/Parents swim columns are blank but stored data had a classification
    old_by_id = {r.get("BSA ID"): r for r in old_swim}
    for bid, e in lp.items():
        o = old_by_id.get(bid)
        if o and o.get("Swim Classification") and not e["cls"]:
            report["flags"].append(f"swim: adult {e['name']} ({bid}) is in Leaders/Parents but its swim classification is now blank; "
                                   f"stored value was {o.get('Swim Classification')} {o.get('Swim Date')}".rstrip() + " (current export used)")
    swim_out = []
    for bid, nm, ya, pos, cls, d in swim_rows:
        dd = mdy(d)
        exp = plus1y(dd) if dd else None
        expired = "YES" if exp and exp < today else ("" if exp else "NO DATE")
        swim_out.append([bid, nm, ya, pos, cls, us(dd) if dd else d, exp.isoformat() if exp else "", expired])
    swim_hdr = ["BSA ID", "Name", "Youth/Adult", "Position", "Swim Classification", "Swim Date", "Swim Test Expires", "Expired"]
    swim_tag = max(stag or "", rtag)
    swim_fn = f"t456_swim_{swim_tag}.csv"
    swim_txt = csv_text(swim_hdr, swim_out)
    open(os.path.join(out, swim_fn), "w").write(swim_txt)

    def swim_status(row):
        exp = row[6]
        if not exp:
            return "no date"
        e = dt.date.fromisoformat(exp)
        if e < today:
            return "expired"
        if e <= today + dt.timedelta(days=90):
            return "expiring"
        return "current"
    def old_status(r):
        e = r.get("Swim Test Expires", "")
        if not e:
            return "no date"
        d = dt.date.fromisoformat(e[:10])
        if d < today:
            return "expired"
        if d <= today + dt.timedelta(days=90):
            return "expiring"
        return "current"
    new_by_id = {r[0]: r for r in swim_out}
    swim_changes = []
    for bid in sorted(set(old_by_id) | set(new_by_id), key=lambda b: ((new_by_id.get(b) or [b, old_by_id.get(b, {}).get("Name", "")])[1].split()[-1])):
        o = old_by_id.get(bid); n = new_by_id.get(bid)
        if o and not n:
            swim_changes.append(f"REMOVED {o['Name']} ({o['Youth/Adult']}) {o['Swim Classification']} {o['Swim Date']}"); continue
        if n and not o:
            swim_changes.append(f"ADDED {n[1]} ({n[2]}) {n[4]} {n[5]}"); continue
        diffs = []
        for i, f in ((4, "class"), (5, "date"), (6, "expires")):
            if (o.get({"class": "Swim Classification", "date": "Swim Date", "expires": "Swim Test Expires"}[f]) or "") != (n[i] or ""):
                diffs.append(f"{f}: {o.get({'class': 'Swim Classification', 'date': 'Swim Date', 'expires': 'Swim Test Expires'}[f]) or '(blank)'} -> {n[i] or '(blank)'}")
        if diffs:
            swim_changes.append(f"CHANGED {n[1]} ({n[2]}): " + "; ".join(diffs))

    report["swim"] = {"file": swim_fn, "rows": len(swim_out), "youth": sum(1 for r in swim_out if r[2] == "Youth"),
                      "adults": sum(1 for r in swim_out if r[2] == "Adult"), "previous_file": old_swim_fn,
                      "previous_rows": len(old_swim), "kept_adults_not_in_lp": [r.get("Name") for r in kept_adults],
                      "status_counts": dict(Counter(swim_status(r) for r in swim_out)),
                      "previous_status_counts_as_of_today": dict(Counter(old_status(r) for r in old_swim)),
                      "changes": swim_changes}

    # ---------------- 3 lapses (built before missing, which uses the same expirations) ----------------
    patrol = {r.get("BSA Member ID"): r.get("Patrol Name", "") for r in scouts}
    joined = {r.get("BSA Member ID"): r.get("Date Joined", "") for r in scouts}
    sname = {r.get("BSA Member ID"): (r.get("First Name", ""), r.get("Last Name", "")) for r in scouts}
    youth_rows = []
    seen_y = set()
    for mid, p in people.items():
        if not is_youth(p):
            continue
        r = [x for x in p["rows"] if x.get("positionname", "").lower() == "youth member"][0]
        f, l = sname.get(mid, (p["first"], p["last"]))
        exp = r.get("expirydtstr", "")
        status = r.get("registrationstatus", "")
        if (r.get("cisautorenewaloptedout", "") or "").lower() == "yes":
            status = "Opted Out"
        youth_rows.append([mid, f, l, patrol.get(mid, ""), joined.get(mid, ""), exp, status])
        seen_y.add(mid)
    for r in scouts:  # scouts on the Scoutbook roster but missing from the Roster Report: keep, expiration unknown
        mid = r.get("BSA Member ID")
        if mid and mid not in seen_y:
            youth_rows.append([mid, r.get("First Name", ""), r.get("Last Name", ""), r.get("Patrol Name", ""), r.get("Date Joined", ""), "", ""])
            report["flags"].append(f"lapses: scout {name_of(r.get('First Name'), r.get('Last Name'))} ({mid}) is on the Scoutbook roster but not in the Roster Report; expiration unknown")
            seen_y.add(mid)
    youth_hdr = ["BSA Member ID", "First Name", "Last Name", "Patrol", "Date Joined", "Registration Expiration Date", "Renewal Status"]
    youth_fn = f"T456_youth_roster_with_expiration_{rtag}.csv"
    youth_txt = csv_text(youth_hdr, youth_rows)
    open(os.path.join(out, youth_fn), "w").write(youth_txt)

    adult_rows = []
    adult_exp = {}
    for mid, p in people.items():
        if is_youth(p):
            continue
        tlp = next((t.get("Position") for t in tl if t.get("MemberID") == mid), None)
        r = main_adult_row(p, tlp)
        nm = name_of(p["first"], p["last"])
        adult_rows.append([nm, mid, r.get("positionname", ""), r.get("expirydtstr", ""), r.get("registrationstatus", "")])
        adult_exp[mid] = (nm, r.get("positionname", ""), mdy(r.get("expirydtstr", "")))
    adult_hdr = ["Name", "MemberID", "Position", "Registration Expiration Date", "Renewal Status"]
    adult_fn = f"t456_adult_registration_{rtag}.csv"
    adult_txt = csv_text(adult_hdr, adult_rows)
    open(os.path.join(out, adult_fn), "w").write(adult_txt)

    def lapse_status(d, opted=False):
        if opted:
            return "Opted Out"
        if not d:
            return "unknown"
        days = (d - today).days
        if days < 0: return "Expired"
        if days <= 30: return "Due within 30 days"
        if days <= 60: return "31-60 days"
        if days <= 90: return "61-90 days"
        return "Current (>90 days)"
    old_y = {r.get("BSA Member ID"): r for r in old_youth}
    ychanges = []
    for row in youth_rows:
        o = old_y.get(row[0])
        nm = f"{row[1]} {row[2]}"
        nd = mdy(row[5])
        if not o:
            ychanges.append(f"ADDED {nm}: {row[5] or '(blank)'}"); continue
        oraw = o.get("Registration Expiration Date", "")
        od = mdy(oraw)
        ost = "Renewed/Current" if (oraw.lower() == "future" or o.get("Renewal Status", "").lower() == "renewed") else lapse_status(od, o.get("Renewal Status", "").lower() == "opted out")
        nst = lapse_status(nd, row[6] == "Opted Out")
        if (oraw or "") != (row[5] or "") or ost != nst:
            ychanges.append(f"{nm}: {oraw or '(blank)'} [{ost}] -> {row[5] or '(blank)'} [{nst}]")
    for mid, o in old_y.items():
        if mid not in seen_y:
            ychanges.append(f"REMOVED {o.get('First Name')} {o.get('Last Name')}")
    # adults: compare with what the lapses page showed (Trained Leader registration dates)
    tl_exp = {}
    for r in tl:
        tl_exp.setdefault(r.get("MemberID"), (name_of(r.get("First_Name"), r.get("Last_Name")), r.get("Position"), mdy(r.get("Registration_Expiration_Date"))))
    achanges = []
    for mid, (nm, pos, d) in adult_exp.items():
        t = tl_exp.get(mid)
        if not t:
            achanges.append(f"ADDED {nm} ({pos}) {us(d)}"); continue
        if t[2] != d or (t[1] or "") != pos:
            achanges.append(f"{nm}: {t[1]} {us(t[2])} [{lapse_status(t[2])}] -> {pos} {us(d)} [{lapse_status(d)}]")
    for mid, t in tl_exp.items():
        if mid not in adult_exp:
            achanges.append(f"NOT IN ROSTER REPORT: {t[0]} ({t[1]}) {us(t[2])}")
    report["lapses"] = {"youth_file": youth_fn, "youth_rows": len(youth_rows), "previous_youth_file": old_youth_fn,
                        "adult_file": adult_fn, "adult_rows": len(adult_rows),
                        "youth_changes": ychanges, "adult_changes": achanges,
                        "youth_status_counts": dict(Counter(lapse_status(mdy(r[5]), r[6] == "Opted Out") for r in youth_rows)),
                        "adult_status_counts": dict(Counter(lapse_status(v[2]) for v in adult_exp.values()))}

    # ---------------- 2 missing data ----------------
    cats = []
    def add(cat, bid, name, role, detail):
        cats.append([cat, bid, name, role, detail])
    swim_issue = []
    for r in swim_out:
        bid, nm, ya, pos, cls, d, exp, ex = r
        if not cls:
            swim_issue.append((bid, nm, ya, "no swim classification"))
        elif not d:
            swim_issue.append((bid, nm, ya, "no swim date"))
        elif ex == "YES":
            swim_issue.append((bid, nm, ya, f"swim test expired {exp}"))
    for bid, nm, ya, why in swim_issue:
        add("Swim classification missing/expired", bid, nm, ya, why)
    youth_ids_h = scout_ids_of(scouts)
    adult_ids_h = {r.get("BSA Member ID") for r in adults_lp}
    for h in health:
        if health_people is not None:
            grp = health_people["group"].get(h.get("BSA ID"))
            if grp == "Adult" or (grp is None and h.get("BSA ID") in adult_ids_h and h.get("BSA ID") not in youth_ids_h):
                continue
        sab, sc_ = (h.get("A/B Status") or "").upper(), (h.get("C Status") or "").upper()
        # re-evaluate ">12 months" as of today
        def st(v, s0):
            d = mdy(v)
            if not d:
                return "MISSING"
            return "EXPIRED" if (today - d).days > 365 else "OK"
        sab, sc_ = st(h.get("Health A/B Date"), sab), st(h.get("Health C Date"), sc_)
        if sab != "OK" or sc_ != "OK":
            ab, c_ = h.get("Health A/B Date", ""), h.get("Health C Date", "")
            add("Health form missing/expired (youth)", h.get("BSA ID"), h.get("Name"), "Youth",
                f"A/B {sab}{' ' + ab if ab else ''}; C {sc_}{' ' + c_ if c_ else ''}")
    # trained leader rows; lapsed = registration expired before today (Roster Report main position when available) or not on adults roster
    adult_roster_ids = set(lp)
    tl_rows = []
    for r in tl:
        mid = r.get("MemberID")
        e = adult_exp.get(mid, (None, None, None))[2] or mdy(r.get("Registration_Expiration_Date"))
        current = bool(e) and e >= today and (mid in adult_roster_ids or not adult_roster_ids)
        tl_rows.append((r, e, current))
    lapsed = [(r, e) for r, e, cur in tl_rows if not cur]
    tlc = [r for r, e, cur in tl_rows if cur]
    tl_by = OrderedDict()
    for r in tlc:
        tl_by.setdefault(r.get("MemberID"), []).append(r)
    nm_t = lambda t: name_of(t.get("First_Name"), t.get("Last_Name"))
    def inc_detail(t):
        parts = [f"{k}: {t.get('Incomplete_' + k)}" for k in ("Mandatory", "Classroom", "Online") if t.get("Incomplete_" + k)]
        return "; ".join(parts) or "no incomplete courses listed"
    for b, ts in tl_by.items():
        for t in ts:
            if t.get("Trained", "").upper() != "YES":
                add("Leader not trained for position", b, nm_t(t), t.get("Position"), inc_detail(t))
                if t.get("Direct_Contact_Leader", "").upper() == "YES":
                    add("Direct-contact leader lacking training", b, nm_t(t), t.get("Position"), inc_detail(t))
        e = adult_exp.get(b, (None, None, None))[2] or max((mdy(t.get("Registration_Expiration_Date")) for t in ts if mdy(t.get("Registration_Expiration_Date"))), default=None)
        if e and (e - today).days <= 90:
            pos = adult_exp.get(b, (None, None, None))[1] or "; ".join(t.get("Position") for t in ts)
            add("Registration expiring within 90 days", b, nm_t(ts[0]), pos, f"expires {us(e)}")
    tl_all_ids = {r.get("MemberID") for r in tl}
    for b, e in lp.items():
        if b not in tl_all_ids:
            add("Adult on roster absent from Trained Leader report", b, e["name"], "; ".join(e["pos"]),
                "no position in Trained Leader export (e.g. Parent/no registered position)")
    # YPT from stored ypt dataset, flag re-evaluated as of today
    for y in ypt:
        exp = mdy(y.get("YPT Expiration"))
        days = (exp - today).days if exp else None
        flag = "MISSING" if not exp else "EXPIRED" if days < 0 else "EXPIRING<=90d" if days <= 90 else ""
        ps = [p.strip() for p in (y.get("Position") or "").split(";") if p.strip()]
        parent_only = not [p for p in ps if p != "Parent"]
        if flag and not (parent_only and flag == "MISSING"):
            rem = y.get("Remaining Courses", "")
            add("YPT expired/expiring (<=90 days)", y.get("MemberID"), y.get("Name"), "; ".join(sorted(ps)),
                f"{flag}{' ' + us(exp) if exp else ''}{'; my.Scouting: ' + rem if rem else ''}")
    SM_RX = re.compile(r"^(Assistant )?Scoutmaster$")
    def incompletes(t):
        return [x.strip() for f in ("Incomplete_Mandatory", "Incomplete_Classroom", "Incomplete_Online") for x in (t.get(f) or "").split(",") if x.strip()]
    for b, ts in tl_by.items():
        for t in ts:
            if not SM_RX.match(t.get("Position") or "") or t.get("Trained", "").upper() == "YES":
                continue
            inc = incompletes(t)
            smspec = [x for x in inc if x == "S24" or re.fullmatch(r"SCO_4(7[1-9]|8[0-6])", x)]
            iols = [x for x in inc if x == "S11"]
            miss = (["Scoutmaster/ASM Specific (" + ", ".join(smspec) + ")"] if smspec else []) + (["IOLS (S11)"] if iols else [])
            if miss:
                add("Outdoor leader (SM/ASM) missing IOLS or SM/ASM Specific", b, nm_t(t), t.get("Position"),
                    "Trained Leader: Trained=NO; incomplete " + "; ".join(miss))
    # course matrix (stored; no current export)
    course_src = matrix_fn
    # A matrix built from the Dec 30+ course report carries these columns itself ("No record" = blank),
    # so an empty column there means nobody holds the course; do not fall back to the Nov 16 matrix.
    matrix_has_cols = (tag_of(matrix_fn or "") or "") >= "20261230"
    blank_cols = [c for c in ("Safe Swim Defense", "Safety Afloat", "CPR/AED", "WFA") if matrix and not any((m.get(c) or "").strip() for m in matrix)
                  and not (matrix_has_cols and c in matrix[0])]
    if matrix_has_cols:
        course_src = matrix_fn
    if blank_cols:
        alt = os.path.join(SEED, "raw-20261116", "t456_course_matrix_20261116.csv")
        if os.path.isfile(alt):
            altm = plain(alt)
            filled = [c for c in blank_cols if any((m.get(c) or "").strip() for m in altm)]
            if filled:
                byid = {m.get("MemberID"): m for m in altm}
                byname = {m.get("Name"): m for m in altm}
                merged = []
                for m in matrix:
                    m = dict(m)
                    src = byid.get(m.get("MemberID")) or byname.get(m.get("Name"))
                    if not src and m.get("Name") == "Sample Adult Q":
                        src = next((x for x in altm if x.get("Name") == "Sample Adult Q" and (x.get(filled[0]) or "").strip()), None) or byname.get("Sample Adult Q")
                    for c in filled:
                        if src and not (m.get(c) or "").strip():
                            m[c] = src.get(c, "")
                    merged.append(m)
                matrix = merged
                course_src = f"{matrix_fn} (columns {', '.join(filled)} blank there; taken from raw-20261116/t456_course_matrix_20261116.csv)"
                report["flags"].append(f"missing: stored course matrix {matrix_fn} has no values in {', '.join(filled)}; used the Nov 16 course matrix for those columns")
    mx = {m.get("MemberID"): m for m in matrix}
    mx_by_name = {}
    for m in matrix:
        mx_by_name.setdefault(m.get("Name"), m)
    def cell_current(v):
        v = (v or "").strip()
        if not v:
            return False
        if "never" in v.lower() or "trained per" in v.lower():
            return True
        m = re.search(r"exp\s+(\d{1,2}/\d{1,2}/\d{4})", v)
        if m:
            d = mdy(m.group(1))
            return bool(d and d >= today)
        return True
    for cname in ("CPR/AED", "WFA"):
        hs = [m.get("Name") for m in matrix if (m.get(cname) or "").strip()]
        add(f"Unit coverage: {cname}", "", "(unit)", "", f"{len(hs)} holder(s){': ' + ', '.join(hs) if hs else ' - nobody in the troop holds ' + cname}")
    dc = OrderedDict()
    for t in tlc:
        if t.get("Direct_Contact_Leader", "").upper() == "YES":
            dc.setdefault(t.get("MemberID"), t)
    for b, t in dc.items():
        m = mx.get(b) or mx_by_name.get(nm_t(t))
        if not m:
            report["flags"].append(f"missing: direct-contact leader {nm_t(t)} not in stored course matrix")
            continue
        miss = [c for c in ("Hazardous Weather", "Safe Swim Defense", "Safety Afloat") if not cell_current(m.get(c))]
        if miss:
            add("Direct-contact leader missing Hazardous Weather/Safe Swim/Safety Afloat", b, m.get("Name"), m.get("Position(s)"),
                "missing/expired: " + ", ".join(miss))
    miss_hdr = ["Category", "BSA ID", "Name", "Role/Position", "Detail"]
    miss_tag = max(stag or "", rtag)
    miss_fn = f"t456_missing_data_{miss_tag}.csv"
    miss_txt = csv_text(miss_hdr, cats)
    open(os.path.join(out, miss_fn), "w").write(miss_txt)
    co = Counter(r.get("Category") for r in old_missing)
    cn = Counter(r[0] for r in cats)
    keyf = lambda r: (r[0], r[1], r[2], r[4]) if isinstance(r, list) else (r.get("Category"), r.get("BSA ID"), r.get("Name"), r.get("Detail"))
    ok = {keyf(r) for r in old_missing}
    nk = {keyf(r) for r in cats}
    report["missing"] = {"file": miss_fn, "rows": len(cats), "previous_file": old_missing_fn, "previous_rows": len(old_missing),
                         "categories": {k: [co.get(k, 0), cn.get(k, 0)] for k in sorted(set(co) | set(cn))},
                         "added": [list(x) for x in sorted(nk - ok)], "removed": [list(x) for x in sorted(ok - nk)],
                         "lapsed_excluded": [f"{nm_t(r)} ({r.get('Position')}, exp {us(e)})" for r, e in lapsed],
                         "inputs": {"health": health_fn, "matrix": course_src, "ypt": ypt_fn}}

    # ---------------- 5 MBC ----------------
    mbc_result = None
    if not a.skip_mbc:
        pages = []
        if a.mbc_pages:
            patterns = [a.mbc_glob] if a.mbc_glob else MBC_PAGE_PATTERNS
            pages = sorted({f for pat in patterns for f in glob.glob(os.path.join(glob.escape(a.mbc_pages), pat))
                            if not os.path.basename(f).startswith("._")})
        if pages:
            mbc_result = parse_mbc_pages(pages, lp, adults_lp, report)
            mtag = tag_of(pages[0]) or rtag
            mbc_fn = f"mbc_area_00000_25mi_{mtag}.csv"
            if a.mbc_compare:
                mbc_result["compare"] = compare_mbc(a.mbc_compare, mbc_result["rows"])
            mbc_txt = retain_mbc(con, mbc_result, pages, mtag)
            open(os.path.join(out, mbc_fn), "w").write(mbc_txt)
            mbc_result["file"] = mbc_fn
            mbc_result.pop("rows")
        else:
            mbc_result = {"pages": 0, "note": "no MBC page files found; MBC not parsed"}
    report["mbc"] = mbc_result

    # ---------------- import ----------------
    if a.mbc_only and not a.import_mbc:
        raise SystemExit("--mbc-only requires --import-mbc")
    if a.import_mbc:
        if not mbc_result or not mbc_result.get("file"):
            raise SystemExit("MBC import requested, but no MBC pages were parsed; nothing imported")
        if not mbc_result.get("pages_complete") or mbc_result.get("bad_rows") or not mbc_result.get("pairs"):
            raise SystemExit("MBC pages are incomplete or contain unreadable rows; nothing imported")
        if len({tag_of(f) for f in pages}) != 1 or len({"_Council_" in os.path.basename(f) for f in pages}) != 1:
            raise SystemExit("MBC folder mixes different dates or search types; nothing imported")
        previous_tag = tag_of(mbc_result["retention"].get("previous_file") or "")
        if previous_tag and mtag < previous_tag:
            raise SystemExit(f"MBC pages ({mtag}) are older than the stored list ({previous_tag}); nothing imported")
    imports = [("swim", swim_fn, swim_txt), ("missing", miss_fn, miss_txt), ("youthreg", youth_fn, youth_txt), ("adultreg", adult_fn, adult_txt)]
    if a.mbc_only:
        imports = []
    else:
        if health_new:
            imports.append(("health", health_new["file"], health_new["csv"]))
        if matrix_new:
            imports.append(("matrix", matrix_new["file"], matrix_new["csv"]))
    if a.import_mbc and mbc_result and mbc_result.get("file"):
        imports.append(("mbcarea", mbc_result["file"], open(os.path.join(out, mbc_result["file"])).read()))
    if a.dry_run:
        log("DRY RUN: nothing imported. Derived files in " + out)
    else:
        ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        bkp = os.path.join(ROOT, "data", f"members.db.bak-{ts}-pre-stale-import")
        src = sqlite3.connect(DB); dst = sqlite3.connect(bkp); src.backup(dst); dst.close(); src.close()
        log(f"Pre-import DB backup: {bkp}")
        report["pre_import_backup"] = bkp
        now = int(time.time())
        for kind, fn, txt in imports:
            exp_kind = sbkind_check(kind, txt)
            if not exp_kind:
                raise SystemExit(f"{fn}: header not recognized as {kind}; not imported")
            shutil.copy2(os.path.join(out, fn), os.path.join(SEED, fn))
            con.execute("INSERT INTO sbdata VALUES(?,?,?,?,?) ON CONFLICT(kind) DO UPDATE SET csv=excluded.csv,fname=excluded.fname,uploaded=excluded.uploaded,by_user=excluded.by_user",
                        (kind, txt, fn[:120], now, UID))
        if matrix_new and not a.mbc_only:
            report["tracker_updates"] = sync_tracker(con, matrix, report)
        if a.import_mbc:
            # The site also reads this seed file; keep it in step or the old rows would return unflagged.
            seed_area = os.path.join(ROOT, "data", "seed", "mbc_area_00000.csv")
            seed_rows = []
            for r in csv.DictReader(io.StringIO(mbc_txt)):
                city = re.sub(r"\s+\d{5}(?:-\d{4})?(?:\s+\([^)]*\))?$", "", r["Location"]).strip()
                seed_rows.append([r["Badge"], r["Counselor"], r["Unit"], r["District"], city, r["Flag"]])
            if os.path.isfile(seed_area):
                shutil.copy2(seed_area, seed_area + f".bak-{ts}-pre-mbc-import")
            tmp = seed_area + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(csv_text(["Badge", "Counselor", "Unit", "District", "City", "Flag"], seed_rows))
            os.replace(tmp, seed_area)
            report["area_seed_updated"] = seed_area
            scope = "Example Area Council" if any("_Council_" in os.path.basename(f) for f in pages) else "Scoutbook counselor search"
            con.execute("INSERT INTO settings(k,v) VALUES('mbcarea_search_scope',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                        (json.dumps({"file": mbc_result["file"][:120], "scope": scope}),))
        con.commit()
        report["imported"] = [(k, f) for k, f, _ in imports]
    report["sbdata_after"] = [list(r) for r in con.execute("SELECT kind, fname, datetime(uploaded,'unixepoch','localtime') FROM sbdata ORDER BY kind")]
    con.close()
    rp = os.path.join(out, "stale-refresh-report.json")
    json.dump(report, open(rp, "w"), indent=1, default=str)
    log(json.dumps(report, indent=1, default=str))
    log("Report: " + rp)

def sbkind_check(kind, txt):
    first = txt.split("\n", 1)[0]
    hd = [h.strip() for h in next(csv.reader(io.StringIO(first)), [])]
    need = {"swim": ["Swim Classification", "Swim Test Expires"], "missing": ["Category", "Detail", "Role/Position"],
            "youthreg": ["First Name", "Last Name", "Patrol", "Registration Expiration Date", "Renewal Status"],
            "adultreg": ["Name", "MemberID", "Position", "Registration Expiration Date", "Renewal Status"],
            "mbcarea": ["Counselor", "Badge"], "health": ["Health A/B Date", "Health C Date"],
            "matrix": ["MemberID", "Hazardous Weather"]}[kind]
    if kind == "adultreg":
        return all(n in hd for n in need)
    # youthreg must not be detected as adultreg and vice versa; the app detects youthreg by its own headers
    return all(n in hd for n in need)


# ---------------------------------------------------------------- health forms (SB_HealthForms_*.csv)
HEALTH_HDR = ["BSA ID", "Name", "Health A/B Date", "Health C Date", "A/B Status", "C Status", "Needs Update (missing or >12 months)"]

def scout_ids_of(scouts):
    return {r.get("BSA Member ID", "") for r in scouts if r.get("BSA Member ID")}

def parse_health_export(path):
    """Scoutbook Custom Roster Report with Health Form Dates: an ADULT MEMBERS section and a YOUTH MEMBERS section,
    each with its own header. Health cell looks like '06/08/2019(AB) (Expired) | 01/10/2019(C) (Expired)'."""
    rows = list(csv.reader(io.StringIO(rd(path))))
    people, group = [], {}
    section, hdr = None, None
    for r in rows:
        cells = [(x or "").strip() for x in r]
        if not any(cells):
            continue
        joined = " ".join(cells).upper()
        if "ADULT MEMBERS" in joined and "FIRST NAME" not in joined:
            section, hdr = "Adult", None
            continue
        if "YOUTH MEMBERS" in joined and "FIRST NAME" not in joined:
            section, hdr = "Youth", None
            continue
        if "First Name" in cells:
            hdr = cells
            continue
        if not section or not hdr:
            continue
        d = dict(zip(hdr, cells))
        bid = d.get("BSA Number", "")
        if not bid.isdigit():
            continue
        hcol = next((h for h in hdr if h.startswith("Health Form")), None)
        people.append({"id": bid, "name": name_of(d.get("First Name"), d.get("Last Name")), "group": section,
                       "cell": d.get(hcol, "") if hcol else "", "unit": d.get("Unit Number") or d.get("Unit") or ""})
        group[bid] = section
    if not people:
        raise SystemExit(f"no member rows found in {path}")
    return {"people": people, "group": group}

def _health_part(cell, tag):
    for part in (cell or "").split("|"):
        m = re.search(r"(\d{1,2}/\d{1,2}/\d{2,4})\s*\(" + tag + r"\)", part)
        if m:
            return mdy(m.group(1)), "expired" in part.lower()
    return None, False

def health_status(d, marked, today):
    if not d:
        return "MISSING"
    if marked or plus1y(d) < today:
        return "EXPIRED"
    return "CURRENT"

def build_health(parsed, today):
    out_rows, counts = [], {"Youth": Counter(), "Adult": Counter()}
    detail = []
    order = {"Youth": 0, "Adult": 1}
    for p in sorted(parsed["people"], key=lambda p: order[p["group"]]):
        ab_d, ab_m = _health_part(p["cell"], "AB")
        c_d, c_m = _health_part(p["cell"], "C")
        ab, c_ = health_status(ab_d, ab_m, today), health_status(c_d, c_m, today)
        need = "YES" if ab != "CURRENT" or c_ != "CURRENT" else ""
        out_rows.append([p["id"], p["name"], us(ab_d), us(c_d), ab, c_, need])
        counts[p["group"]]["people"] += 1
        for lab, stt in (("A/B", ab), ("C", c_)):
            counts[p["group"]][f"{lab} {stt.lower()}"] += 1
        # overall: current if A/B current (C is only needed for high adventure); expired if a form is on file but A/B expired
        overall = "current" if ab == "CURRENT" else ("expired" if ab == "EXPIRED" else "none")
        counts[p["group"]][overall] += 1
        if ab_m and ab_d and plus1y(ab_d) >= today:
            detail.append(f"{p['name']}: A/B marked (Expired) although {us(ab_d)} is within 12 months")
    tag = "20261230"
    return {"csv": csv_text(HEALTH_HDR, out_rows), "file": None,
            "report": {"rows": len(out_rows), "youth": counts["Youth"]["people"], "adults": counts["Adult"]["people"],
                       "after": {g: dict(counts[g]) for g in counts}, "notes": detail}}

def health_counts(rows, youth_ids, today):
    counts = {"Youth": Counter(), "Adult": Counter()}
    for h in rows:
        g = "Youth" if h.get("BSA ID") in youth_ids else "Adult"
        counts[g]["people"] += 1
        sts = {}
        for lab, col in (("A/B", "Health A/B Date"), ("C", "Health C Date")):
            d = mdy(h.get(col))
            stt = "MISSING" if not d else ("EXPIRED" if plus1y(d) < today else "CURRENT")
            sts[lab] = stt
            counts[g][f"{lab} {stt.lower()}"] += 1
        counts[g]["current" if sts["A/B"] == "CURRENT" else ("expired" if sts["A/B"] == "EXPIRED" else "none")] += 1
    return {g: dict(counts[g]) for g in counts}

# ---------------------------------------------------------------- course matrix (MY_CourseMatrix_*.csv)
MATRIX_HDR = ["MemberID", "Name", "Position(s)", "YPT", "Hazardous Weather", "Safe Swim Defense", "Safety Afloat", "Climb On Safely",
              "IOLS", "Wood Badge", "Scoutmaster/ASM Specific", "COR Training", "CPR/AED", "WFA", "Troop Committee Challenge"]
MATRIX_COURSES = MATRIX_HDR[4:]
TRACKER_CODES = {"Hazardous Weather": "HazWx", "Safe Swim Defense": "SSD", "Safety Afloat": "SafetyAfloat", "Climb On Safely": "ClimbOn",
                 "IOLS": "IOLS", "Wood Badge": "WoodBadge", "CPR/AED": "CPR", "WFA": "WFA"}

def _matrix_cell(v):
    """'No record' -> blank; '(exp Never expires)' -> '(never expires)' (stored matrix style)."""
    v = (v or "").strip()
    if not v or v.lower() == "no record":
        return ""
    return re.sub(r"\(\s*exp\s+never expires\s*\)", "(never expires)", v, flags=re.I)

def _latest_first(v):
    """Cells can list several completions separated by '; '. Put the one with the latest expiration first,
    because the site reads the first 'exp' date in the cell."""
    parts = [x.strip() for x in v.split(";") if x.strip()]
    if len(parts) < 2:
        return v
    def key(x):
        if "never" in x.lower():
            return dt.date.max
        m = re.search(r"exp\s+(\d{1,2}/\d{1,2}/\d{4})", x)
        return mdy(m.group(1)) if m else dt.date.min
    return "; ".join(sorted(parts, key=key, reverse=True))

def build_matrix(path, stored, ypt, tl, report):
    new = plain(path)
    tag = tag_of(path) or "20261230"
    stored_by_id = {m.get("MemberID"): m for m in stored}
    ypt_by_id = {y.get("MemberID"): y for y in ypt}
    tl_trained = defaultdict(list)
    for t in tl:
        tl_trained[t.get("MemberID")].append(t)
    hdr_new = set(new[0].keys()) if new else set()
    missing_cols = [c for c in MATRIX_COURSES if c not in hdr_new]
    rows, notes = [], []
    seen = set()
    for n in new:
        mid = n.get("MemberID", "")
        if not mid:
            continue
        seen.add(mid)
        old = stored_by_id.get(mid)
        row = {"MemberID": mid, "Name": n.get("Name", "")}
        # keep the stored Position(s) text (includes Parent and functional roles used by the parent-only rule)
        row["Position(s)"] = old.get("Position(s)", "") if old else (n.get("Position(s)", "") or "")
        # YPT: keep the stored YPT dataset value (completion + expiration); the course matrix only has completion dates
        y = ypt_by_id.get(mid)
        if y and (y.get("YPT Expiration") or "").strip():
            exp = (y.get("YPT Expiration") or "").strip()
            comp = (y.get("YPT Completion") or "").strip()
            exp = exp if exp.lower().startswith("exp") else "exp " + exp
            row["YPT"] = f"{comp} ({exp})" if comp else f"({exp})"
        elif y:
            row["YPT"] = ""
        else:
            row["YPT"] = old.get("YPT", "") if old else ""
            if row["YPT"]:
                notes.append(f"{row['Name']} ({mid}) not in YPT dataset; kept stored matrix YPT {row['YPT']}")
        for c in MATRIX_COURSES:
            v = _latest_first(_matrix_cell(n.get(c, ""))) if c in hdr_new else ""
            stt = (n.get(c + " Status", "") or "").strip().lower()
            if v and stt in ("not completed",):
                notes.append(f"{row['Name']}: {c} has '{v}' but status '{stt}'; left blank")
                v = ""
            if not v and old and "trained per trained leader" in (old.get(c, "") or "").lower():
                v = old.get(c, "")
                notes.append(f"{row['Name']}: {c} kept stored note '{v}' (course report has no record)")
            row[c] = v
        rows.append(row)
    kept = []
    for m in stored:
        if m.get("MemberID") in seen:
            continue
        if m.get("MemberID") == "900000005":
            notes.append("dropped retired Sample Adult Q ID 900000005 (alias of 900000006, which is in the new matrix)")
            continue
        kept.append(m)
        notes.append(f"kept stored matrix row for {m.get('Name')} ({m.get('MemberID')}), not in the Dec 30 course matrix")
    allrows = rows + kept
    counts = {}
    for c in MATRIX_COURSES:
        vals = [r.get(c, "") for r in allrows if (r.get(c) or "").strip()]
        counts[c] = {"records": len(vals)}
    txt = csv_text(MATRIX_HDR, [[r.get(c, "") for c in MATRIX_HDR] for r in allrows])
    return {"csv": txt, "file": f"t456_course_matrix_{tag}.csv", "rows": allrows,
            "report": {"file": f"t456_course_matrix_{tag}.csv", "source": path, "rows": len(allrows), "from_export": len(rows),
                       "columns_missing_in_export": missing_cols, "counts": counts, "notes": notes}}

def _tracker_val(v):
    v = (v or "").strip()
    if not v:
        return ""
    if "never" in v.lower() or "trained per" in v.lower():
        return "done"
    m = re.search(r"exp\s+(\d{1,2}/\d{1,2}/\d{4})", v) or re.search(r"(\d{1,2}/\d{1,2}/\d{4})", v)
    d = mdy(m.group(1)) if m else None
    return d.isoformat() if d else ""

def sync_tracker(con, matrix, report):
    """Update Training Tracker course dates (trecs) from the new matrix for leaders already in the tracker.
    Never touches SYT (YPT dataset) or PositionSpecific (Trained Leader). Does not add leaders."""
    leaders = {r[1]: r[0] for r in con.execute("SELECT id, name FROM tleaders")}
    changes, unmatched = [], []
    by_name = {}
    for m in matrix:
        by_name.setdefault(m.get("Name"), m)
    for name, m in by_name.items():
        lid = leaders.get(name)
        if not lid:
            unmatched.append(name)
            continue
        for col, code in TRACKER_CODES.items():
            newv = _tracker_val(m.get(col))
            cur = con.execute("SELECT val FROM trecs WHERE leader_id=? AND code=?", (lid, code)).fetchone()
            curv = cur[0] if cur else None
            if newv:
                if curv != newv:
                    con.execute("INSERT INTO trecs VALUES(?,?,?) ON CONFLICT DO UPDATE SET val=excluded.val", (lid, code, newv))
                    changes.append([name, code, curv, newv])
            elif curv and curv != "missing-data":
                con.execute("UPDATE trecs SET val='missing-data' WHERE leader_id=? AND code=?", (lid, code))
                changes.append([name, code, curv, "missing-data"])
    return {"changes": changes, "matrix_names_not_in_tracker": unmatched}

# ---------------------------------------------------------------- MBC pages
COMPOUND = ["Signs, Signals, and Codes"]
MB_ALIAS = {"signs signals and codes": "Signs, Signals, and Codes", "artificial intelligence (ai)": "Artificial Intelligence (AI)"}

def parse_mbc_pages(pages, lp, adults_lp, report):
    recs = []
    per_page = OrderedDict()
    pag = {}
    for f in pages:
        lines = rd(f).splitlines()
        cur = None
        n = 0
        active = None
        nums = []
        for ln in lines:
            s = ln.strip()
            if re.match(r"- row \[ref=", s):
                if cur and cur.get("cells"):
                    recs.append(cur); n += 1
                cur = {"file": os.path.basename(f), "cells": [], "name": None, "type": None}
                continue
            m = re.match(r'- listitem "(\d+)"( \[active\])?', s)
            if m:
                nums.append(int(m.group(1)))
                if m.group(2):
                    active = int(m.group(1))
            if cur is None:
                continue
            m = re.match(r"""- '?cell "(.*)" \[ref=[^\]]+\]'?:?$""", s)
            if m:
                cur["cells"].append(m.group(1)); continue
            m = re.match(r"- generic \[ref=[^\]]+\]: (.+)$", s)
            if m and cur["name"] is None and len(cur["cells"]) == 1:
                cur["name"] = m.group(1).strip().strip('"')
            m2 = re.match(r'- generic "(Adult|Youth)"', s)
            if m2:
                cur["type"] = m2.group(1)
        if cur and cur.get("cells"):
            recs.append(cur); n += 1
        per_page[os.path.basename(f)] = n
        pag[os.path.basename(f)] = {"active": active, "last": max(nums) if nums else None}
    out = []
    bad = []
    no_badge_counselors = []
    for r in recs:
        c = r["cells"]
        if len(c) < 8 or not r["name"]:
            bad.append({"name": r["name"], "cells": c[:8]}); continue
        namecell, city, zp, dist, youth, avail, badges, cnt = c[:8]
        b = badges
        ph = {}
        for k, comp in enumerate(COMPOUND):
            b = b.replace(comp, f"@@{k}@@")
        bl = [x.strip() for x in b.split(",") if x.strip()]
        bl = [COMPOUND[int(x[2:-2])] if x.startswith("@@") else x for x in bl]
        bl = [MB_ALIAS.get(x.lower(), x) for x in bl]
        # Dec 30 pages list counselors with no active badges as "No active Merit Badge to counsel." (count 0)
        nobadge = [x for x in bl if x.lower().startswith("no active merit badge")]
        if nobadge:
            bl = [x for x in bl if x not in nobadge]
            no_badge_counselors.append(r["name"])
        try:
            cnt_n = int(cnt)
        except ValueError:
            cnt_n = -1
        if cnt_n != len(bl):
            bad.append({"name": r["name"], "count": cnt, "parsed": len(bl)})
        out.append({"name": r["name"], "type": r["type"], "city": city, "zip": zp, "dist": dist, "avail": avail, "badges": bl})
    # pagination completeness
    pages_seen = sorted({int(m.group(1)) for f in pages for m in [re.search(r"page(\d+)", os.path.basename(f))] if m})
    if not pages_seen:
        pages_seen = sorted({v["active"] for v in pag.values() if v["active"]})
    last = max([v["last"] for v in pag.values() if v["last"]] or [0])
    complete = bool(last) and pages_seen == list(range(1, last + 1))
    # T456 adults -> mark
    t456 = t456_keys(adults_lp)
    rows = []
    seen = set()
    t456_found = defaultdict(set)
    for o in out:
        loc = f"{o['city']} {o['zip']} ({o['dist']})".strip()
        ks = counselor_keys(o["name"])
        hit = ks & set(t456)
        for b in o["badges"]:
            k = (o["name"], b)
            if k in seen:
                continue
            seen.add(k)
            rows.append([o["name"], b, "456" if hit else "", "", loc, "yes" if hit else ""])
        if hit:
            for kk in hit:
                t456_found[t456[kk]].add(o["name"])
    rows.sort(key=lambda r: (r[1].lower(), r[0].lower()))
    dup = [k for k, v in Counter(o["name"] for o in out).items() if v > 1]
    return {"pages": len(pages), "rows_per_page": dict(per_page), "counselors": len(out), "pairs": len(rows),
            "bad_rows": bad, "no_active_badge_counselors": no_badge_counselors, "duplicate_names": dup, "pagination": pag, "pages_complete": complete,
            "badges": len({b for o in out for b in o["badges"]}),
            "t456_adults_found": {k: sorted(v) for k, v in sorted(t456_found.items())},
            "t456_adults_not_found": sorted(set(t456.values()) - set(t456_found)),
            "counselor_badges": {o["name"]: o["badges"] for o in out if counselor_keys(o["name"]) & set(t456)},
            "_all_counselor_names": sorted({o["name"] for o in out}),
            "rows": rows}

NICK = {"william": ["billy", "bill", "will"], "peter": ["pete"], "benjamin": ["ben"], "daniel": ["dan"],
        "robert": ["rob", "bob"], "matthew": ["matt"], "james": ["jim", "jimmy"], "andrew": ["andy", "drew"], "zachary": ["zach"]}

def counselor_keys(n):
    nk = re.findall(r"\((.*?)\)", n)
    raw = re.sub(r"\(.*?\)", "", n).strip()
    if "," in raw:
        l, f = [x.strip() for x in raw.split(",", 1)]
    else:
        ws = raw.split(); f = " ".join(ws[:-1]); l = ws[-1] if ws else ""
    firsts = [(f.split() or [""])[0].lower()] + [x.split()[0].lower() for x in nk if x.split()]
    return {(l.lower(), x) for x in firsts if x}

def t456_keys(adults_lp):
    idx = {}
    for r in adults_lp:
        first = (r.get("First Name") or "").lower()
        last = (r.get("Last Name") or "").lower()
        nm = name_of(r.get("First Name"), r.get("Last Name"))
        fs = {first} | set(NICK.get(first, []))
        if r.get("Nickname"):
            fs.add(r["Nickname"].lower())
        for f in fs:
            if f and last:
                idx[(last, f)] = nm
    return idx

MBC_PAGE_PATTERNS = ["13_mb_counselors_page*.txt", "13_mb_counselors_Council_page*.txt"]

def _mbc_clean(n):
    return " ".join((n or "").casefold().split())

def _mbc_base(n):
    return _mbc_clean(re.sub(r"\(.*?\)", "", n or ""))

def _mbc_redundant_variant(a, b):
    """Scoutbook sometimes adds the first name again as a nickname: Green, Christopher (Christopher)."""
    def canonical(n):
        m = re.fullmatch(r"\s*([^,]+),\s*([^()]+?)(?:\s*\(([^()]*)\))?\s*", n or "")
        if not m:
            return _mbc_clean(n)
        last, first, nick = m.groups()
        if nick and _mbc_clean(nick) != _mbc_clean(first):
            return _mbc_clean(n)
        return _mbc_clean(last) + ", " + _mbc_clean(first)
    return canonical(a) == canonical(b)

def _mbc_badge_key(b):
    b = " ".join((b or "").casefold().split())
    return {"artificial intelligence (ai)": "artificial intelligence",
            "signs signals and codes": "signs, signals, and codes"}.get(b, b)

def _mbc_same_person(a, b):
    def parts(n):
        n = re.sub(r"\(.*?\)", "", n or "").strip()
        if "," in n:
            last, first = n.split(",", 1)
        else:
            ws = n.split()
            first, last = " ".join(ws[:-1]), (ws[-1] if ws else "")
        return first.strip().casefold(), last.strip().casefold()
    fa, la = parts(a); fb, lb = parts(b)
    if not la or la != lb:
        return False
    def forms(n):
        names = {parts(n)[0].split()[0]} if parts(n)[0] else set()
        names |= {x.strip().casefold().split()[0] for x in re.findall(r"\((.*?)\)", n or "") if x.strip()}
        for formal, nicks in NICK.items():
            if names & ({formal} | set(nicks)):
                names |= {formal} | set(nicks)
        return names
    return bool(forms(a) & forms(b))

def retain_mbc(con, result, pages, mtag):
    """Keep counselors absent from this search, flagged. Existing troop/manual counselor entries are never changed."""
    previous, previous_fn = db_csv(con, "mbcarea")
    fresh = result["rows"]
    present = set(result.pop("_all_counselor_names", []))
    exact = {_mbc_clean(n) for n in present}
    council = any("_Council_" in os.path.basename(f) for f in pages)
    d = dt.datetime.strptime(mtag, "%Y%m%d").date()
    month = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][d.month-1]
    flag = f"not in {month} {d.day} {'Council ' if council else ''}search"
    merged = [list(r) + [""] for r in fresh]
    retained = []
    renamed = {}
    seen = set()
    for r in previous:
        n = r.get("Counselor", "")
        if _mbc_clean(n) in exact:
            continue
        variants = [x for x in present if _mbc_redundant_variant(n, x)]
        if len(variants) == 1:
            renamed[n] = variants[0]
            continue
        key = (n, r.get("Badge", ""))
        if key in seen:
            continue
        seen.add(key)
        retained.append([n, r.get("Badge", ""), r.get("Unit", ""), r.get("District", ""),
                         r.get("Location", ""), r.get("T456_Adult", ""), flag])
    merged += retained
    merged.sort(key=lambda r: (r[1].lower(), r[0].lower()))

    by_new = defaultdict(set)
    for r in fresh:
        by_new[r[0]].add(_mbc_badge_key(r[1]))
    def confirmed(n, b):
        return any(_mbc_badge_key(b) in bs and _mbc_same_person(n, c) for c, bs in by_new.items())

    manual = defaultdict(set)
    mp = os.path.join(ROOT, "data", "seed", "mbc_counselors.csv")
    if os.path.isfile(mp):
        for r in plain(mp):
            for b in re.split(r"[;|]", r.get("badges", "")):
                if b.strip():
                    manual[r.get("counselor", "")].add(b.strip())
    manual_status = {}
    for n, bs in manual.items():
        yes = sorted(b for b in bs if confirmed(n, b))
        manual_status[n] = {"registered_in_scoutbook": yes, "manual_kept": sorted(bs - set(yes))}
    portal_missing = [[n, b] for n, b in con.execute("SELECT l.name,m.badge FROM mbc m JOIN mleaders l ON l.id=m.leader_id ORDER BY l.name,m.badge")
                      if not confirmed(n, b)]

    old_names = {r.get("Counselor", "") for r in previous}
    def counts(data):
        c = defaultdict(set)
        for n, b in data:
            c[b].add(n)
        return c
    co = counts((r.get("Counselor", ""), r.get("Badge", "")) for r in previous)
    cf = counts((r[0], r[1]) for r in fresh)
    cm = counts((r[0], r[1]) for r in merged)
    cr = counts((r[0], r[1]) for r in retained)
    ep = os.path.join(ROOT, "app", "seedref", "eagle_mbc_coverage.csv")
    eagle = [r.get("badge", "") for r in plain(ep)] if os.path.isfile(ep) else []
    ret_names = sorted({r[0] for r in retained})
    result["retention"] = {
        "previous_file": previous_fn, "previous_counselors": len(old_names),
        "flag": flag, "retained_counselors": len(ret_names), "retained_pairs": len(retained),
        "retained_names": ret_names, "name_variants": renamed,
        "new_counselors": sorted(n for n in present - old_names if n not in set(renamed.values())),
        "merged_counselors": len({r[0] for r in merged}), "merged_pairs": len(merged),
        "eagle_coverage": {b: {"previous": len(co[b]), "search": len(cf[b]), "with_retained": len(cm[b]), "retained": len(cr[b])} for b in eagle},
        "badges_only_covered_by_retained": sorted(b for b in co if co[b] and not cf[b]),
        "low_coverage_affected": {b: {"previous": len(co[b]), "search": len(cf[b]), "with_retained": len(cm[b])}
                                  for b in sorted(cr) if len(cf[b]) <= 10},
    }
    result["manual_overrides"] = manual_status
    result["portal_entries_kept_not_confirmed"] = portal_missing
    return csv_text(["Counselor", "Badge", "Unit", "District", "Location", "T456_Adult", "Flag"], merged)

def compare_mbc(path, rows):
    old = clean(csv.DictReader(open(path, encoding="utf-8-sig")))
    ok = {(r["Counselor"], r["Badge"]) for r in old}
    nk = {(r[0], r[1]) for r in rows}
    oloc = {(r["Counselor"], r["Badge"]): (r.get("Location"), r.get("Unit"), r.get("T456_Adult")) for r in old}
    nloc = {(r[0], r[1]): (r[4], r[2], r[5]) for r in rows}
    field_diff = [k for k in ok & nk if oloc[k] != nloc[k]]
    return {"old_pairs": len(ok), "new_pairs": len(nk), "identical_pairs": ok == nk,
            "only_old": sorted(ok - nk)[:50], "only_new": sorted(nk - ok)[:50],
            "field_differences": len(field_diff), "field_examples": [[list(k), oloc[k], nloc[k]] for k in field_diff[:10]],
            "old_counselors": len({r["Counselor"] for r in old}), "new_counselors": len({r[0] for r in rows})}

if __name__ == "__main__":
    main()
