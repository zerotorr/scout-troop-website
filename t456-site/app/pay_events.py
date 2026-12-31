"""Troop 456 'Upcoming & recent events' view — leaders only, read-only.

Calendar source is the troop's own `events` table (the same records as
/calendar.ics). The site does not pull a Scoutbook ICS feed.

Does not import or read 789 or Pack 123 payment or calendar data.
Pins and aliases here are config, not money entries.
"""
from __future__ import annotations

import datetime as dt
import re
import zoneinfo
from collections import defaultdict

import pay_sync as S

ET = zoneinfo.ZoneInfo("America/New_York")

# ---------------------------------------------------------------------------
# Troop 456 config (this unit only)
# ---------------------------------------------------------------------------
T456 = {
    "unit": "Troop 456",
    "calendar_source": "events",
    "calendar_source_label": (
        "Troop 456 troop calendar (the events table; same records as the "
        "public calendar and /calendar.ics). The site does not pull a "
        "Scoutbook ICS feed."
    ),
    "uid_fmt": "t456-event-{id}@troop456",
    # Title phrases that mark a calendar event as a paid event (lowercase).
    # Matching is substring on the lowercased title after exclusions.
    "paid_event_aliases": [
        "campout",
        "camporee",
        "lock-in",
        "lock in",
        "lockin",
        "summer camp",
        "cabin camping",
        "cabin camp",
        "example mountains",
        "camping",
    ],
    # Leave off the tab until a Scoutbook Charge appears or the list is updated.
    "leave_off_until_charged": [
        "day hike",
        "first day hike",
        "popcorn celebration",
        "scouting for food",
        "court of honor",
        "troop elections",
    ],
    # Config-only pins: (normalized charge description, year or None) -> calendar UID.
    # Empty until a treasurer pin is needed. Not money entries.
    "pins": {},
    "window_before_days": 120,
    "window_after_days": 60,
    "upcoming_days": 90,
    "recent_days": 60,
    "due_soon_days": 14,
    "rounding_e4": 100,  # $0.01
    # Expected current-cycle dues item. The label is "Recharter {year}", which is
    # "Recharter 2027" for the current cycle (scouting year Sep 2026–Aug 2027;
    # fall recharter is for the next calendar year). Match a Recharter Charge
    # whose cycle year is 2026 or 2027. Never match older rows such as
    # "2022 Recharter Dues".
    "expected_recharter": {
        "key": "Recharter",
        "label": "Recharter 2027",  # filled at runtime from current_recharter_year()
        "match_years": "recharter_year_and_prior",  # 2026/2027 for 2027
    },
}

# Distinctive phrases used when matching a Charge to a calendar event.
# "camp", "campout", and "ree" alone are not distinctive (addendum §4.2).
T456_DISTINCTIVE = [
    ("lockin", ["lock-in", "lock in", "lockin"]),
    ("camporee", ["camporee"]),
    ("summer camp", ["summer camp", "example-reservation"]),
    ("cabin camping", ["cabin camping", "cabin camp"]),
    ("example mountains", ["example mountains"]),
    ("new scout campout", ["new scout campout", "example camp"]),
    ("example park", ["example park", "forest park"]),
    ("fall camporee", ["fall camporee"]),
    ("example district camporee", ["example district camporee", "example camp"]),
]

DEADLINE_KW = (
    "due by", "due today", "dues due", "forms due", "medical forms due",
    "quarterly dues due", "due date",
)
EXCLUDE_KW = (
    "roundtable", "round table", "committee meeting", "den meeting",
    "pack meeting", "troop meeting", "plc", "patrol leaders",
    "parent meeting", "charter anniversary", "court of honor",
    "board of review", "scoutmaster conference", "training",
)
FUNDRAISING_KW = (
    "popcorn", "camp card", "storefront donation", "storefront cash",
    "fundraising",
)
DUES_KEY_BITS = (
    "dues", "recharter", "uniform", "class b", "hardgood",
    "registration", "renewal", "postage",
)

