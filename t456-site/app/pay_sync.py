"""Troop 456 Scoutbook Payment Log sync (per-unit store).

Implements the shared PAYMENT_SYNC_SPEC_v1 (Nov 11 2026). Accepts Format A
(Quick Export "Payment Log Detail Report") and Format B (Unit Payment Logs >
Search Transactions > "Download All Member Transactions").

Troop 456 data only: own tables, own alias list, own seed folder. Never writes
789 or Pack 123 ledgers. Scoutbook is read-only; this module never contacts it.
"""
from __future__ import annotations

import csv, io, json, os, re, sqlite3, sys, time, datetime as dt
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

# Amounts are stored as integer 1/10000 dollars (4 decimal places). Display 2.
E4 = 10000
UNIT = "T456"
TYPE_MAP = {"Deposit": "Payment", "Refund": "Credit"}

A_HEADERS = [
    "Member Type", "SB User ID", "BSA Member ID", "First Name", "Middle Name",
    "Last Name", "Nick Name", "Unit Group", "Payment Log ID", "Payment Type",
    "Log Date", "Description", "Amount", "Check or Trxn ID", "Category",
    "Apply Payment Towards", "Net Change", "Notes",
]
B_REQUIRED = [
    "SB User ID", "Member ID", "First Name", "Last Name", "Amount",
    "Payment Log ID", "Payment Type", "Date",
]
B_MAP = {
    "Member ID": "BSA Member ID",
    "Date": "Log Date",
    "Transaction ID": "Check or Trxn ID",
    "NickName": "Nick Name",
}