STOPWORDS = {
    "the", "a", "an", "of", "and", "or", "to", "for", "from", "at", "in", "on",
    "with", "by", "scout", "scouts", "troop", "pack", "day", "weekend",
    "charge", "payment", "credit", "debit", "deposit", "balance", "fee", "fees",
    "ticket", "reservation", "adult", "attendee", "leftover", "year",
    "did", "not", "attend", "february", "january", "march", "april", "may",
    "june", "july", "august", "september", "october", "november", "december",
}


def today():
    return dt.datetime.now(ET).date()


def compact(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def norm(s):
    s = (s or "").strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*-\s*(charge|payment|credit|debit)\s*$", "", s)
    s = re.sub(r"\s*\$?\s*\d+(\.\d+)?\s*$", "", s)
    return s.strip(" -:/")


def tokens(s):
    s = re.sub(r"[^a-z0-9+ ]", " ", norm(s))
    return {p for p in s.split() if len(p) >= 3 and p not in STOPWORDS}


def is_deadline_title(title):
    t = (title or "").lower()
    return any(k in t for k in DEADLINE_KW)


def is_excluded_title(title):
    t = " " + (title or "").lower() + " "
    if is_deadline_title(title):
        return False
    if any(k in t for k in EXCLUDE_KW):
        return True
    if re.search(r"\b(troop|pack|den|committee|parent|plc|oa)\b.*\bmeeting\b", t):
        return True
    if re.search(r"\bmeeting\b", t) and "merit badge" not in t:
        return True
    return False


def title_looks_paid(title):
    t = (title or "").lower()
    if is_deadline_title(title) or is_excluded_title(title):
        return False
    leave = T456["leave_off_until_charged"]
    if any(k in t for k in leave):
        return False
    return any(k in t for k in T456["paid_event_aliases"])


def is_fundraising(key, desc=""):
    text = " ".join((key or "", desc or "")).lower()
    return any(k in text for k in FUNDRAISING_KW)


def is_dues_or_order(key, desc=""):
    k = (key or "").lower()
    d = (desc or "").lower()
    if any(x in k for x in DUES_KEY_BITS):
        return True
    if any(x in d for x in ("quarterly dues", "class b", "recharter", "hardgood", "renewal", "postage", "registration")):
        return True
    return False


def event_local_dates(row):
    """Inclusive local start/end dates. All-day `events.end` is already inclusive
    (the public .ics writes exclusive DTEND as end+1 day). Timed events that
    end at midnight use the previous date as the last local day."""
    start = row["start"] or ""
    end = row["end"] or start
    start_d = dt.date.fromisoformat(start[:10])
    end_d = dt.date.fromisoformat(end[:10]) if end[:10] else start_d
    allday = int(row["allday"] or 0)
    if not allday:
        rest = end[10:].replace("T", "")
        clock = rest[:5] if rest else ""
        if clock in ("00:00", "0:00") and end_d > start_d:
            end_d = end_d - dt.timedelta(days=1)
    if end_d < start_d:
        end_d = start_d
    return start_d, end_d


def load_calendar(c):
    rows = [dict(r) for r in c.execute(
        "SELECT id,title,start,end,allday,location,description,category FROM events"
    )]
    out = []
    for r in rows:
        try:
            start_d, end_d = event_local_dates(r)
        except ValueError:
            continue
        uid = T456["uid_fmt"].format(id=r["id"])
        role = "other"
        if is_deadline_title(r["title"] or ""):
            role = "deadline"
        elif is_excluded_title(r["title"] or ""):
            role = "exclude"
        elif title_looks_paid(r["title"] or ""):
            role = "paid_candidate"
        elif (r.get("category") or "").lower() == "campout" and not any(
            k in (r["title"] or "").lower() for k in T456["leave_off_until_charged"]
        ):
            # T456 marks campouts in the calendar category; still require the
            # title not be an excluded meeting-type event.
            role = "paid_candidate"
        out.append({
            "id": r["id"],
            "uid": uid,
            "title": r["title"] or "Event",
            "start": r["start"],
            "end": r["end"],
            "allday": int(r["allday"] or 0),
            "start_date": start_d,
            "end_date": end_d,
            "year": start_d.year,
            "location": r.get("location") or "",
            "description": r.get("description") or "",
            "category": r.get("category") or "",
            "role": role,
        })
    return out


def parse_log_date(s):
    s = (s or "")[:10]
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def in_window(log_d, ev, before=None, after=None):
    before = T456["window_before_days"] if before is None else before
    after = T456["window_after_days"] if after is None else after
    return (ev["start_date"] - dt.timedelta(days=before)) <= log_d <= (ev["end_date"] + dt.timedelta(days=after))


def interval_distance(log_d, ev):
    if log_d < ev["start_date"]:
        return (ev["start_date"] - log_d).days
    if log_d > ev["end_date"]:
        return (log_d - ev["end_date"]).days
    return 0


def pin_uid(charge):
    desc = norm(charge.get("description") or "")
    years = [int(y) for y in re.findall(r"\b(20\d{2})\b", charge.get("description") or "")]
    pins = T456["pins"]
    for y in years or [None]:
        if (desc, y) in pins:
            return pins[(desc, y)]
    if (desc, None) in pins:
        return pins[(desc, None)]
    return None


def distinctive_overlap(charge, ev):
    """True when charge and event share a distinctive alias, not just camp/campout/ree."""
    blob = " ".join([
        charge.get("charge_key") or "",
        charge.get("description") or "",
        ev.get("title") or "",
        (ev.get("description") or "")[:80],
        ev.get("location") or "",
    ]).lower()
    compact_blob = compact(blob)
    key = compact(charge.get("charge_key") or "")
    desc_c = compact(charge.get("description") or "")
    title_c = compact(ev.get("title") or "")
    loc_c = compact(ev.get("location") or "")
    ev_c = title_c + loc_c + compact((ev.get("description") or "")[:80])

    for phrase, ev_phrases in T456_DISTINCTIVE:
        ph = compact(phrase)
        if ph in key or ph in desc_c:
            if any(compact(p) in ev_c for p in ev_phrases) or ph in ev_c:
                return True
    # Direct distinctive token overlap (ignore generic camp/campout/camping/ree)
    generic = {"camp", "campout", "camping", "ree", "out", "park", "state", "national"}
    ct = tokens((charge.get("charge_key") or "") + " " + (charge.get("description") or "")) - generic
    et = tokens((ev.get("title") or "") + " " + (ev.get("location") or "")) - generic
    if ct and et and (ct & et):
        return True
    return False


def year_agrees(charge, ev):
    text = " ".join((charge.get("description") or "", charge.get("charge_key") or ""))
    years = {int(y) for y in re.findall(r"\b(20\d{2})\b", text)}
    if not years:
        return True
    ev_year = ev["year"]
    # Event year, or school year ending in that event year (year-1).
    return ev_year in years or (ev_year - 1) in years


def match_charge_to_events(charge, events):
    log_d = parse_log_date(charge.get("log_date"))
    if not log_d:
        return "no_date", None, []
    pinned = pin_uid(charge)
    if pinned:
        ev = next((e for e in events if e["uid"] == pinned), None)
        if ev:
            return "matched", ev, [ev]
    cands = []
    for ev in events:
        if ev["role"] == "deadline":
            continue
        if not in_window(log_d, ev):
            continue
        if not year_agrees(charge, ev):
            continue
        if not distinctive_overlap(charge, ev):
            continue
        cands.append((interval_distance(log_d, ev), ev))
    cands.sort(key=lambda x: (x[0], x[1]["start_date"], x[1]["id"]))
    if not cands:
        return "unmatched", None, []
    best = cands[0][0]
    ties = [ev for dist, ev in cands if dist == best]
    if len(ties) == 1:
        return "matched", ties[0], [e for _, e in cands]
    return "needs_review", None, ties


def _person_key(r):
    if r.get("pkey"):
        return r["pkey"]
    return "U:" + (r.get("bsa_member_id") or "unknown")


def _tx_name(r):
    return (" ".join((r.get("first_name") or "", r.get("last_name") or "")).strip() or "Unknown")


def _headline_balances(c):
    """Format B headline is the computed balance (v1)."""
    out = {}
    for r in c.execute("SELECT * FROM pay_sb_balances"):
        r = dict(r)
        # Prefer Scoutbook Net Change when present; otherwise computed balance.
        net = r.get("net_change_e4")
        if net is None:
            net = r.get("balance_e4") or 0
        out[r["person_key"]] = int(net)
    return out


def _event_like_and_dues(c):
    rows = [dict(r) for r in c.execute(
        "SELECT * FROM pay_sb_tx WHERE removed_in_export=0"
    )]
    event_like = []
    dues = []
    for r in rows:
        if r["payment_type"] not in ("Charge", "Debit"):
            continue
        if r.get("is_account_credit"):
            continue
        key = r.get("charge_key") or ""
        desc = r.get("description") or ""
        if is_fundraising(key, desc):
            continue
        if is_dues_or_order(key, desc):
            if r["payment_type"] == "Charge":
                dues.append(r)
            continue
        if r["payment_type"] == "Debit" and "fee" in (desc + " " + key).lower() and "camp" not in (desc + key).lower():
            continue
        event_like.append(r)
    payments = [r for r in rows if r["payment_type"] in ("Payment", "Credit") and not r.get("is_account_credit") and not is_fundraising(r.get("charge_key") or "", r.get("description") or "")]
    return event_like, dues, payments, rows


def _apply_payments(charge_rows, payment_rows):
    """Map payments/credits onto charges, then to the charge's event uid."""
    by_id = {r["payment_log_id"]: r for r in charge_rows}
    applied = defaultdict(list)  # charge payment_log_id -> payment rows
    for p in payment_rows:
        aid = p.get("apply_to_payment_log_id") or ""
        if aid and aid in by_id:
            applied[aid].append(p)
            continue
        # Same mapped key, not already applied via Apply To a different charge
        key = p.get("charge_key") or ""
        if not key:
            continue
        # attach later per person+event using event of charges with same key in window
        applied.setdefault("_by_key:"+key, []).append(p)
    return applied, by_id


def _group_alias_year(charge):
    key = charge.get("charge_key") or norm(charge.get("description") or "") or "Charge"
    year = S.charge_cycle_year(charge)
    return ("%s %s" % (key, year)).strip() if year else key


def _person_record(r, roster):
    pk = _person_key(r)
    rp = roster.get(r.get("pkey") or "")
    if rp:
        name, kind, family = rp["name"], rp["kind"], rp.get("family") or ""
    else:
        name = _tx_name(r)
        mt = (r.get("member_type") or "").lower()
        if mt.startswith("adult") or (r.get("pkey") or "").startswith("A:"):
            kind = "adult"
        elif (r.get("pkey") or "").startswith("S:"):
            kind = "scout"
        else:
            kind = "unknown"
        family = r.get("last_name") or ""
    return {
        "person_key": pk,
        "pkey": r.get("pkey"),
        "name": name,
        "kind": kind,
        "family": family,
        "bsa_member_id": r.get("bsa_member_id") or "",
        "due_e4": 0,
        "paid_e4": 0,
        "txs": [],
    }


def _status_for(person, ev_started, due_soon, net_e4, today_d):
    due = person["due_e4"]
    paid = person["paid_e4"]
    tol = T456["rounding_e4"]
    if due <= 0:
        person["st"] = "—"
        person["owed_e4"] = 0
        person["overdue"] = False
        person["due_soon"] = False
        return
    person["owed_e4"] = max(0, due - paid)
    covered = paid + tol >= due
    if covered:
        person["st"] = "Paid"
    elif paid > 0:
        person["st"] = "Partial"
    else:
        person["st"] = "Owed"
    uncovered = (not covered)
    person["due_soon"] = bool(uncovered and due_soon and not ev_started)
    # Overdue: event has started (or related due date passed) AND headline net is negative.
    person["overdue"] = bool(uncovered and ev_started and (net_e4 is not None) and net_e4 < 0)


def _summarize_people(people, ev, nets, today_d, related_due_date=None):
    started = ev["start_date"] <= today_d
    due_date = related_due_date or ev["start_date"]
    due_soon = (today_d <= due_date <= today_d + dt.timedelta(days=T456["due_soon_days"]))
    # If a related due date has passed, overdue can also trigger (with negative net).
    started_or_due_passed = started or (related_due_date is not None and related_due_date < today_d)
    dues = []
    paids = parts = oweds = overdues = due_soons = 0
    amounts = []
    outstanding = 0
    for p in people:
        _status_for(p, started_or_due_passed, due_soon, nets.get(p["person_key"]), today_d)
        if p["due_e4"] > 0:
            amounts.append(p["due_e4"])
            dues.append(p)
            if p["st"] == "Paid":
                paids += 1
            elif p["st"] == "Partial":
                parts += 1
            else:
                oweds += 1
            if p.get("overdue"):
                overdues += 1
            if p.get("due_soon"):
                due_soons += 1
            outstanding += p["owed_e4"]
    people.sort(key=lambda x: (x.get("family") or "", x["name"] or ""))
    amt_label = ""
    if amounts:
        lo, hi = min(amounts), max(amounts)
        amt_label = S.money_e4(lo) if lo == hi else (S.money_e4(lo) + "\u2013" + S.money_e4(hi))
    return {
        "n_charged": len(dues),
        "n_paid": paids,
        "n_partial": parts,
        "n_owed": oweds,
        "n_overdue": overdues,
        "n_due_soon": due_soons,
        "amount_label": amt_label,
        "outstanding_e4": outstanding,
        "people": people,
        "started": started,
        "due_soon_event": bool(due_soons),
    }


def build_events_view(c, today_d=None):
    """Assemble Upcoming, Recent, unmatched charged groups, and the dues strip."""
    S.ensure_schema(c)
    today_d = today_d or today()
    cal = load_calendar(c)
    roster = {p["pkey"]: p for p in S.roster_index(c)["people"]}
    nets = _headline_balances(c)
    event_like, dues_charges, payments, all_rows = _event_like_and_dues(c)

    # Match event-like charges to calendar events
    matches = []
    for ch in event_like:
        status, chosen, cands = match_charge_to_events(ch, cal)
        matches.append((ch, status, chosen, cands))

    charges_by_uid = defaultdict(list)
    unmatched_groups = defaultdict(list)
    review_groups = defaultdict(list)
    for ch, status, chosen, cands in matches:
        if status == "matched" and chosen:
            charges_by_uid[chosen["uid"]].append(ch)
        elif status == "needs_review":
            review_groups[_group_alias_year(ch)].append((ch, cands))
        else:
            unmatched_groups[_group_alias_year(ch)].append(ch)

    # Payments linked to a matched charge, or same charge_key as those charges
    charge_id_to_uid = {}
    for uid, chs in charges_by_uid.items():
        for ch in chs:
            charge_id_to_uid[ch["payment_log_id"]] = uid
    pays_by_uid = defaultdict(list)
    for p in payments:
        aid = p.get("apply_to_payment_log_id") or ""
        if aid and aid in charge_id_to_uid:
            pays_by_uid[charge_id_to_uid[aid]].append(p)
            continue
        # same key as a matched charge, and log date in that event's window
        key = p.get("charge_key") or ""
        log_d = parse_log_date(p.get("log_date"))
        if not key or not log_d:
            continue
        for uid, chs in charges_by_uid.items():
            ev = next((e for e in cal if e["uid"] == uid), None)
            if not ev or not in_window(log_d, ev):
                continue
            if any((ch.get("charge_key") or "") == key for ch in chs):
                # Don't double-count if already applied via Apply To a charge in this event
                if aid and aid in charge_id_to_uid:
                    break
                pays_by_uid[uid].append(p)
                break

    def pack_event(ev, chs, pays):
        people = {}
        def ensure(r):
            pk = _person_key(r)
            if pk not in people:
                people[pk] = _person_record(r, roster)
            return people[pk]
        for ch in chs:
            p = ensure(ch)
            p["due_e4"] += abs(ch["amount_e4"] or 0)
            p["txs"].append(ch)
        for pay in pays:
            p = ensure(pay)
            amt = pay["amount_e4"] or 0
            p["paid_e4"] += amt if amt > 0 else abs(amt)
            p["txs"].append(pay)
        rec = _summarize_people(list(people.values()), ev, nets, today_d)
        rec.update(ev)
        rec["not_yet_charged"] = rec["n_charged"] == 0
        rec["related_deadline"] = None
        return rec

    upcoming_cut = today_d + dt.timedelta(days=T456["upcoming_days"])
    recent_cut = today_d - dt.timedelta(days=T456["recent_days"])
    upcoming, recent = [], []
    seen = set()
    # Paid events: alias-list (or matched charges), not deadlines.
    paid_uids = set(charges_by_uid)
    for ev in cal:
        if ev["role"] == "paid_candidate" or ev["uid"] in paid_uids:
            paid_uids.add(ev["uid"])

    for ev in cal:
        if ev["uid"] not in paid_uids:
            continue
        rec = pack_event(ev, charges_by_uid.get(ev["uid"], []), pays_by_uid.get(ev["uid"], []))
        if today_d <= ev["start_date"] <= upcoming_cut:
            upcoming.append(rec)
            seen.add(ev["uid"])
        elif recent_cut <= ev["end_date"] <= today_d and ev["uid"] not in seen:
            recent.append(rec)
            seen.add(ev["uid"])
    upcoming.sort(key=lambda e: (e["start_date"], e["title"]))
    recent.sort(key=lambda e: (e["end_date"], e["title"]), reverse=True)

    # Deadline items may flag the dues strip (not event cards).
    deadlines = [ev for ev in cal if ev["role"] == "deadline"]

    def pack_group(label, chs, needs_review=False, cands=None):
        people = {}
        dates = []
        def ensure(r):
            pk = _person_key(r)
            if pk not in people:
                people[pk] = _person_record(r, roster)
            return people[pk]
        for ch in chs:
            p = ensure(ch)
            p["due_e4"] += abs(ch["amount_e4"] or 0)
            p["txs"].append(ch)
            d = parse_log_date(ch.get("log_date"))
            if d:
                dates.append(d)
        # Apply payments with same key
        keys = {(ch.get("charge_key") or "") for ch in chs}
        ids = {ch["payment_log_id"] for ch in chs}
        for pay in payments:
            aid = pay.get("apply_to_payment_log_id") or ""
            if aid in ids or (pay.get("charge_key") or "") in keys:
                p = ensure(pay)
                amt = pay["amount_e4"] or 0
                p["paid_e4"] += amt if amt > 0 else abs(amt)
                p["txs"].append(pay)
        fake_ev = {
            "start_date": min(dates) if dates else today_d,
            "end_date": max(dates) if dates else today_d,
            "title": label,
        }
        rec = _summarize_people(list(people.values()), fake_ev, nets, today_d)
        rec["label"] = label
        rec["needs_review"] = needs_review
        rec["candidate_titles"] = [e["title"] for e in (cands or [])]
        rec["first_date"] = min(dates).isoformat() if dates else ""
        rec["last_date"] = max(dates).isoformat() if dates else ""
        rec["n_charges"] = len(chs)
        years = {S.charge_cycle_year(ch) for ch in chs}
        rec["cycle_year"] = years.pop() if len(years) == 1 else None
        rec["expected"] = False
        rec["not_yet_charged"] = rec["n_charged"] == 0
        return rec

    unmatched = []
    for label, chs in sorted(unmatched_groups.items()):
        unmatched.append(pack_group(label, chs, needs_review=False))
    for label, pairs in sorted(review_groups.items()):
        chs = [p[0] for p in pairs]
        cands = pairs[0][1] if pairs else []
        unmatched.append(pack_group(label, chs, needs_review=True, cands=cands))
    unmatched.sort(key=lambda g: (g.get("last_date") or "", g["label"]), reverse=True)

    # Dues & orders strip
    dues_groups = defaultdict(list)
    for ch in dues_charges:
        dues_groups[_group_alias_year(ch)].append(ch)
    # payments toward dues
    dues_ids = {ch["payment_log_id"] for ch in dues_charges}
    dues_keys = {(ch.get("charge_key") or "") for ch in dues_charges}
    dues_pays = []
    for p in payments:
        aid = p.get("apply_to_payment_log_id") or ""
        if aid in dues_ids or (p.get("charge_key") or "") in dues_keys:
            if not is_fundraising(p.get("charge_key") or "", p.get("description") or ""):
                dues_pays.append(p)
    dues_strip = []
    for label, chs in sorted(dues_groups.items()):
        # related calendar deadline?
        related = None
        lab_l = label.lower()
        for ev in deadlines:
            if any(k in ev["title"].lower() for k in ("dues", "recharter", "registration", "medical")):
                related = ev
                break
        rec = pack_group(label, chs)
        rec["related_deadline"] = related
        if related:
            rec2_people = rec["people"]
            rec_extra = _summarize_people(rec2_people, {
                "start_date": related["start_date"],
                "end_date": related["end_date"],
                "title": label,
            }, nets, today_d, related_due_date=related["start_date"])
            rec.update({k: rec_extra[k] for k in (
                "n_charged", "n_paid", "n_partial", "n_owed", "n_overdue",
                "n_due_soon", "amount_label", "outstanding_e4", "people",
                "started", "due_soon_event",
            )})
        dues_strip.append(rec)

    # Split dues into the current scouting / recharter cycle vs past years.
    dues_cur, dues_past = [], []
    for rec in dues_strip:
        if S.is_current_cycle_year(rec.get("cycle_year"), today_d):
            dues_cur.append(rec)
        else:
            dues_past.append(rec)
    ry = S.current_recharter_year(today_d)
    expected_label = S.expected_recharter_label(today_d)
    # Config alias: expected label is "Recharter 2027" this cycle.
    T456["expected_recharter"]["label"] = expected_label
    has_cur_recharter = any(
        "recharter" in (d.get("label") or "").lower() and str(ry) in (d.get("label") or "")
        for d in dues_cur
    )
    if not has_cur_recharter:
        dues_cur.insert(0, {
            "label": expected_label,
            "cycle_year": ry,
            "expected": True,
            "not_yet_charged": True,
            "n_charged": 0,
            "n_paid": 0,
            "n_partial": 0,
            "n_owed": 0,
            "n_overdue": 0,
            "n_due_soon": 0,
            "amount_label": "",
            "outstanding_e4": 0,
            "people": [],
            "first_date": "",
            "last_date": "",
            "needs_review": False,
            "n_charges": 0,
        })

    return {
        "today": today_d,
        "calendar_source_label": T456["calendar_source_label"],
        "upcoming": upcoming,
        "recent": recent,
        "unmatched": unmatched,
        "dues": dues_cur,
        "dues_past": dues_past,
        "deadlines": deadlines,
        "n_calendar": len(cal),
        "n_event_like": len(event_like),
        "recharter_year": ry,
        "scouting_year": S.scouting_year_bounds(today_d),
    }