# Starter aliases for Troop 456 only. Patterns are already normalized.
T456_ALIASES = [
    ("dues", "Dues"),
    ("quarterly dues", "Dues"),
    ("hardgood", "Dues"),
    ("hardgoods", "Dues"),
    ("pack dues", "Dues"),
    ("pack dues 24/25", "Dues"),
    ("pack dues 2025-2026", "Dues"),
    ("scout renewal", "Registration/Dues"),
    ("registration reimbursement", "Registration/Dues"),
    ("scout dues for 2026/2027", "Registration/Dues"),
    ("recharter", "Recharter"),
    ("recharter fee + pack dues", "Recharter"),
    ("recharter fee 2024 + pack dues", "Recharter"),
    ("2022 recharter dues", "Recharter"),
    ("historical recharter dues adjustment 2026", "Recharter"),
    ("historical adult recharter dues adjustment 2026", "Recharter"),
    ("campout", "Campout"),
    ("camporee", "Campout"),
    ("campsgiving", "Campout"),
    ("wintoree", "Campout"),
    ("lake camp", "Campout"),
    ("westmoreland", "Campout"),
    ("spring camp", "Campout"),
    ("spring campout", "Campout"),
    ("spring camp out", "Campout"),
    ("fall camp out", "Campout"),
    ("fall campout", "Campout"),
    ("fall campout 24", "Campout"),
    ("summer camp", "Summer Camp"),
    ("summer camp deposit", "Summer Camp"),
    ("camp example camp", "Summer Camp"),
    ("example camp 2025", "Summer Camp"),
    ("example camp camp scout", "Summer Camp"),
    ("scout day camp", "Day Camp"),
    ("pinewood derby", "Pinewood Derby"),
    ("mount vernon", "Mount Vernon"),
    ("mount vernon trip", "Mount Vernon"),
    ("cuboree", "Cuboree"),
    ("uniform item", "Uniform"),
    ("class b shirts", "Uniform"),
    ("class b order", "Uniform"),
    ("class b shirt", "Uniform"),
    ("popcorn", "Popcorn"),
    ("popcorn sales", "Popcorn"),
    ("popcorn update", "Popcorn"),
    ("popcorn cash donation", "Popcorn"),
    ("paypal payment", "PayPal Payment"),
    ("paypal fees", "PayPal Fees"),
    ("administrative adjustment", "Administrative adjustment"),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS pay_sb_tx (
  payment_log_id TEXT PRIMARY KEY,
  sb_user_id TEXT,
  bsa_member_id TEXT,
  first_name TEXT,
  last_name TEXT,
  nickname TEXT,
  amount_e4 INTEGER NOT NULL,
  apply_to_payment_log_id TEXT,
  apply_payment_towards TEXT,
  category TEXT,
  description TEXT,
  log_date TEXT NOT NULL,
  log_date_raw TEXT,
  notes TEXT,
  payment_type TEXT NOT NULL,
  trxn_id TEXT,
  member_type TEXT,
  unit_group TEXT,
  net_change_e4 INTEGER,
  charge_key TEXT,
  is_account_credit INTEGER DEFAULT 0,
  needs_alias INTEGER DEFAULT 0,
  pkey TEXT,
  match_how TEXT,
  match_note TEXT,
  source_format TEXT,
  source_file TEXT,
  removed_in_export INTEGER DEFAULT 0,
  removed_at INTEGER,
  imported_at INTEGER,
  updated_at INTEGER
);
CREATE TABLE IF NOT EXISTS pay_sb_aliases (
  id INTEGER PRIMARY KEY,
  pattern TEXT NOT NULL UNIQUE,
  charge_key TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pay_sb_sync (
  id INTEGER PRIMARY KEY,
  ts INTEGER,
  source_file TEXT,
  source_format TEXT,
  row_count INTEGER,
  matched INTEGER,
  matched_by_id INTEGER,
  matched_by_name INTEGER,
  unmatched INTEGER,
  credits INTEGER,
  charges INTEGER,
  payments INTEGER,
  debits INTEGER,
  quarantined INTEGER,
  flagged TEXT,
  status TEXT,
  detail TEXT
);
CREATE TABLE IF NOT EXISTS pay_sb_quarantine (
  id INTEGER PRIMARY KEY,
  ts INTEGER,
  source_file TEXT,
  row_json TEXT,
  reason TEXT
);
CREATE TABLE IF NOT EXISTS pay_sb_removed_review (
  payment_log_id TEXT PRIMARY KEY,
  removed_at INTEGER,
  source_file TEXT,
  status TEXT DEFAULT 'pending',
  reviewed_at INTEGER,
  note TEXT
);
CREATE TABLE IF NOT EXISTS pay_sb_balances (
  person_key TEXT PRIMARY KEY,
  pkey TEXT,
  bsa_member_id TEXT,
  name TEXT,
  kind TEXT,
  match_how TEXT,
  balance_e4 INTEGER,
  net_change_e4 INTEGER,
  net_disagree INTEGER DEFAULT 0,
  n_tx INTEGER,
  last_date TEXT,
  flagged TEXT
);
"""

def money_e4(v, signed=True):
    if v is None:
        return ""
    neg = v < 0
    n = abs(v)
    dollars = n // E4
    cents = (n % E4) // 100
    rem = n % 100
    if rem >= 50:
        cents += 1
        if cents == 100:
            dollars += 1
            cents = 0
    s = "$%s.%02d" % (format(dollars, ","), cents)
    if neg:
        return ("-" + s) if signed else s
    return s

def parse_amount(raw):
    """Parse a signed amount into e4 units. Parentheses mean negative. Never flip by type."""
    s = str(raw or "").strip()
    if not s:
        raise ValueError("blank amount")
    s = s.replace(",", "").replace("$", "").replace("\u00a0", " ").strip()
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()
    s = s.replace(" ", "")
    if s.startswith("+"):
        s = s[1:]
    if s.startswith("-"):
        neg = not neg
        s = s[1:]
    if not re.fullmatch(r"\d+(\.\d+)?", s):
        raise ValueError("bad amount %r" % (raw,))
    if "." in s:
        whole, orig = s.split(".", 1)
        frac = (orig + "0000")[:4]
        n = int(whole or "0") * E4 + int(frac)
        if len(orig) > 4 and orig[4].isdigit() and int(orig[4]) >= 5:
            n += 1
    else:
        n = int(s) * E4
    return -n if neg else n

def parse_date(raw):
    """Return (sortable_iso, raw). Accepts Format A timestamps, ISO, and date-only."""
    s = str(raw or "").strip()
    if not s:
        raise ValueError("blank date")
    s_norm = re.sub(r"\s+", " ", s)
    fmts = (
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %I:%M:%S %p",
        "%m/%d/%Y",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %I:%M:%S %p",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y %I:%M %p",
    )
    for fmt in fmts:
        try:
            d = dt.datetime.strptime(s_norm, fmt)
            if "%H" in fmt or "%I" in fmt:
                return d.strftime("%Y-%m-%d %H:%M:%S"), s
            return d.strftime("%Y-%m-%d"), s
        except ValueError:
            continue
    raise ValueError("bad date %r" % (raw,))

_DASH_RE = re.compile(r"[\u2010-\u2015\u2212\uFE58\uFE63\uFF0D–—−]+")
_CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")
_TYPE_SUFF_RE = re.compile(r"\s*[-–—]\s*(charge|payment|credit|debit)\s*$", re.I)
_AMT_SUFF_RE = re.compile(r"\s*\$\s*-?\d[\d,]*(\.\d+)?\s*$")
_DON_SUFF_RE = re.compile(r"\s*[-–—]\s*don\s*\d+\s*$", re.I)

def normalize_text(s):
    t = str(s or "")
    t = _CTRL_RE.sub(" ", t)
    t = _DASH_RE.sub("-", t)
    t = t.lower().strip()
    t = re.sub(r"\s+", " ", t)
    t = _TYPE_SUFF_RE.sub("", t)
    t = _AMT_SUFF_RE.sub("", t)
    t = re.sub(r"\s+", " ", t).strip(" -")
    return t

def norm_name(s):
    t = str(s or "").lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()

def clean_id(s):
    t = str(s or "").strip().strip("'").strip('"').replace(" ", "").replace(",", "")
    if t.endswith(".0") and t[:-2].isdigit():
        t = t[:-2]
    return t

def _open_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")

def _trim_header(h):
    return re.sub(r"\s+", " ", (h or "").replace("\ufeff", "")).strip()

def detect_format(headers):
    hs = {_trim_header(h).lower() for h in headers if _trim_header(h)}
    if "member id" in hs and "payment log id" in hs and "payment type" in hs:
        if "log date" in hs and "net change" in hs:
            return "A"
        if "log date" not in hs:
            return "B"
        return "A" if "net change" in hs else "B"
    if "payment log id" in hs and "payment type" in hs:
        return "A"
    return ""

def _rename_a_header(h):
    n = _trim_header(h)
    low = n.lower()
    if not n:
        return "Member Type"
    if low in ("patrol", "den", "patrol/den", "patrol | den", "den/patrol"):
        return "Unit Group"
    if low in ("nickname", "nick name"):
        return "Nick Name"
    if low == "sb user id":
        return "SB User ID"
    return n

def _find_a_header_row(lines):
    for i, line in enumerate(lines[:20]):
        try:
            cols = next(csv.reader([line]))
        except Exception:
            continue
        joined = " | ".join(_trim_header(c) for c in cols).lower()
        if "payment log id" in joined and "payment type" in joined:
            return i, cols
    raise ValueError("Format A: required headers missing (Payment Log ID / Payment Type)")

def _fix_a_row(fields, headers):
    n = len(fields)
    if n == 18:
        return fields, ""
    if n == 17:
        names = [_rename_a_header(h) for h in headers]
        try:
            apt = names.index("Apply Payment Towards")
        except ValueError:
            apt = 15 if len(names) >= 16 else None
        if apt is not None and apt < n:
            slot = (fields[apt] or "").strip().replace("$", "").replace(",", "")
            slot = slot.replace("(", "").replace(")", "")
            if re.fullmatch(r"-?\d+(\.\d+)?", slot) or slot == "":
                if "Apply Payment Towards" not in names:
                    try:
                        nc = names.index("Net Change")
                    except ValueError:
                        nc = 15
                    fields = fields[:nc] + [""] + fields[nc:]
                else:
                    fields = fields[:apt] + [""] + fields[apt:]
                if len(fields) == 18:
                    return fields, ""
            return None, "17-col row but Apply Payment Towards slot not numeric (%r)" % (slot,)
        return None, "17-col row could not locate Apply Payment Towards slot"
    return None, "unexpected column count %d" % n

def parse_csv_file(path):
    text = _open_text(path)
    lines = text.splitlines()
    if not lines:
        raise ValueError("empty CSV")
    first_idx = 0
    while first_idx < len(lines) and not lines[first_idx].strip():
        first_idx += 1
    if first_idx >= len(lines):
        raise ValueError("empty CSV")
    result = {"format": "", "rows": [], "quarantined": [], "source_file": os.path.basename(path), "error": ""}
    peek_cols = next(csv.reader([lines[first_idx]]))
    peek_fmt = detect_format(peek_cols)
    peek_names = {_trim_header(c) for c in peek_cols}
    if peek_fmt == "B" or (peek_fmt == "" and "Member ID" in peek_names and "Log Date" not in peek_names):
        return _parse_b(text, result)
    try:
        return _parse_a(lines, result)
    except ValueError as e:
        if "Member ID" in peek_names:
            return _parse_b(text, result)
        result["error"] = str(e)
        return result

def _parse_b(text, result):
    result["format"] = "B"
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        result["error"] = "Format B: required headers missing"
        return result
    headers = {_trim_header(h): h for h in reader.fieldnames if h is not None}
    missing = [h for h in B_REQUIRED if h not in headers]
    if missing:
        result["error"] = "Format B: required headers missing: " + ", ".join(missing)
        return result

    def get(row, name):
        for cand in (name,) + tuple(k for k, v in B_MAP.items() if v == name):
            raw_key = headers.get(cand)
            if raw_key is not None:
                return (row.get(raw_key) or "").strip()
        low = {_trim_header(k).lower(): k for k in row if k}
        k = low.get(name.lower())
        return (row.get(k) or "").strip() if k else ""

    for raw in reader:
        rec, err = _record_from_b(raw, get)
        if err:
            result["quarantined"].append({"row": {_trim_header(k): (v or "") for k, v in raw.items() if k}, "reason": err})
        else:
            rec["source_format"] = "B"
            rec["source_file"] = result["source_file"]
            result["rows"].append(rec)
    return result

def _record_from_b(raw, get):
    try:
        pid = clean_id(get(raw, "Payment Log ID"))
        if not pid:
            return None, "missing Payment Log ID"
        ptype_raw = get(raw, "Payment Type").strip()
        ptype = TYPE_MAP.get(ptype_raw, ptype_raw)
        if ptype not in ("Charge", "Payment", "Credit", "Debit"):
            return None, "unknown Payment Type %r" % (ptype_raw,)
        amount = parse_amount(get(raw, "Amount"))
        log_date, log_date_raw = parse_date(get(raw, "Log Date") or get(raw, "Date"))
    except ValueError as e:
        return None, str(e)
    rec = {
        "payment_log_id": pid,
        "sb_user_id": clean_id(get(raw, "SB User ID")),
        "bsa_member_id": clean_id(get(raw, "BSA Member ID") or get(raw, "Member ID")),
        "first_name": get(raw, "First Name").strip(),
        "last_name": get(raw, "Last Name").strip(),
        "nickname": (get(raw, "Nick Name") or get(raw, "NickName")).strip(),
        "amount_e4": amount,
        "apply_to_payment_log_id": clean_id(get(raw, "Apply To Payment Log ID")),
        "apply_payment_towards": get(raw, "Apply Payment Towards").strip(),
        "category": get(raw, "Category").strip(),
        "description": get(raw, "Description").strip(),
        "log_date": log_date,
        "log_date_raw": log_date_raw,
        "notes": get(raw, "Notes").strip(),
        "payment_type": ptype,
        "trxn_id": get(raw, "Check or Trxn ID") or get(raw, "Transaction ID"),
        "member_type": "",
        "unit_group": "",
        "net_change_e4": None,
    }
    return rec, ""

def _parse_a(lines, result):
    result["format"] = "A"
    hdr_i, raw_headers = _find_a_header_row(lines)
    header_fields = list(raw_headers)
    header_was_17 = len(header_fields) == 17
    if len(header_fields) == 18:
        pass
    elif len(header_fields) == 17:
        names = [_rename_a_header(h) for h in header_fields]
        if "Apply Payment Towards" not in names:
            try:
                nc = names.index("Net Change")
            except ValueError:
                nc = 15 if len(names) >= 16 else len(names) - 1
            header_fields = header_fields[:nc] + ["Apply Payment Towards"] + header_fields[nc:]
        else:
            result["error"] = "Format A: 17-column header already has Apply Payment Towards"
            return result
    else:
        result["error"] = "Format A: unexpected header column count %d" % len(header_fields)
        return result
    headers = [_rename_a_header(h) for h in header_fields]
    if "Payment Log ID" not in headers or "Payment Type" not in headers:
        result["error"] = "Format A: required headers missing (Payment Log ID / Payment Type)"
        return result
    body = "\n".join(lines[hdr_i + 1:])
    reader = csv.reader(io.StringIO(body))
    for fields in reader:
        if not fields or all(not (f or "").strip() for f in fields):
            continue
        if header_was_17 and len(fields) == 17:
            insert_at = headers.index("Apply Payment Towards")
            fields = fields[:insert_at] + [""] + fields[insert_at:]
            fixed, reason = fields, ""
        else:
            fixed, reason = _fix_a_row(fields, raw_headers if len(raw_headers) == 18 else header_fields)
        if not fixed:
            result["quarantined"].append({"row": fields, "reason": reason})
            continue
        raw = {}
        for i, h in enumerate(headers):
            raw[h] = fixed[i] if i < len(fixed) else ""
        rec, err = _record_from_a(raw)
        if err:
            result["quarantined"].append({"row": raw, "reason": err})
        else:
            rec["source_format"] = "A"
            rec["source_file"] = result["source_file"]
            result["rows"].append(rec)
    return result

def _record_from_a(raw):
    def get(name, *alts):
        for n in (name,) + alts:
            if n in raw:
                return (raw.get(n) or "").strip()
        return ""
    try:
        pid = clean_id(get("Payment Log ID"))
        if not pid:
            return None, "missing Payment Log ID"
        ptype_raw = get("Payment Type")
        ptype = TYPE_MAP.get(ptype_raw, ptype_raw)
        if ptype not in ("Charge", "Payment", "Credit", "Debit"):
            return None, "unknown Payment Type %r" % (ptype_raw,)
        amount = parse_amount(get("Amount"))
        log_date, log_date_raw = parse_date(get("Log Date"))
        nc_raw = get("Net Change")
        net = parse_amount(nc_raw) if nc_raw else None
    except ValueError as e:
        return None, str(e)
    rec = {
        "payment_log_id": pid,
        "sb_user_id": clean_id(get("SB User ID")),
        "bsa_member_id": clean_id(get("BSA Member ID")),
        "first_name": get("First Name"),
        "last_name": get("Last Name"),
        "nickname": get("Nick Name", "NickName"),
        "amount_e4": amount,
        "apply_to_payment_log_id": clean_id(get("Apply To Payment Log ID")),
        "apply_payment_towards": get("Apply Payment Towards"),
        "category": get("Category"),
        "description": get("Description"),
        "log_date": log_date,
        "log_date_raw": log_date_raw,
        "notes": get("Notes"),
        "payment_type": ptype,
        "trxn_id": get("Check or Trxn ID", "Transaction ID"),
        "member_type": get("Member Type"),
        "unit_group": get("Unit Group", "Den", "Patrol"),
        "net_change_e4": net,
    }
    return rec, ""

def quarantine_fail(n_ok, n_quar):
    """FAIL if quarantined rows >= min(2% of rows, 10)."""
    total = n_ok + n_quar
    if total == 0:
        return True
    threshold = min(0.02 * total, 10)
    return n_quar >= threshold and n_quar > 0

def is_account_credit_label(category, description, charge_key, ptype):
    if ptype not in ("Payment", "Credit"):
        return False
    blob = " ".join(normalize_text(x) for x in (category, description, charge_key) if x)
    if re.search(r"\bpopcorn\b", blob):
        return True
    if "storefront" in blob and "donat" in blob:
        return True
    if "previous starting balance" in blob or "starting balance" in blob:
        return True
    if re.search(r"transfer from .+ account", blob) or re.search(r"\btransfer[- ]in\b", blob):
        return True
    if charge_key in ("Popcorn", "Account Credit"):
        return True
    return False

def load_aliases(c):
    return {r["pattern"]: r["charge_key"] for r in c.execute("SELECT pattern, charge_key FROM pay_sb_aliases")}

def lookup_alias(norm, aliases):
    if not norm:
        return None
    if norm in aliases:
        return aliases[norm]
    stripped = _DON_SUFF_RE.sub("", norm).strip(" -")
    if stripped and stripped in aliases:
        return aliases[stripped]
    for pat, key in aliases.items():
        if not pat:
            continue
        if pat == "popcorn" and re.search(r"\bpopcorn\b", norm):
            return key
        if pat != "popcorn" and (norm == pat or norm.startswith(pat + " ") or norm.startswith(pat + "+")):
            if len(pat) >= 8 or norm == pat or norm.startswith(pat + " "):
                return key
    return None

def seed_aliases(c, force=False):
    if force:
        c.execute("DELETE FROM pay_sb_aliases")
    n = 0
    for pat, key in T456_ALIASES:
        cur = c.execute("INSERT OR IGNORE INTO pay_sb_aliases(pattern, charge_key) VALUES(?,?)", (pat, key))
        n += cur.rowcount
    return n

def map_rows(rows, aliases, existing=None):
    """Assign charge_key / is_account_credit / needs_alias. Two-pass for Apply To links."""
    existing = existing or {}
    by_id = {r["payment_log_id"]: r for r in rows}

    def raw_key(r):
        for val in (r.get("apply_payment_towards") or "", r.get("category") or "", r.get("description") or ""):
            if str(val).strip():
                return str(val).strip()
        return ""

    for r in rows:
        r["needs_alias"] = 0
        r["charge_key"] = ""
        r["is_account_credit"] = 0
        src = raw_key(r)
        norm = normalize_text(src)
        aliased = lookup_alias(norm, aliases) if norm else None
        if aliased:
            r["charge_key"] = aliased
        elif norm:
            key = re.sub(r"\s+", " ", _DASH_RE.sub("-", _CTRL_RE.sub(" ", src))).strip()
            r["charge_key"] = _TYPE_SUFF_RE.sub("", key).strip(" -")
            r["needs_alias"] = 1
        if is_account_credit_label(r.get("category") or "", r.get("description") or "", r["charge_key"], r["payment_type"]):
            r["is_account_credit"] = 1
            if not r["charge_key"]:
                r["charge_key"] = "Account Credit"
        desc_n = normalize_text(r.get("description") or "")
        cat_n = normalize_text(r.get("category") or "")
        if r["payment_type"] in ("Payment", "Credit") and (
            re.search(r"\bpopcorn\b", cat_n + " " + desc_n)
            or ("storefront" in desc_n and "donat" in desc_n)
        ):
            r["charge_key"] = "Popcorn"
            r["is_account_credit"] = 1
            r["needs_alias"] = 0

    def target_key(apply_id, stack=None):
        if not apply_id:
            return ""
        stack = stack or set()
        if apply_id in stack:
            return ""
        stack.add(apply_id)
        tgt = by_id.get(apply_id) or existing.get(apply_id)
        if not tgt:
            return ""
        if tgt.get("apply_to_payment_log_id") and tgt.get("payment_log_id") != apply_id:
            k = target_key(tgt["apply_to_payment_log_id"], stack)
            if k:
                return k
        return tgt.get("charge_key") or ""

    for r in rows:
        aid = r.get("apply_to_payment_log_id") or ""
        if not aid:
            continue
        k = target_key(aid)
        if k:
            r["charge_key"] = k
            r["needs_alias"] = 0
            if k not in ("Popcorn", "Account Credit"):
                r["is_account_credit"] = 0

    for r in rows:
        if r["payment_type"] in ("Payment", "Credit") and not r["charge_key"]:
            r["charge_key"] = "Account Credit"
            r["is_account_credit"] = 1
        if r["payment_type"] == "Debit" and r["is_account_credit"]:
            r["is_account_credit"] = 0

    seen, out = set(), []
    for r in rows:
        if r.get("needs_alias") and r.get("charge_key") and r["charge_key"] not in seen:
            seen.add(r["charge_key"])
            out.append(r["charge_key"])
    return out

def _sbrows(c, kind):
    r = c.execute("SELECT csv FROM sbdata WHERE kind=?", (kind,)).fetchone()
    if not r or not r["csv"]:
        return []
    out = []
    for row in csv.DictReader(io.StringIO(r["csv"])):
        out.append({(k or "").strip(): (v or "").strip() for k, v in row.items() if k})
    return out

def roster_index(c):
    """Build person indexes from the current Troop 456 Scoutbook roster. Never auto-creates people."""
    inactive = set()
    adults = {}
    for r in _sbrows(c, "leaders"):
        bid = clean_id(r.get("BSA Member ID", ""))
        if r.get("Role Group") == "Youth" and "Inactive" in (r.get("Position") or ""):
            if bid:
                inactive.add(bid)
        if r.get("Role Group") == "Adult" and r.get("Name"):
            k = bid or r["Name"]
            a = adults.setdefault(k, {
                "pkey": "A:" + k,
                "name": " ".join(r["Name"].split()),
                "kind": "adult",
                "family": " ".join(r["Name"].split()).split()[-1] if r["Name"].split() else "",
                "group": [],
                "active": True,
                "current": True,
                "bsa_id": bid,
                "first": " ".join(r["Name"].split()[:-1]),
                "last": " ".join(r["Name"].split()[-1:]),
                "nick": "",
            })
            pos = r.get("Position") or ""
            if pos and pos not in a["group"]:
                a["group"].append(pos)
    for a in adults.values():
        a["group"] = "; ".join(a["group"])[:80]

    exp = {clean_id(r.get("MemberID", "")): r.get("Expiration", "") for r in _sbrows(c, "roster")}
    people = []
    by_id = {}
    for r in _sbrows(c, "scouts"):
        bid = clean_id(r.get("BSA Member ID", ""))
        fn = r.get("First Name", "")
        ln = r.get("Last Name", "")
        nn = r.get("Nickname", "") or r.get("Nick Name", "")
        if not (fn or ln):
            continue
        patrol = r.get("Patrol Name", "") or "No patrol"
        is_inactive = (bid in inactive) or (patrol.strip().lower() == "inactive")
        p = {
            "pkey": "S:" + (bid or (fn + " " + ln)),
            "name": (fn + " " + ln).strip(),
            "kind": "scout",
            "family": ln,
            "group": patrol,
            "active": not is_inactive,
            "current": True,
            "bsa_id": bid,
            "first": fn,
            "last": ln,
            "nick": nn,
            "exp": exp.get(bid, ""),
        }
        people.append(p)
        if bid:
            by_id[bid] = p
    for k, a in adults.items():
        a["exp"] = exp.get(a["bsa_id"], "")
        people.append(a)
        if a["bsa_id"] and a["bsa_id"] not in by_id:
            by_id[a["bsa_id"]] = a

    by_name = defaultdict(list)
    for p in people:
        keys = set()
        keys.add(norm_name(p["name"]))
        if p.get("first") and p.get("last"):
            keys.add(norm_name(p["first"] + " " + p["last"]))
        if p.get("nick") and p.get("last"):
            keys.add(norm_name(p["nick"] + " " + p["last"]))
        keys.discard("")
        for kn in keys:
            if p not in by_name[kn]:
                by_name[kn].append(p)
    return {"by_id": by_id, "by_name": dict(by_name), "people": people}

def match_person(row, index):
    """Return (person or None, match_how, match_note). how is id|name|unmatched."""
    bid = clean_id(row.get("bsa_member_id"))
    first = row.get("first_name") or ""
    last = row.get("last_name") or ""
    nick = row.get("nickname") or ""
    full = (first + " " + last).strip()
    if bid:
        p = index["by_id"].get(bid)
        if p:
            return p, "id", ""
        return None, "unmatched", "BSA Member ID %s not on the current Troop 456 roster" % bid
    candidates = []
    for key in filter(None, [norm_name(full), norm_name((nick + " " + last).strip())]):
        for p in index["by_name"].get(key, []):
            if p not in candidates:
                candidates.append(p)
    if len(candidates) == 1:
        return candidates[0], "name", "matched by name"
    if len(candidates) > 1:
        return None, "unmatched", "name matched more than one roster person: " + ", ".join(x["name"] for x in candidates)
    return None, "unmatched", "no roster match for " + (full or "unknown name")

def connect(db_path):
    c = sqlite3.connect(db_path, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def ensure_schema(c):
    c.executescript(SCHEMA)
    seed_aliases(c)

def last_good_sync(c):
    r = c.execute("SELECT * FROM pay_sb_sync WHERE status='ok' ORDER BY id DESC LIMIT 1").fetchone()
    return dict(r) if r else None

def last_sync(c):
    r = c.execute("SELECT * FROM pay_sb_sync ORDER BY id DESC LIMIT 1").fetchone()
    return dict(r) if r else None

def existing_tx_map(c):
    return {r["payment_log_id"]: dict(r) for r in c.execute("SELECT * FROM pay_sb_tx")}

def _person_key(pkey, bsa_id):
    if pkey:
        return pkey
    return "U:" + (bsa_id or "unknown")

def recompute_balances(c):
    """Computed balance = sum of signed Amount per person, sorted Log Date then Payment Log ID.
    Format A: compare latest row's Net Change (max date, then max ID). Removed rows are excluded."""
    c.execute("DELETE FROM pay_sb_balances")
    rows = [dict(r) for r in c.execute("SELECT * FROM pay_sb_tx WHERE removed_in_export=0")]

    def sort_key(r):
        d = r["log_date"] or ""
        if len(d) == 10:
            d = d + " 00:00:00"
        try:
            lid = int(str(r["payment_log_id"]))
        except (TypeError, ValueError):
            lid = 0
        return (d, lid, str(r["payment_log_id"]))

    groups = defaultdict(list)
    for r in rows:
        groups[_person_key(r["pkey"], r["bsa_member_id"] or "")].append(r)

    flags = []
    for pkey, items in groups.items():
        items.sort(key=sort_key)
        running = 0
        last_net = None
        last_date = ""
        disagree = 0
        flag_txt = ""
        name = ""
        kind = ""
        how = ""
        bsa = ""
        roster_key = None
        for r in items:
            running += r["amount_e4"] or 0
            last_date = r["log_date"]
            name = (" ".join((r["first_name"] or "", r["last_name"] or "")).strip() or name)
            how = r["match_how"] or how
            bsa = r["bsa_member_id"] or bsa
            roster_key = r["pkey"] or roster_key
            if r["net_change_e4"] is not None:
                last_net = r["net_change_e4"]
        if last_net is not None and last_net != running:
            disagree = 1
            flag_txt = "computed %s vs Scoutbook %s" % (money_e4(running), money_e4(last_net))
            flags.append("%s: %s" % (name or pkey, flag_txt))
        if roster_key:
            if roster_key.startswith("S:"):
                kind = "scout"
            elif roster_key.startswith("A:"):
                kind = "adult"
        elif items and items[0].get("member_type"):
            mt = (items[0]["member_type"] or "").lower()
            kind = "adult" if mt.startswith("adult") else ("scout" if mt else "unknown")
        else:
            kind = "unknown"
        c.execute(
            """INSERT INTO pay_sb_balances(
                 person_key,pkey,bsa_member_id,name,kind,match_how,balance_e4,
                 net_change_e4,net_disagree,n_tx,last_date,flagged)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (pkey, roster_key, bsa, name, kind, how, running,
             last_net, disagree, len(items), last_date, flag_txt or None),
        )
    return flags

def import_file(c, path, full=True, source_label=None):
    """Import a Payment Log CSV. Upserts on Payment Log ID. Scoutbook edits win.

    full=True means this is an all-dates export; removals are considered only when
    the new file's row count is at least 90% of the last good sync.

    Removed rows go to the treasurer review list and are never deleted.
    """
    ensure_schema(c)
    now = int(time.time())
    parsed = parse_csv_file(path)
    fname = source_label or parsed["source_file"] or os.path.basename(path)
    n_ok = len(parsed["rows"])
    n_quar = len(parsed["quarantined"])
    summary = {
        "status": "ok", "source_file": fname, "source_format": parsed["format"],
        "row_count": n_ok, "quarantined": n_quar, "matched": 0, "matched_by_id": 0,
        "matched_by_name": 0, "unmatched": 0, "credits": 0, "charges": 0,
        "payments": 0, "debits": 0, "upserted": 0, "removed_review": 0,
        "needs_alias": [], "flags": [], "error": "", "detail": "",
        "balances_total_e4": 0, "people_with_credit": 0, "people_who_owe": 0,
        "people_settled": 0, "unmatched_people": 0,
    }

    def record_sync(status, detail, flags=None):
        c.execute(
            """INSERT INTO pay_sb_sync(
                 ts,source_file,source_format,row_count,matched,matched_by_id,
                 matched_by_name,unmatched,credits,charges,payments,debits,
                 quarantined,flagged,status,detail)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (now, fname, parsed.get("format") or "", n_ok, summary["matched"],
             summary["matched_by_id"], summary["matched_by_name"], summary["unmatched"],
             summary["credits"], summary["charges"], summary["payments"], summary["debits"],
             n_quar, json.dumps(flags or summary["flags"]), status, (detail or "")[:2000]),
        )
        c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('pay_sb_last_sync_ts',?)", (str(now),))
        c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('pay_sb_last_sync_file',?)", (fname,))
        c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('pay_sb_last_sync_status',?)", (status,))

    if parsed.get("error"):
        summary["status"] = "failed"
        summary["error"] = parsed["error"]
        record_sync("failed", parsed["error"])
        return summary

    if quarantine_fail(n_ok, n_quar):
        for q in parsed["quarantined"]:
            c.execute(
                "INSERT INTO pay_sb_quarantine(ts,source_file,row_json,reason) VALUES(?,?,?,?)",
                (now, fname, json.dumps(q["row"], default=str), q["reason"]),
            )
        msg = "FAIL: %d quarantined row(s) exceeds min(2%% of %d, 10). No payments were imported." % (n_quar, n_ok + n_quar)
        summary["status"] = "failed"
        summary["error"] = msg
        record_sync("failed", msg)
        return summary

    for q in parsed["quarantined"]:
        c.execute(
            "INSERT INTO pay_sb_quarantine(ts,source_file,row_json,reason) VALUES(?,?,?,?)",
            (now, fname, json.dumps(q["row"], default=str), q["reason"]),
        )

    aliases = load_aliases(c)
    existing = existing_tx_map(c)
    needs = map_rows(parsed["rows"], aliases, existing)
    summary["needs_alias"] = needs
    index = roster_index(c)
    unmatched_people = {}

    for r in parsed["rows"]:
        person, how, note = match_person(r, index)
        r["match_how"] = how
        r["match_note"] = note
        r["pkey"] = person["pkey"] if person else None
        if how == "id":
            summary["matched_by_id"] += 1
            summary["matched"] += 1
        elif how == "name":
            summary["matched_by_name"] += 1
            summary["matched"] += 1
        else:
            summary["unmatched"] += 1
            key = r["bsa_member_id"] or (r["first_name"] + " " + r["last_name"])
            unmatched_people[key] = unmatched_people.get(key, 0) + 1
        t = r["payment_type"]
        if t == "Credit":
            summary["credits"] += 1
        elif t == "Charge":
            summary["charges"] += 1
        elif t == "Payment":
            summary["payments"] += 1
        elif t == "Debit":
            summary["debits"] += 1

        c.execute(
            """INSERT INTO pay_sb_tx(
                 payment_log_id,sb_user_id,bsa_member_id,first_name,last_name,nickname,
                 amount_e4,apply_to_payment_log_id,apply_payment_towards,category,
                 description,log_date,log_date_raw,notes,payment_type,trxn_id,
                 member_type,unit_group,net_change_e4,charge_key,is_account_credit,
                 needs_alias,pkey,match_how,match_note,source_format,source_file,
                 removed_in_export,removed_at,imported_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,NULL,?,?)
               ON CONFLICT(payment_log_id) DO UPDATE SET
                 sb_user_id=excluded.sb_user_id,
                 bsa_member_id=excluded.bsa_member_id,
                 first_name=excluded.first_name,
                 last_name=excluded.last_name,
                 nickname=excluded.nickname,
                 amount_e4=excluded.amount_e4,
                 apply_to_payment_log_id=excluded.apply_to_payment_log_id,
                 apply_payment_towards=excluded.apply_payment_towards,
                 category=excluded.category,
                 description=excluded.description,
                 log_date=excluded.log_date,
                 log_date_raw=excluded.log_date_raw,
                 notes=excluded.notes,
                 payment_type=excluded.payment_type,
                 trxn_id=excluded.trxn_id,
                 member_type=excluded.member_type,
                 unit_group=excluded.unit_group,
                 net_change_e4=excluded.net_change_e4,
                 charge_key=excluded.charge_key,
                 is_account_credit=excluded.is_account_credit,
                 needs_alias=excluded.needs_alias,
                 pkey=excluded.pkey,
                 match_how=excluded.match_how,
                 match_note=excluded.match_note,
                 source_format=excluded.source_format,
                 source_file=excluded.source_file,
                 removed_in_export=0,
                 removed_at=NULL,
                 updated_at=excluded.updated_at
            """,
            (r["payment_log_id"], r["sb_user_id"], r["bsa_member_id"], r["first_name"],
             r["last_name"], r["nickname"], r["amount_e4"], r["apply_to_payment_log_id"],
             r["apply_payment_towards"], r["category"], r["description"], r["log_date"],
             r["log_date_raw"], r["notes"], r["payment_type"], r["trxn_id"],
             r["member_type"], r["unit_group"], r["net_change_e4"], r["charge_key"],
             1 if r["is_account_credit"] else 0, 1 if r["needs_alias"] else 0,
             r["pkey"], r["match_how"], r["match_note"], r["source_format"], fname,
             now, now),
        )
        c.execute("DELETE FROM pay_sb_removed_review WHERE payment_log_id=?", (r["payment_log_id"],))
        summary["upserted"] += 1

    ids_in_file = {r["payment_log_id"] for r in parsed["rows"]}
    last = last_good_sync(c)
    last_n = int(last["row_count"]) if last else 0
    do_remove = False
    skip_reason = ""
    if not full:
        skip_reason = "not a full all-dates export; skipped removals"
    elif last_n and n_ok < 0.9 * last_n:
        skip_reason = "row count %d is under 90%% of last good sync (%d); skipped removals" % (n_ok, last_n)
    else:
        do_remove = True

    if do_remove:
        missing = [dict(r) for r in c.execute("SELECT * FROM pay_sb_tx WHERE removed_in_export=0") if r["payment_log_id"] not in ids_in_file]
        for r in missing:
            c.execute("UPDATE pay_sb_tx SET removed_in_export=1, removed_at=? WHERE payment_log_id=?", (now, r["payment_log_id"]))
            c.execute(
                """INSERT INTO pay_sb_removed_review(payment_log_id,removed_at,source_file,status)
                   VALUES(?,?,?,'pending')
                   ON CONFLICT(payment_log_id) DO UPDATE SET
                     removed_at=excluded.removed_at, source_file=excluded.source_file,
                     status='pending', reviewed_at=NULL""",
                (r["payment_log_id"], now, fname),
            )
            summary["removed_review"] += 1
        if missing:
            skip_reason = "%d row(s) missing from this export; moved to the review list (not deleted)" % len(missing)
    if skip_reason:
        summary["flags"].append(skip_reason)

    flags = recompute_balances(c)
    summary["flags"].extend(flags)
    for r in c.execute("SELECT balance_e4 FROM pay_sb_balances"):
        b = r["balance_e4"] or 0
        summary["balances_total_e4"] += b
        if b > 0:
            summary["people_with_credit"] += 1
        elif b < 0:
            summary["people_who_owe"] += 1
        else:
            summary["people_settled"] += 1

    unique_unmatched = len(unmatched_people)
    detail_parts = [
        "format %s" % parsed["format"],
        "%d rows upserted" % n_ok,
        "matched %d (id %d, name %d)" % (summary["matched"], summary["matched_by_id"], summary["matched_by_name"]),
        "unmatched rows %d across %d people" % (summary["unmatched"], unique_unmatched),
        "Credit %d, Charge %d, Payment %d, Debit %d" % (summary["credits"], summary["charges"], summary["payments"], summary["debits"]),
    ]
    if n_quar:
        detail_parts.append("%d quarantined (under threshold, imported the rest)" % n_quar)
    if needs:
        detail_parts.append("needs alias: " + "; ".join(needs[:20]))
    if skip_reason:
        detail_parts.append(skip_reason)
    summary["detail"] = "; ".join(detail_parts)
    summary["unmatched_people"] = unique_unmatched
    record_sync("ok", summary["detail"], summary["flags"])
    return summary

def setting(c, k, default=""):
    r = c.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
    return r["v"] if r else default

def sync_info(c):
    """Last sync for the badge."""
    ensure_schema(c)
    s = last_sync(c)
    if not s:
        return None
    ts = s["ts"] or 0
    try:
        import zoneinfo
        et = zoneinfo.ZoneInfo("America/New_York")
        when = dt.datetime.fromtimestamp(ts, et).strftime("%b %d, %Y, %I:%M %p ET")
        when = when.replace(" 0", " ")
    except Exception:
        when = time.strftime("%Y-%m-%d %H:%M ET", time.localtime(ts))
    s["when_et"] = when
    return s

def unmatched_people(c):
    ensure_schema(c)
    sql = """
      SELECT bsa_member_id, first_name, last_name, nickname, match_note,
             COUNT(*) AS n_tx, SUM(amount_e4) AS balance_e4, MAX(log_date) AS last_date
      FROM pay_sb_tx
      WHERE removed_in_export=0 AND (pkey IS NULL OR pkey='' OR match_how='unmatched')
      GROUP BY bsa_member_id, first_name, last_name, nickname
      ORDER BY last_name, first_name
    """
    return [dict(r) for r in c.execute(sql)]

def removed_review(c):
    ensure_schema(c)
    sql = """
      SELECT r.*, t.first_name, t.last_name, t.amount_e4, t.log_date, t.description,
             t.payment_type, t.charge_key, t.pkey
      FROM pay_sb_removed_review r
      JOIN pay_sb_tx t ON t.payment_log_id=r.payment_log_id
      WHERE r.status='pending'
      ORDER BY r.removed_at DESC, t.log_date
    """
    return [dict(r) for r in c.execute(sql)]

def needs_alias_list(c):
    ensure_schema(c)
    sql = """
      SELECT charge_key, COUNT(*) AS n
      FROM pay_sb_tx
      WHERE removed_in_export=0 AND needs_alias=1 AND charge_key IS NOT NULL AND charge_key!=''
      GROUP BY charge_key
      ORDER BY n DESC, charge_key
    """
    return [dict(r) for r in c.execute(sql)]

def account_rows(c, include_adults=False, include_former=False):
    """Default: current active scouts only. Unmatched people stay in the unmatched queue."""
    ensure_schema(c)
    index = roster_index(c)
    bal = {r["person_key"]: dict(r) for r in c.execute("SELECT * FROM pay_sb_balances")}
    out = []
    for p in index["people"]:
        is_adult = p["kind"] == "adult"
        is_former = (p["kind"] == "scout" and not p["active"])
        is_current_scout = p["kind"] == "scout" and p["active"]
        if is_current_scout:
            show = True
        elif is_adult:
            show = include_adults
        elif is_former:
            show = include_former
        else:
            show = include_former or include_adults
        if not show:
            continue
        b = bal.get(p["pkey"])
        rec = dict(p)
        rec["has_history"] = bool(b and b["n_tx"])
        rec["balance_e4"] = b["balance_e4"] if b else None
        rec["n_tx"] = b["n_tx"] if b else 0
        rec["last_date"] = b["last_date"] if b else ""
        rec["flagged"] = b["flagged"] if b else ""
        rec["net_disagree"] = b["net_disagree"] if b else 0
        rec["person_key"] = p["pkey"]
        rec["is_adult"] = is_adult
        rec["is_former"] = is_former
        out.append(rec)
    out.sort(key=lambda x: (x.get("family") or "", x.get("name") or ""))
    return out

def person_tx(c, person_key, include_removed=False):
    ensure_schema(c)
    if person_key.startswith("U:"):
        bsa = person_key[2:]
        q = "SELECT * FROM pay_sb_tx WHERE (pkey IS NULL OR pkey='' OR match_how='unmatched') AND bsa_member_id=?"
        args = (bsa,)
    else:
        q = "SELECT * FROM pay_sb_tx WHERE pkey=?"
        args = (person_key,)
    if not include_removed:
        q += " AND removed_in_export=0"
    q += " ORDER BY CASE WHEN length(log_date)=10 THEN log_date||' 00:00:00' ELSE log_date END, CAST(payment_log_id AS INTEGER), payment_log_id"
    return [dict(r) for r in c.execute(q, args)]

def account_status(balance_e4, has_history):
    """Roster members with no rows are 'none', not $0."""
    if not has_history or balance_e4 is None:
        return "none", "No Scoutbook payment history"
    if balance_e4 > 0:
        return "credit", "Credit " + money_e4(balance_e4)
    if balance_e4 < 0:
        return "owe", "Owes " + money_e4(-balance_e4)
    return "settled", "Settled"


def event_slug(key):
    s = re.sub(r"[^a-z0-9]+", "-", (key or "charge").lower()).strip("-")
    return s or "charge"

def _person_key_from_tx(r):
    if r.get("pkey"):
        return r["pkey"]
    return "U:" + (r.get("bsa_member_id") or "unknown")

def _tx_name(r):
    return (" ".join((r.get("first_name") or "", r.get("last_name") or "")).strip() or "Unknown")


def today_et():
    try:
        import zoneinfo
        return dt.datetime.now(zoneinfo.ZoneInfo("America/New_York")).date()
    except Exception:
        return dt.date.today()

def parse_log_date_only(s):
    s = (s or "")[:10]
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None

def years_in_text(s):
    return [int(y) for y in re.findall(r"\b(20\d{2})\b", s or "")]

def scouting_year_bounds(d):
    """Scouting year is Sep 1–Aug 31. Nov 11, 2026 -> (2026, 2027)."""
    start = d.year if d.month >= 9 else d.year - 1
    return start, start + 1

def current_recharter_year(d=None):
    """Fall recharter (Sep–Dec) is for the next calendar year: Nov 2026 -> 2027.
    Jan–Aug is still that same recharter year."""
    d = d or today_et()
    return d.year + 1 if d.month >= 9 else d.year

def is_current_cycle_year(year, today=None):
    """A charge year is current if it is the scouting year (Sep–Aug) start or end,
    or the current recharter year. 2022 is not current in Nov 2026."""
    if year is None:
        return False
    today = today or today_et()
    sy0, sy1 = scouting_year_bounds(today)
    return int(year) in (sy0, sy1, current_recharter_year(today))

def charge_cycle_year(r):
    """Year used to bucket a Scoutbook row into a cycle.

    For recharter/dues/registration, prefer a year written next to that word
    ("2022 Recharter Dues" -> 2022, "Recharter 2027" -> 2027). A school-year
    range "2026/2027" or "2026-27" uses the ending year. "Adjustment 2026"
    wording is not treated as the cycle year. If no year is written, dues and
    recharter use the recharter year of the log date (Oct 2021 -> 2022); other
    charges use the scouting-year end of the log date.
    """
    text = " ".join(((r.get("charge_key") or ""), (r.get("description") or "")))
    m = re.search(r"\b(20\d{2})\s*[-/]\s*(?:20)?(\d{2})\b", text)
    if m:
        y2 = int(m.group(2))
        if y2 < 100:
            y2 += 2000
        return y2
    m = re.search(r"\b(20\d{2})\s+recharter\b", text, re.I) or re.search(
        r"\brecharter\s+(20\d{2})\b", text, re.I
    )
    if m:
        return int(m.group(1))
    m = re.search(r"\b(20\d{2})\s+(?:dues|registration)\b", text, re.I) or re.search(
        r"\b(?:dues|registration)\s+(20\d{2})\b", text, re.I
    )
    if m:
        return int(m.group(1))
    log_d = parse_log_date_only(r.get("log_date"))
    if log_d:
        low = text.lower()
        if any(x in low for x in ("recharter", "dues", "registration", "renewal")):
            return current_recharter_year(log_d)
        _sy0, sy1 = scouting_year_bounds(log_d)
        return sy1
    return None

def is_recharter_row(r):
    text = " ".join(((r.get("charge_key") or ""), (r.get("description") or ""))).lower()
    return "recharter" in text or (r.get("charge_key") or "") == "Recharter"

def matches_expected_recharter(r, recharter_year=None, today=None):
    """True for a Charge that belongs to the current recharter (2026/2027 dates
    for Recharter 2027). Never matches explicit older years such as 2022."""
    if (r.get("payment_type") or "") != "Charge":
        return False
    if not is_recharter_row(r):
        return False
    today = today or today_et()
    ry = recharter_year or current_recharter_year(today)
    allowed = {int(ry), int(ry) - 1}
    text = " ".join(((r.get("charge_key") or ""), (r.get("description") or "")))
    # An explicit "20XX Recharter" / "Recharter 20XX" other than allowed years is out.
    for yr in years_in_text(text):
        if re.search(r"\b%d\s+recharter\b" % yr, text, re.I) or re.search(
            r"\brecharter\s+%d\b" % yr, text, re.I
        ):
            if yr not in allowed:
                return False
    y = charge_cycle_year(r)
    if y is not None and y not in allowed:
        return False
    return y in allowed

def expected_recharter_label(today=None):
    return "Recharter %d" % current_recharter_year(today)

def split_cycle_events(evs, today=None):
    today = today or today_et()
    current, past = [], []
    for ev in evs:
        y = ev.get("cycle_year")
        if ev.get("expected"):
            current.append(ev)
        elif is_current_cycle_year(y, today):
            current.append(ev)
        else:
            past.append(ev)
    return current, past

def charge_events(c):
    """Group Scoutbook Charge rows into events, and attach linked Payment/Credit rows.

    Keying follows the shared spec: Apply To Payment Log ID, then the mapped
    charge_key (Category / normalized Description / alias). Account Credit
    (popcorn, transfers, starting balances) is never treated as a charge event.
    Debits draw down account credit and are not a new amount owed.
    """
    ensure_schema(c)
    rows = [dict(r) for r in c.execute("SELECT * FROM pay_sb_tx WHERE removed_in_export=0")]
    charges = [r for r in rows if r["payment_type"] == "Charge"]
    if not charges:
        return []

    def gkey(r):
        return (r.get("charge_key") or "Uncategorized", charge_cycle_year(r))

    groups = {}
    for r in charges:
        groups.setdefault(gkey(r), []).append(r)
    key_of_charge_id = {r["payment_log_id"]: gkey(r) for r in charges}

    applied = {}
    for r in rows:
        if r["payment_type"] not in ("Payment", "Credit"):
            continue
        if r.get("is_account_credit"):
            continue
        aid = r.get("apply_to_payment_log_id") or ""
        if aid and aid in key_of_charge_id:
            applied.setdefault(key_of_charge_id[aid], []).append(r)
        elif gkey(r) in groups:
            if not aid or aid not in key_of_charge_id:
                applied.setdefault(gkey(r), []).append(r)

    roster = {p["pkey"]: p for p in roster_index(c)["people"]}
    used_slugs = set()
    events = []
    for (key, year), chs in groups.items():
        label = ("%s %s" % (key, year)) if year else key
        slug = event_slug(label)
        base, n = slug, 2
        while slug in used_slugs:
            slug = "%s-%d" % (base, n)
            n += 1
        used_slugs.add(slug)

        people = {}

        def ensure_person(r):
            pk = _person_key_from_tx(r)
            if pk not in people:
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
                people[pk] = {
                    "person_key": pk,
                    "pkey": r.get("pkey"),
                    "name": name,
                    "kind": kind,
                    "family": family,
                    "due_e4": 0,
                    "paid_e4": 0,
                    "txs": [],
                    "match_how": r.get("match_how") or "",
                    "bsa_member_id": r.get("bsa_member_id") or "",
                }
            return people[pk]

        for r in chs:
            ppl = ensure_person(r)
            ppl["due_e4"] += abs(r["amount_e4"] or 0)
            ppl["txs"].append(r)
        for r in applied.get((key, year), []):
            ppl = ensure_person(r)
            # Amount is already signed; payments/credits should be positive.
            ppl["paid_e4"] += (r["amount_e4"] or 0) if (r["amount_e4"] or 0) > 0 else abs(r["amount_e4"] or 0)
            ppl["txs"].append(r)

        for ppl in people.values():
            ppl["bal_e4"] = max(0, ppl["due_e4"] - ppl["paid_e4"])
            if ppl["due_e4"] > 0 and ppl["paid_e4"] >= ppl["due_e4"]:
                ppl["st"] = "Paid"
            elif ppl["paid_e4"] > 0:
                ppl["st"] = "Partial"
            else:
                ppl["st"] = "Unpaid"
            ppl["txs"].sort(key=lambda t: (
                (t.get("log_date") or "") if len(t.get("log_date") or "") >= 19 else (t.get("log_date") or "") + " 00:00:00",
                str(t.get("payment_log_id") or ""),
            ))

        plist = sorted(people.values(), key=lambda x: (x["family"] or "", x["name"] or ""))
        dates = [(r.get("log_date") or "")[:10] for r in chs if r.get("log_date")]
        descs = sorted({(r.get("description") or "").strip() for r in chs if (r.get("description") or "").strip()})
        cnt = {k: sum(1 for x in plist if x["st"] == k) for k in ("Paid", "Partial", "Unpaid")}
        events.append({
            "key": key,
            "cycle_year": year,
            "slug": slug,
            "name": label,
            "descriptions": descs,
            "first_date": min(dates) if dates else "",
            "last_date": max(dates) if dates else "",
            "n_people": len(plist),
            "due_e4": sum(x["due_e4"] for x in plist),
            "paid_e4": sum(x["paid_e4"] for x in plist),
            "owed_e4": sum(x["bal_e4"] for x in plist),
            "cnt": cnt,
            "people": plist,
            "expected": False,
            "not_yet_charged": False,
        })
    events.sort(key=lambda e: (e["last_date"] or "", e["name"]), reverse=True)
    return events

def charge_event(c, slug):
    if not slug:
        return None
    evs = charge_events(c)
    for ev in evs:
        if ev["slug"] == slug:
            return ev
    # Bare "recharter" prefers the current-cycle event, then a unique match.
    hits = [ev for ev in evs if ev["slug"] == slug or event_slug(ev.get("key") or "") == slug]
    if len(hits) == 1:
        return hits[0]
    cur = [ev for ev in hits if is_current_cycle_year(ev.get("cycle_year"))]
    if len(cur) == 1:
        return cur[0]
    return None

def default_db_path():
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.environ.get("T456_MEMBERS_DB") or "",
        os.path.join(here, "data", "members.db"),
        os.path.join(os.path.dirname(here), "data", "members.db"),
        "/srv/t456/data/members.db",
        os.path.expanduser("~/apps/t456-site/data/members.db"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return candidates[1]

def default_csv_path():
    import glob
    here = os.path.dirname(os.path.abspath(__file__))
    dirs = [
        os.path.join(here, "data", "seed", "scoutbook"),
        os.path.join(os.path.dirname(here), "data", "seed", "scoutbook"),
        os.path.expanduser("~/apps/t456-site/data/seed/scoutbook"),
        "/srv/t456/data/seed/scoutbook",
    ]
    patterns = (
        "Troop0456B_PaymentLog_*.csv",
        "Troop0456B_PaymentTransactions_*.csv",
        "Troop0456BPaymentTransactions_*.csv",
        "Troop0456BPaymentLogReport_*.csv",
        "*PaymentTransactions_*.csv",
        "*PaymentLogReport_*.csv",
        "*PaymentLog_*.csv",
    )
    found = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for pat in patterns:
            found.extend(glob.glob(os.path.join(d, pat)))
        if found:
            break
    if not found:
        return ""
    def key(p):
        m = re.search(r"(20\d{6})", os.path.basename(p))
        return (m.group(1) if m else "", os.path.getmtime(p), p)
    return sorted(found, key=key)[-1]

def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Import a Scoutbook Payment Log CSV into the Troop 456 tracker.")
    p.add_argument("csv", nargs="?", help="Path to the Payment Log CSV (Format A or B). Default: newest Troop 456 file in data/seed/scoutbook/")
    p.add_argument("--db", default=None, help="Path to members.db (default: auto-detect)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--full", dest="full", action="store_true", default=True, help="Treat as a full all-dates export (default).")
    g.add_argument("--partial", dest="full", action="store_false", help="Filtered export: upsert only, never mark removals.")
    p.add_argument("--reseed-aliases", action="store_true", help="Replace the T456 alias table with the starter list.")
    p.add_argument("--dry-run", action="store_true", help="Parse and report, but do not write the database.")
    args = p.parse_args(argv)

    db_path = args.db or default_db_path()
    csv_path = args.csv or default_csv_path()
    if not csv_path or not os.path.isfile(csv_path):
        print("ERROR: no Payment Log CSV found. Pass the path explicitly.", file=sys.stderr)
        return 2
    if not os.path.isfile(db_path):
        print("ERROR: database not found: %s" % db_path, file=sys.stderr)
        return 2

    print("csv=%s" % csv_path)
    print("db=%s" % db_path)
    print("full=%s dry_run=%s" % (args.full, args.dry_run))

    if args.dry_run:
        parsed = parse_csv_file(csv_path)
        print("format=%s rows=%d quarantined=%d error=%s" % (parsed["format"], len(parsed["rows"]), len(parsed["quarantined"]), parsed.get("error") or ""))
        for q in parsed["quarantined"][:10]:
            print("  quarantine:", q["reason"])
        c = connect(db_path)
        try:
            ensure_schema(c)
            aliases = load_aliases(c)
            needs = map_rows(parsed["rows"], aliases, existing_tx_map(c))
            index = roster_index(c)
            mid = mname = un = 0
            people_un = set()
            types = {"Credit": 0, "Charge": 0, "Payment": 0, "Debit": 0}
            for r in parsed["rows"]:
                person, how, note = match_person(r, index)
                if how == "id":
                    mid += 1
                elif how == "name":
                    mname += 1
                else:
                    un += 1
                    people_un.add(r.get("bsa_member_id") or (r.get("first_name") + " " + r.get("last_name")))
                types[r["payment_type"]] = types.get(r["payment_type"], 0) + 1
            print("matched=%d (id=%d name=%d) unmatched_rows=%d unmatched_people=%d" % (mid + mname, mid, mname, un, len(people_un)))
            print("credits=%d charges=%d payments=%d debits=%d" % (types["Credit"], types["Charge"], types["Payment"], types["Debit"]))
            if needs:
                print("needs alias:", "; ".join(needs))
            if quarantine_fail(len(parsed["rows"]), len(parsed["quarantined"])):
                print("FAIL threshold would abort the import")
        finally:
            c.close()
        return 0 if not parsed.get("error") else 1

    c = connect(db_path)
    try:
        ensure_schema(c)
        if args.reseed_aliases:
            n = seed_aliases(c, force=True)
            print("reseeded %d T456 alias rows" % n)
        summary = import_file(c, csv_path, full=args.full)
        c.commit()
        print("status=%s" % summary["status"])
        print("format=%s rows=%s upserted=%s quarantined=%s" % (summary["source_format"], summary["row_count"], summary["upserted"], summary["quarantined"]))
        print("matched=%s (id=%s name=%s) unmatched_rows=%s unmatched_people=%s" % (summary["matched"], summary["matched_by_id"], summary["matched_by_name"], summary["unmatched"], summary.get("unmatched_people", 0)))
        print("credits=%s charges=%s payments=%s debits=%s" % (summary["credits"], summary["charges"], summary["payments"], summary["debits"]))
        print("balances_total=%s credit_accounts=%s owe=%s settled=%s" % (money_e4(summary["balances_total_e4"]), summary["people_with_credit"], summary["people_who_owe"], summary["people_settled"]))
        if summary["needs_alias"]:
            print("needs alias:", "; ".join(summary["needs_alias"]))
        if summary["removed_review"]:
            print("removed_to_review=%s" % summary["removed_review"])
        for f in summary["flags"]:
            print("flag:", f)
        if summary.get("error"):
            print("ERROR:", summary["error"], file=sys.stderr)
            return 1
        print("detail:", summary["detail"])
        return 0
    finally:
        c.close()

if __name__ == "__main__":
    sys.exit(main())
