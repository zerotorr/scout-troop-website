"""Troop 456 leader-portal UI for Scoutbook Payment Log sync.

Read-only history from pay_sync. Charges, families and CSV are sourced from the Scoutbook Payment Log only.
"""
import html, urllib.parse, re, csv, io, datetime as dt
import app as A
import pay_sync as S

esc = lambda v: html.escape(str(v if v is not None else ""))
EXTRA_CSS = '\n.pay .sbbadge{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;background:rgba(10,18,32,.94);border:1px solid rgba(255,210,0,.55);border-left:6px solid #ffd200;border-radius:12px;padding:8px 14px;margin:0 0 12px;color:#e8f1fa;font-size:14px}\n.pay .sbbadge .pill{display:inline-flex;align-items:center;gap:6px;background:rgba(255,210,0,.16);border:1px solid rgba(255,210,0,.55);color:#ffe680;border-radius:999px;padding:3px 11px;font:700 12.5px var(--sans)}\n.pay .sbbadge .when{color:#cfd8e3}\n.pay .sbbadge a{color:#ffd200;font-weight:700}\n.pay .unq{background:rgba(60,30,8,.94);border:1px solid #f59e0b;border-left:6px solid #f59e0b;border-radius:12px;padding:10px 14px;margin:0 0 12px;color:#fde68a}\n.pay .unq h4{margin:0 0 6px;color:#fbbf24;font:700 16px var(--sans)}\n.pay .unq p{margin:0 0 8px;color:#fde68a}\n.pay .unq table{width:100%;border-collapse:collapse;font-size:13.5px}\n.pay .unq td,.pay .unq th{padding:5px 8px;text-align:left;border-bottom:1px solid rgba(245,158,11,.25);vertical-align:top}\n.pay .unq th{color:#fde68a;font-size:12px;letter-spacing:.04em;text-transform:uppercase}\n.pay .rohint{font-size:13.5px;color:#dbeafe;border-left:4px solid #3b82f6;padding:8px 12px;background:rgba(15,30,70,.9);border-radius:8px;margin:0 0 12px}\n.pay .revbox{background:rgba(30,20,10,.94);border:1px solid #fb923c;border-left:6px solid #fb923c;border-radius:12px;padding:10px 14px;margin:0 0 12px;color:#ffedd5}\n.pay .revbox h4{margin:0 0 6px;color:#fdba74}\n.pay .tog{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 12px}\n.pay .tog a{display:inline-flex;align-items:center;min-height:40px;padding:4px 14px;border-radius:999px;background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.3);color:#e8f1fa;text-decoration:none;font:600 14px var(--sans)}\n.pay .tog a.on{background:#ffd200;color:#2b1d00;border-color:#ffd200}\n.pay .alist{display:flex;flex-direction:column;gap:8px;margin:0 0 12px}\n.pay .arow{display:grid;grid-template-columns:minmax(160px,1.4fr) minmax(140px,1fr) minmax(160px,.9fr);gap:8px 14px;align-items:center;background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.13);border-left:6px solid var(--sc,#334155);border-radius:12px;padding:10px 14px;text-decoration:none;color:#e8f1fa}\n.pay .arow[data-st=credit]{--sc:#16a34a}.pay .arow[data-st=owe]{--sc:#c8102e}.pay .arow[data-st=settled]{--sc:#64748b}.pay .arow[data-st=none]{--sc:#334155}\n.pay .arow:hover,.pay .arow:focus-visible{border-color:#ffd200;outline:none;box-shadow:0 0 0 2px rgba(255,210,0,.4)}\n.pay .arow b{font-size:16px;color:#fff}.pay .arow small{display:block;color:#cfd8e3}\n.pay .abal{font:700 18px var(--mono);color:#fff;text-align:right}\n.pay .abal .sub{display:block;font:600 12px var(--sans);color:#cfd8e3}\n.pay table.sbtx{width:100%;border-collapse:collapse;font-size:14px;background:rgba(10,18,32,.94);border-radius:12px;overflow:hidden}\n.pay table.sbtx th,.pay table.sbtx td{padding:7px 10px;text-align:left;border-bottom:1px solid rgba(255,255,255,.08);vertical-align:top}\n.pay table.sbtx th{background:rgba(0,0,0,.25);color:#ffe680;font-size:12px;letter-spacing:.04em;text-transform:uppercase}\n.pay table.sbtx .num{font:700 14px var(--mono);white-space:nowrap;text-align:right}\n.pay table.sbtx .neg{color:#fecaca}.pay table.sbtx .pos{color:#bbf7d0}\n.pay table.sbtx caption{caption-side:bottom;text-align:left;color:#cfd8e3;font-size:13px;padding:8px 2px}\n@media(max-width:700px){\n.pay .arow{grid-template-columns:1fr auto}\n.pay .abal{text-align:left}\n.pay table.sbtx{display:block;overflow-x:auto}\n}\n'


# Status pills used for Scoutbook account state (in addition to payments.py charge states)
EXTRA_CSS += (
    ".payst.p-credit{background:#15803d;color:#fff}"
    ".payst.p-owe{background:#c8102e;color:#fff}"
    ".payst.p-settled{background:#475569;color:#fff}"
    ".pay details.unq>summary{cursor:pointer;font:700 16px var(--sans);color:#fbbf24;min-height:40px;display:flex;align-items:center;gap:8px;list-style:none}"
    ".pay details.unq>summary::-webkit-details-marker{display:none}"
    ".pay details.unq>summary::before{content:\"\\25B8\";color:#ffd200}"
    ".pay details[open].unq>summary::before{content:\"\\25BE\";color:#ffd200}"
    ".pay details.unq>summary+*{margin-top:8px}"
)


EXTRA_CSS += """
.pay .cc .pnum{margin:6px 0;gap:20px}
.pay .evsec{margin:0 0 22px}
.pay .evsec h3{margin:16px 0 8px;color:#ffe680;font:700 18px var(--sans)}
.pay .evcols{display:grid;grid-template-columns:minmax(180px,2.2fr) minmax(100px,.9fr) repeat(4,minmax(64px,.7fr)) minmax(100px,.9fr);gap:8px 10px;align-items:center}
.pay .evhdr{padding:6px 14px;color:#ffe680;font:700 11px var(--sans);letter-spacing:.04em;text-transform:uppercase}
.pay .ev{background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.13);border-left:6px solid #64748b;border-radius:12px;padding:10px 14px;margin:0 0 10px;color:#e8f1fa}
.pay .evtitle b{display:block;font:700 16px var(--sans);color:#fff}
.pay .evtitle small{display:block;color:#cfd8e3;font-size:13px}
.pay .evbody>span{font:600 15px var(--mono);color:#fff}
.pay .evnone{margin:6px 0 0;font:700 14px var(--sans);color:#ffe680}
.pay .evdrill{margin-top:8px;border-top:1px dashed rgba(255,255,255,.2);padding-top:4px}
.pay .evdrill>summary{cursor:pointer;color:#ffe680;font-weight:700;min-height:36px}
.pay .duesstrip{background:rgba(10,18,32,.94);border:1px solid rgba(255,210,0,.4);border-left:6px solid #ffd200;border-radius:12px;padding:12px 14px;margin:8px 0 16px}
.pay .duesstrip h3{margin:0 0 6px;color:#ffe680;font:700 18px var(--sans)}
.pay .duesitem{border-top:1px solid rgba(255,255,255,.1);padding:10px 0 4px;margin-top:8px}
.pay .duesitem b{display:block;color:#fff;font-size:16px}
.pay .duesitem small{display:block;color:#cfd8e3}
@media(max-width:700px){
.pay .evhdr{display:none}
.pay .evcols{display:block}
.pay .evbody>span,.pay .evtitle{display:flex;justify-content:space-between;gap:10px;padding:3px 0;font:600 15px var(--sans);color:#e8f1fa}
.pay .evbody>span::before,.pay .evtitle::before{content:attr(data-l);font:700 11px var(--sans);text-transform:uppercase;letter-spacing:.04em;color:#ffe680}
.pay .evtitle{flex-direction:column;align-items:flex-start}
.pay .evtitle::before{content:none}
}
.pay details.pastyrs{margin:16px 0 12px;background:rgba(10,18,32,.94);border:1px solid rgba(255,255,255,.2);border-left:6px solid #64748b;border-radius:12px;padding:10px 14px}
.pay details.pastyrs>summary{cursor:pointer;font:700 16px var(--sans);color:#e2e8f0;min-height:40px;display:flex;align-items:center;gap:8px;list-style:none}
.pay details.pastyrs>summary::-webkit-details-marker{display:none}
.pay details.pastyrs>summary::before{content:"\u25B8";color:#94a3b8}
.pay details[open].pastyrs>summary::before{content:"\u25BE";color:#94a3b8}
.pay details.pastyrs>summary+*{margin-top:8px}
.pay .cc.expected{border-left-color:#64748b}
"""

def badge_html(c, B, link=True):
    info = S.sync_info(c)
    if not info:
        body = '<span class=pill>Not yet synced from Scoutbook</span><span class=when>Drop a Payment Log export in the seed folder and run the import script.</span>'
        if link:
            body += f' <a href="{B}/leaders/payments/accounts">Scoutbook accounts</a>'
        return f'<div class=sbbadge role=status>{body}</div>'
    status = info.get("status") or ""
    when = esc(info.get("when_et") or "")
    fn = esc(info.get("source_file") or "")
    pill = "Synced from Scoutbook" if status == "ok" else "Scoutbook sync issue"
    extra = ""
    if status != "ok":
        extra = f' <span class=when>{esc(info.get("detail") or status)}</span>'
    more = f' <a href="{B}/leaders/payments/accounts">View accounts</a>' if link else ""
    return f'<div class=sbbadge role=status><span class=pill>{pill}</span><span class=when>Last synced {when}{" · " + fn if fn else ""}</span>{extra}{more}</div>'

def unmatched_box(c, B, compact=False):
    people = S.unmatched_people(c)
    if not people:
        return ""
    n = len(people)
    summary = "Unmatched / former members (%d) — not on current roster" % n
    if compact:
        inner = (f'<p>{n} {"person" if n==1 else "people"} in the Payment Log could not be matched to the current roster. '
                 f'They are often former members. Nothing was auto-created. '
                 f'<a href="{B}/leaders/payments/accounts">Review the queue</a>.</p>')
    else:
        rows = []
        for ppl in people:
            name = (" ".join((ppl["first_name"] or "", ppl["last_name"] or "")).strip() or "(no name)")
            nick = f' ({esc(ppl["nickname"])})' if ppl.get("nickname") else ""
            href = f'{B}/leaders/payments/accounts/person?u={urllib.parse.quote(ppl["bsa_member_id"] or "")}'
            rows.append(
                f'<tr><td><a href="{href}"><b>{esc(name)}</b></a>{nick}</td>'
                f'<td>{esc(ppl["bsa_member_id"] or chr(8212))}</td>'
                f'<td>{ppl["n_tx"]}</td>'
                f'<td>{esc(S.money_e4(ppl["balance_e4"] or 0))}</td>'
                f'<td>{esc(ppl["last_date"] or "")}</td>'
                f'<td>{esc(ppl["match_note"] or "")}</td></tr>'
            )
        inner = (
            f'<p>These Payment Log people are not on the current Troop 456 roster, so they were not auto-added. '
            f'Most are former members with historical 2022 recharter charges that were later zeroed out. '
            f'Open a name to see the read-only Scoutbook rows.</p>'
            f'<table><thead><tr><th>Name</th><th>BSA Member ID</th><th>Rows</th><th>Balance</th><th>Last date</th><th>Note</th></tr></thead>'
            f'{"".join(rows)}</table>'
        )
    # Collapsed by default: no "open" attribute.
    return f'<details class=unq id=unmatched><summary>{esc(summary)}</summary>{inner}</details>'


def removed_box(c):
    rows = S.removed_review(c)
    if not rows:
        return ""
    tr = []
    for r in rows:
        name = (" ".join((r["first_name"] or "", r["last_name"] or "")).strip() or r["payment_log_id"])
        tr.append(
            f'<tr><td>{esc(r["payment_log_id"])}</td><td>{esc(name)}</td>'
            f'<td>{esc(r["log_date"] or "")}</td><td>{esc(r["payment_type"] or "")}</td>'
            f'<td>{esc(S.money_e4(r["amount_e4"]))}</td><td>{esc(r["description"] or "")}</td>'
            f'<td>{esc(r["source_file"] or "")}</td></tr>'
        )
    return (f'<div class=revbox id=removed><h4>Removed in the latest export — review list ({len(rows)})</h4>'
            f'<p>These rows were in a previous sync but missing from the latest full export. '
            f'They are excluded from totals and have <b>not</b> been deleted. Edit the record in Scoutbook if it should come back, then re-run the import.</p>'
            f'<table class=sbtx><thead><tr><th>Log ID</th><th>Name</th><th>Date</th><th>Type</th><th>Amount</th><th>Description</th><th>Export</th></tr></thead>{"".join(tr)}</table></div>')

def st_pill(code, label):
    return f'<span class="payst p-{esc(code)}">{esc(label)}</span>'

def _inc_from_q(q):
    raw = (q.get("inc", [""]) or [""])[0]
    inc = raw in ("1", "all", "yes")
    return inc, inc

def pg_accounts(P, s, u, q):
    B = A.G["BASE"]
    inc_adults, inc_former = _inc_from_q(q)
    with A.db() as c:
        S.ensure_schema(c)
        unq = unmatched_box(c, B, compact=False)
        rem = removed_box(c)
        needs = S.needs_alias_list(c)
        rows = S.account_rows(c, include_adults=inc_adults, include_former=inc_former)
        credit = owe = settled = none = 0
        cred_e4 = owe_e4 = 0
        for r in rows:
            code, _lab = S.account_status(r["balance_e4"], r["has_history"])
            if code == "credit":
                credit += 1
                cred_e4 += r["balance_e4"] or 0
            elif code == "owe":
                owe += 1
                owe_e4 += abs(r["balance_e4"] or 0)
            elif code == "settled":
                settled += 1
            else:
                none += 1
    cards = (
        f'<div class=sum>{P.sc("Account credit", S.money_e4(cred_e4) or "$0.00", "#16a34a", f"{credit} with a credit")}'
        f'{P.sc("Still owed", S.money_e4(owe_e4) or "$0.00", "#c8102e", f"{owe} owe a balance")}'
        f'{P.sc("Settled", str(settled), "#64748b", "zero balance, has history")}'
        f'{P.sc("No history", str(none), "#334155", "not shown as $0")}</div>'
    )
    qs_on = f"{B}/leaders/payments/accounts?inc=1"
    qs_off = f"{B}/leaders/payments/accounts"
    tog = (f'<div class=tog role=group aria-label="Who to show">'
           f'<a class="{"" if inc_adults else "on"}" href="{qs_off}">Current members</a>'
           f'<a class="{"on" if inc_adults else ""}" href="{qs_on}">Include adults and former members</a></div>')
    items = []
    for r in rows:
        code, label = S.account_status(r["balance_e4"], r["has_history"])
        href = f'{B}/leaders/payments/accounts/person?p={urllib.parse.quote(r["pkey"])}'
        kind = "Adult" if r["kind"] == "adult" else "Scout"
        extra = " · former" if r.get("is_former") else ""
        group = r.get("group") or ""
        flag = f'<small>Flag: {esc(r["flagged"])}</small>' if r.get("flagged") else ""
        bal = S.money_e4(r["balance_e4"]) if r["has_history"] else chr(8212)
        sub = f'{r["n_tx"]} Scoutbook row{"s" if r["n_tx"]!=1 else ""}' if r["has_history"] else "No Scoutbook payment history"
        items.append(
            f'<a class=arow data-st={code} href="{href}"><div><b>{esc(P.dname(r["name"], r["kind"]))}</b>'
            f'<small>{esc(kind + extra)} · {esc(group)}</small>{flag}</div>'
            f'<div class=abal>{esc(bal)}<span class=sub>{esc(sub)}</span></div>'
            f'<div class=atail>{st_pill(code, label)}<div class=ago>View details &rsaquo;</div></div></a>'
        )
    lst = f'<div class=alist>{"".join(items)}</div>' if items else '<div class=empty2><p>No people to show for this filter.</p></div>'
    alias = ""
    if needs:
        alias = ('<div class=pbox><h4 style="margin:0 0 6px">Needs an alias</h4><p class=help>'
                 'These Scoutbook labels are not in the Troop 456 alias table yet, so they are kept as their own key. '
                 'Popcorn and account-credit rows are already classified.</p><ul>' +
                 "".join(f'<li>{esc(n["charge_key"])} ({n["n"]})</li>' for n in needs) + "</ul></div>")
    body = (
        f'<p class=lead style="margin:0 0 10px">Computed Scoutbook account balances for Troop 456. '
        f'Current members are shown first. Scoutbook rows cannot be edited here — change them in Scoutbook and re-run the import. '
        f'These pages are read-only. To change a balance, edit the Payment Log in Scoutbook and re-run the import.</p>'
        f'{cards}{tog}'
        f'<p class=help>Showing <b>{len(rows)}</b> {"person" if len(rows)==1 else "people"}.</p>'
        f'<p class=ahint>&#128073; Click a name to see their payment details.</p>{lst}'
        f'{unq}{rem}{alias}'
    )
    return P.page(s, u, "Scoutbook accounts", "accounts", body, "/leaders/payments")

def pg_person(P, s, u, q):
    B = A.G["BASE"]
    pkey = (q.get("p", [""]) or [""])[0].strip()
    ubsa = (q.get("u", [""]) or [""])[0].strip()
    person_key = pkey if pkey else ("U:" + ubsa if ubsa else "")
    if not person_key or len(person_key) > 80 or not person_key.startswith(("S:", "A:", "U:")):
        return A.redirect(s, "/leaders/payments/accounts")
    with A.db() as c:
        S.ensure_schema(c)
        txs = S.person_tx(c, person_key)
        name = ""
        kind = "scout"
        group = ""
        if pkey:
            idx = S.roster_index(c)
            person = next((x for x in idx["people"] if x["pkey"] == pkey), None)
            if person:
                name, kind, group = person["name"], person["kind"], person.get("group") or ""
            elif txs:
                name = (" ".join((txs[0]["first_name"] or "", txs[0]["last_name"] or "")).strip())
        else:
            if txs:
                name = (" ".join((txs[0]["first_name"] or "", txs[0]["last_name"] or "")).strip())
            kind = "unknown"
        running = 0
        body_rows = []
        for t in txs:
            running += t["amount_e4"] or 0
            amt = t["amount_e4"] or 0
            cls = "pos" if amt > 0 else ("neg" if amt < 0 else "")
            keylab = t["charge_key"] or ""
            if t.get("is_account_credit"):
                keylab = keylab or "Account Credit"
            desc = t["description"] or ""
            note = t["notes"] or ""
            body_rows.append(
                f'<tr><td>{esc(t["log_date"][:10] if t["log_date"] else "")}</td>'
                f'<td>{esc(t["payment_type"])}</td>'
                f'<td>{esc(keylab)}</td>'
                f'<td>{esc(desc)}{("<br><small>"+esc(note)+"</small>") if note else ""}</td>'
                f'<td class="num {cls}">{esc(S.money_e4(amt))}</td>'
                f'<td class=num>{esc(S.money_e4(running))}</td>'
                f'<td>{esc(t["payment_log_id"])}{(" · "+esc(t["trxn_id"])) if t.get("trxn_id") else ""}</td></tr>'
            )
        has = bool(txs)
        code, label = S.account_status(running if has else None, has)
    title = P.dname(name or person_key, kind if kind in ("scout", "adult") else "adult")
    head = f'<p class=lead>{esc("Adult" if kind=="adult" else ("Scout" if kind=="scout" else "Not on the current roster"))}{" · "+esc(group) if group else ""}</p>'
    hint = ('<div class=rohint><b>These rows come from Scoutbook and cannot be edited here.</b> '
            'To change one, edit it in Scoutbook, save a fresh Payment Log export in the seed folder, and re-run the import. '
            'These pages are read-only; nothing is entered on the website.</div>')
    if not txs:
        table = '<div class=empty2><p>No Scoutbook payment history for this person.</p></div>'
        totals = st_pill(code, label)
    else:
        table = (f'<table class=sbtx><thead><tr><th>Date</th><th>Type</th><th>Applied to</th><th>Description</th>'
                 f'<th class=num>Amount</th><th class=num>Running</th><th>Payment Log ID</th></tr></thead>'
                 f'{"".join(body_rows)}'
                 f'<caption>Running balance is the sum of signed Scoutbook amounts in date order, then Payment Log ID. Format B has no Scoutbook Net Change, so this computed total is the headline figure.</caption></table>')
        totals = f'{st_pill(code, label)} <b style="font:700 20px var(--mono);color:#fff;margin-left:8px">{esc(S.money_e4(running) if has else "")}</b>'
    body = (f'{head}<div class=ptop>{totals}</div>{hint}{table}'
            f'<div class=tools><a class="pb gh sm" href="{B}/leaders/payments/accounts">&larr; All Scoutbook accounts</a></div>')
    return P.page(s, u, title, "accounts", body, "/leaders/payments/accounts")

DOT = "\u00b7"
EMDASH = "\u2014"
ELLIP = "\u2026"

def _e4_cents(v):
    return int((v or 0) // 100)

def _st_class(st):
    return {"Paid": "p-paid", "Partial": "p-partial", "Unpaid": "p-unpaid"}.get(st, "p-none")

def _person_href(B, p):
    if p.get("pkey"):
        return f'{B}/leaders/payments/accounts/person?p={urllib.parse.quote(p["pkey"])}'
    bsa = p.get("bsa_member_id") or ""
    if bsa:
        return f'{B}/leaders/payments/accounts/person?u={urllib.parse.quote(bsa)}'
    return f'{B}/leaders/payments/accounts'

def _date_range(P, ev):
    a, b = ev.get("first_date") or "", ev.get("last_date") or ""
    if not a and not b:
        return ""
    if a == b or not b:
        return P.fdate(a)
    if not a:
        return P.fdate(b)
    return P.fdate(a) + " \u2013 " + P.fdate(b)

def _event_meta(P, ev):
    bits = []
    desc = ev.get("descriptions") or []
    if len(desc) == 1:
        bits.append(desc[0])
    elif len(desc) > 1:
        bits.append("; ".join(desc[:3]) + ("\u2026" if len(desc) > 3 else ""))
    dr = _date_range(P, ev)
    if dr:
        bits.append("Charged " + dr)
    n = ev["n_people"]
    bits.append(f"{n} {'person' if n == 1 else 'people'}")
    return " \u00b7 ".join(bits)

def _event_status(ev):
    if ev["n_people"] == 0:
        return '<span class="payst p-none">No one on this charge</span>', "#6b7280"
    if ev["owed_e4"] == 0:
        return '<span class="payst p-paid">All settled</span>', "#16a34a"
    n = ev["cnt"]["Unpaid"] + ev["cnt"]["Partial"]
    return f'<span class="payst p-unpaid">{n} still owe</span>', "#c8102e"

def _sumcards(P, due_e4, paid_e4, owed_e4):
    return P.sumcards(_e4_cents(due_e4), _e4_cents(paid_e4), _e4_cents(owed_e4))

def _kind_label(kind):
    return {"scout": "Scout", "adult": "Adult"}.get(kind, "Not on current roster")

def _et_from_ts(ts):
    from payments import ET
    d = dt.datetime.fromtimestamp(int(ts), ET)
    ampm = d.strftime("%I:%M %p").lstrip("0")
    return d.strftime("%m/%d/%Y ") + ampm


def _past_years_box(inner, n):
    if not inner or not n:
        return ""
    label = "Past years (%d) — not in the current-year totals" % n
    return (
        f'<details class="pbox pastyrs"><summary>{esc(label)}</summary>'
        '<p class=help>These are older Scoutbook charges, such as prior recharter years. '
        'They are kept for history and do not count toward the headline totals.</p>'
        f'{inner}</details>'
    )

def _charge_card(P, B, ev):
    if ev.get("not_yet_charged") or ev.get("expected"):
        return (
            f'<div class="cc expected" style="--cl:#64748b">'
            f'<div class=r2><h4>{esc(ev["name"])}</h4><span class=chip>Expected</span></div>'
            f'<div class=m2>Current recharter cycle</div>'
            '<div class=evnone>Not yet charged in Scoutbook</div></div>'
        )
    stp, cl = _event_status(ev)
    meta = esc(_event_meta(P, ev))
    href = f'{B}/leaders/payments/charge/{esc(ev["slug"])}'
    return (
        f'<a class=cc style="--cl:{cl}" href="{href}">'
        f'<div class=r2><h4>{esc(ev["name"])}</h4><span class=chip>Scoutbook</span></div>'
        f'<div class=m2>{meta}</div>'
        f'<div class=pnum><span><small>Due</small>{esc(S.money_e4(ev["due_e4"]))}</span>'
        f'<span><small>Collected</small>{esc(S.money_e4(ev["paid_e4"]))}</span>'
        f'<span><small>Owed</small>{esc(S.money_e4(ev["owed_e4"]))}</span></div>'
        f'{P.bar(_e4_cents(ev["paid_e4"]), _e4_cents(ev["due_e4"]))}{stp}</a>'
    )

def _expected_recharter_card(today):
    return {
        "name": S.expected_recharter_label(today),
        "slug": None,
        "cycle_year": S.current_recharter_year(today),
        "expected": True,
        "not_yet_charged": True,
        "due_e4": 0, "paid_e4": 0, "owed_e4": 0,
        "n_people": 0,
        "cnt": {"Paid": 0, "Partial": 0, "Unpaid": 0},
        "descriptions": [],
        "first_date": "", "last_date": "",
        "people": [],
    }

def pg_charges(P, s, u, q=None):
    B = A.G["BASE"]
    today = P.today()
    with A.db() as c:
        S.ensure_schema(c)
        evs = S.charge_events(c)
    current, past = S.split_cycle_events(evs, today)
    ry = S.current_recharter_year(today)
    if not any("recharter" in (ev.get("name") or "").lower() and str(ry) in (ev.get("name") or "") for ev in current):
        current = [_expected_recharter_card(today)] + current
    real_current = [ev for ev in current if not ev.get("expected") and not ev.get("not_yet_charged")]
    sy0, sy1 = S.scouting_year_bounds(today)
    year_lab = "Sep %s%sAug %s" % (sy0, "\u2013", sy1)
    rec_lab = S.expected_recharter_label(today)
    if not real_current:
        cards_sum = (
            '<div class=empty2><p>No current-year charges in Scoutbook yet. '
            'Campouts, dues and ' + esc(rec_lab) + ' will appear in the totals '
            'once the treasurer adds them to the Scoutbook Payment Log.</p></div>'
        )
    else:
        td = sum(ev["due_e4"] for ev in real_current)
        tp = sum(ev["paid_e4"] for ev in real_current)
        to = sum(ev["owed_e4"] for ev in real_current)
        cards_sum = _sumcards(P, td, tp, to)
    lst = '<div class=clist>' + "".join(_charge_card(P, B, ev) for ev in current) + '</div>'
    heading = '<h3 style="margin:6px 0 8px">Charges (%d)</h3>' % len(real_current)
    past_box = _past_years_box(
        '<div class=clist>' + "".join(_charge_card(P, B, ev) for ev in past) + '</div>',
        len(past),
    )
    body = (
        '<div class=ptop><p class=lead>See who has paid. These pages are read-only. '
        'Headline totals are the current scouting year (' + year_lab + ') '
        'and the current recharter (' + esc(rec_lab) + '). '
        'Charges come from the Scoutbook Payment Log \u2014 campouts, dues and recharter '
        'appear here once the treasurer logs them in Scoutbook and the import is re-run.</p></div>'
        + cards_sum +
        '<form class=tools method=get action="' + B + '/leaders/payments/people" role=search>'
        '<input type=search name=q placeholder="Find a Scout, adult or family" aria-label="Find a Scout, adult or family">'
        '<button class="pb gh sm" type=submit>Find</button>'
        '<a class="pb gh sm" href="' + B + '/leaders/payments/export.csv">Download CSV</a></form>'
        + heading + lst + past_box
    )
    return P.page(s, u, "Payments", "charges", body)

def pg_event(P, s, u, slug, q):
    B = A.G["BASE"]
    with A.db() as c:
        S.ensure_schema(c)
        ev = S.charge_event(c, slug)
    if not ev:
        return A.redirect(s, "/leaders/payments")
    flt = (q.get("f", [""]) or [""])[0].strip().lower()
    if flt not in ("unpaid", "paid", "partial", ""):
        flt = ""
    qfind = (q.get("q", [""]) or [""])[0].strip()
    def ok(p):
        if flt == "unpaid" and p["st"] not in ("Unpaid", "Partial"):
            return False
        if flt == "paid" and p["st"] != "Paid":
            return False
        if flt == "partial" and p["st"] != "Partial":
            return False
        if qfind:
            hay = " ".join([p["name"], p.get("family") or "", p["st"], ev["name"]]).lower()
            if qfind.lower() not in hay:
                return False
        return True
    shown = [p for p in ev["people"] if ok(p)]
    chips = []
    for key, lab in (("", "Everyone"), ("unpaid", "Not paid yet"), ("paid", "Paid"), ("partial", "Partial")):
        href = f'{B}/leaders/payments/charge/{esc(ev["slug"])}'
        qs = []
        if key:
            qs.append("f=" + key)
        if qfind:
            qs.append("q=" + urllib.parse.quote(qfind))
        if qs:
            href += "?" + "&".join(qs)
        on = " on" if flt == key else ""
        chips.append(f'<a class="chip{on}" href="{href}">{lab}</a>')
    rows = []
    for p in shown:
        href = _person_href(B, p)
        nm = P.dname(p["name"], p["kind"] if p["kind"] in ("scout", "adult") else "adult")
        kind = _kind_label(p["kind"])
        fam = (esc(p["family"]) + " family") if p.get("family") else kind
        hist = []
        for t in p["txs"]:
            amt = t["amount_e4"] or 0
            cls = "pos" if amt > 0 else ("neg" if amt < 0 else "")
            hist.append(
                f'<li><span>{esc((t.get("log_date") or "")[:10])} \u00b7 '
                f'<b class="{cls}">{esc(S.money_e4(amt))}</b> {esc(t.get("payment_type") or "")}'
                f'{(DOT + " " + esc(t["description"])) if t.get("description") else ""}'
                f'<small> \u00b7 Log {esc(t.get("payment_log_id") or "")}</small></span></li>'
            )
        more = (f'<details class=pmore><summary>Scoutbook history ({len(p["txs"])})</summary>'
                f'<ul class=hist>{"".join(hist) or "<li>No rows.</li>"}</ul></details>')
        rows.append(
            f'<div class=prow data-st="{esc((p["st"] or "").lower())}">'
            f'<div><b><a href="{href}">{esc(nm)}</a></b><small>{esc(kind)} \u00b7 {fam}</small></div>'
            f'<div class=pnum><span><small>Owes</small>{esc(S.money_e4(p["due_e4"]))}</span>'
            f'<span><small>Paid</small>{esc(S.money_e4(p["paid_e4"]))}</span>'
            f'<span><small>Left</small>{esc(S.money_e4(p["bal_e4"]))}</span></div>'
            f'<span class="payst {_st_class(p["st"])}">{esc(p["st"])}</span>{more}</div>'
        )
    lst = f'<div class=plist>{"".join(rows)}</div>' if rows else '<div class=empty2><p>No people to show for this filter.</p></div>'
    hint = ('<div class=rohint><b>This charge is read-only.</b> A payment or credit counts toward it when '
            'Scoutbook applies it to the charge (Apply To Payment Log ID) or it shares the same charge category. '
            'Account credits such as popcorn are on the Scoutbook accounts tab, not here. '
            'To change anything, edit the Payment Log in Scoutbook and re-run the import.</div>')
    if ev.get('cycle_year') is not None and not S.is_current_cycle_year(ev.get('cycle_year')):
        hint += ('<p class=help>This is a past-year charge and is not included in the current-year headline totals.</p>')

    hidden_f = f'<input type=hidden name=f value="{esc(flt)}">' if flt else ""
    body = (
        f'<p class=lead style="margin:0 0 10px">{esc(_event_meta(P, ev))}</p>'
        f'{hint}{_sumcards(P, ev["due_e4"], ev["paid_e4"], ev["owed_e4"])}'
        f'<form class=tools method=get action="{B}/leaders/payments/charge/{esc(ev["slug"])}" role=search>'
        f'<input type=search name=q value="{esc(qfind)}" placeholder="Find a name" aria-label="Find a name">'
        f'{hidden_f}<button class="pb gh sm" type=submit>Find</button>'
        f'<a class="pb gh sm" href="{B}/leaders/payments/export.csv?charge={esc(ev["slug"])}">Download CSV</a></form>'
        f'<div class=chips>{"".join(chips)}</div>'
        f'<p class=help>Showing <b>{len(shown)}</b> of {ev["n_people"]}.</p>{lst}'
    )
    return P.page(s, u, ev["name"], "charges", body, "/leaders/payments/charges")

def pg_families(P, s, u, q):
    B = A.G["BASE"]
    with A.db() as c:
        S.ensure_schema(c)
        evs = S.charge_events(c)
    current, past = S.split_cycle_events(evs, P.today())
    evs = current
    qfind = (q.get("q", [""]) or [""])[0].strip()
    flt = (q.get("f", [""]) or [""])[0].strip().lower()
    if flt not in ("unpaid", "paid", "partial", ""):
        flt = ""
    by_fam = {}
    td = tp = to = 0
    for ev in evs:
        for p in ev["people"]:
            fam = p.get("family") or "(No family name)"
            by_fam.setdefault(fam, []).append({"event": ev["name"], "slug": ev["slug"], "person": p})
            td += p["due_e4"]; tp += p["paid_e4"]; to += p["bal_e4"]
    fams = []
    for fam, items in by_fam.items():
        due = sum(i["person"]["due_e4"] for i in items)
        paid = sum(i["person"]["paid_e4"] for i in items)
        owed = sum(i["person"]["bal_e4"] for i in items)
        if owed <= 0 and due > 0:
            st = "Paid"
        elif paid > 0 and owed > 0:
            st = "Partial"
        elif due > 0:
            st = "Unpaid"
        else:
            st = "Paid"
        fams.append({"family": fam, "items": items, "due_e4": due, "paid_e4": paid, "owed_e4": owed, "st": st})
    fams.sort(key=lambda x: x["family"] or "")
    def fam_ok(f):
        if flt == "unpaid" and f["st"] not in ("Unpaid", "Partial"):
            return False
        if flt == "paid" and f["st"] != "Paid":
            return False
        if flt == "partial" and f["st"] != "Partial":
            return False
        if qfind:
            hay = " ".join([f["family"]] + [i["person"]["name"] + " " + i["event"] for i in f["items"]]).lower()
            if qfind.lower() not in hay:
                return False
        return True
    shown = [f for f in fams if fam_ok(f)]
    chips = []
    for key, lab in (("", "Everyone"), ("unpaid", "Not paid yet"), ("paid", "Paid"), ("partial", "Partial")):
        href = B + "/leaders/payments/people"
        qs = []
        if key:
            qs.append("f=" + key)
        if qfind:
            qs.append("q=" + urllib.parse.quote(qfind))
        if qs:
            href += "?" + "&".join(qs)
        on = " on" if flt == key else ""
        chips.append(f'<a class="chip{on}" href="{href}">{lab}</a>')
    blocks = []
    for f in shown:
        lines = []
        for i in f["items"]:
            p = i["person"]
            href = _person_href(B, p)
            nm = P.dname(p["name"], p["kind"] if p["kind"] in ("scout", "adult") else "adult")
            lines.append(
                f'<div class=prow data-st="{esc((p["st"] or "").lower())}">'
                f'<div><b><a href="{href}">{esc(nm)}</a></b>'
                f'<small><a href="{B}/leaders/payments/charge/{esc(i["slug"])}">{esc(i["event"])}</a>'
                f' \u00b7 {esc(_kind_label(p["kind"]))}</small></div>'
                f'<div class=pnum><span><small>Owes</small>{esc(S.money_e4(p["due_e4"]))}</span>'
                f'<span><small>Paid</small>{esc(S.money_e4(p["paid_e4"]))}</span>'
                f'<span><small>Left</small>{esc(S.money_e4(p["bal_e4"]))}</span></div>'
                f'<span class="payst {_st_class(p["st"])}">{esc(p["st"])}</span></div>'
            )
        blocks.append(
            f'<section class=pbox><h4 style="margin:0 0 8px">{esc(f["family"])} family '
            f'<span class="payst {_st_class(f["st"])}">{esc(f["st"])}</span></h4>'
            f'<div class=pnum style="margin:0 0 8px"><span><small>Due</small>{esc(S.money_e4(f["due_e4"]))}</span>'
            f'<span><small>Paid</small>{esc(S.money_e4(f["paid_e4"]))}</span>'
            f'<span><small>Left</small>{esc(S.money_e4(f["owed_e4"]))}</span></div>'
            f'{"".join(lines)}</section>'
        )
    if not evs:
        lst = ('<div class=empty2><p>No current-year charges in Scoutbook yet. Campouts, dues and '
               + esc(S.expected_recharter_label(P.today())) +
               ' will appear here once the treasurer adds them to the Scoutbook Payment Log.</p></div>')
        cards_sum = ""
    else:
        lst = "".join(blocks) if blocks else '<div class=empty2><p>No families to show for this filter.</p></div>'
        cards_sum = _sumcards(P, td, tp, to)
    hidden_f = f'<input type=hidden name=f value="{esc(flt)}">' if flt else ""
    srch = (
        f'<form class=tools method=get action="{B}/leaders/payments/people" role=search>'
        f'<input type=search name=q value="{esc(qfind)}" placeholder="Find a Scout, adult or family" aria-label="Find a Scout, adult or family">'
        f'{hidden_f}<button class="pb gh sm" type=submit>Find</button>'
        f'<a class="pb gh sm" href="{B}/leaders/payments/export.csv">Download CSV</a></form>'
    )
    body = (
        '<p class=lead style="margin:0 0 10px">Everything each family owes across Scoutbook charges. '
        'These pages are read-only \u2014 changes are made in Scoutbook, then re-imported.</p>'
        f'{cards_sum}{srch}<div class=chips>{"".join(chips)}</div>'
        f'<p class=help>Showing <b>{len(shown)}</b> {"family" if len(shown)==1 else "families"}.</p>{lst}'
    )
    return P.page(s, u, "Payments by family", "people", body, "/leaders/payments")

def pg_activity(P, s, u):
    from payments import ET
    with A.db() as c:
        S.ensure_schema(c)
        syncs = [dict(r) for r in c.execute("SELECT * FROM pay_sb_sync ORDER BY id DESC LIMIT 50")]
        try:
            old = [dict(r) for r in c.execute("SELECT * FROM pay_log ORDER BY id DESC LIMIT 200")]
            un = {r["id"]: r["display"] for r in c.execute("SELECT id,display FROM users")}
        except Exception:
            old, un = [], {}
    rows = []
    for r in syncs:
        when = _et_from_ts(r["ts"]) if r.get("ts") else ""
        src = (r.get("source_file") or "").rsplit("/", 1)[-1]
        det = [r.get("status") or "", r.get("detail") or ""]
        if src:
            det.append("File: " + src)
        if r.get("source_format"):
            det.append("Format " + str(r["source_format"]))
        rows.append(
            f'<tr><td>{esc(when)}</td><td>Scoutbook import</td>'
            f'<td>{esc((" " + DOT + " ").join(x for x in det if x))}</td></tr>'
        )
    if rows:
        sync_tbl = ('<div class="box tw"><table><thead><tr><th>When (ET)</th><th>What</th><th>Details</th></tr></thead>'
                    f'<tbody>{"".join(rows)}</tbody></table></div>')
    else:
        sync_tbl = '<div class=empty2><p>No Scoutbook imports have been recorded yet.</p></div>'
    old_html = ""
    if old:
        LOGL = {
            "pay_seeded": "Preloaded charges",
            "pay_charge_created": "Charge created",
            "pay_charge_edited": "Charge edited",
            "pay_charge_deleted": "Charge deleted",
            "pay_people_added": "People added",
            "pay_person_removed": "Person removed",
            "pay_recorded": "Payment recorded",
            "pay_export": "CSV exported",
            "pay_waived": "Waived",
            "pay_unwaived": "Unwaived",
            "pay_line_edited": "Line edited",
            "pay_entry_removed": "Payment entry removed",
        }
        otr = []
        for r in old:
            try:
                when = _et_from_ts(r["ts"])
            except Exception:
                when = ""
            who = un.get(r.get("user_id"), "system")
            otr.append(
                f'<tr><td>{esc(when)}</td><td>{esc(who)}</td>'
                f'<td><b>{esc(LOGL.get(r["action"], r["action"]))}</b></td>'
                f'<td>{esc(r.get("detail") or "")}</td></tr>'
            )
        old_html = (
            f'<details class=pbox><summary>Earlier website entries ({len(old)}) \u2014 no longer in use</summary>'
            '<p class=help>These came from the old on-site tracker. They are kept for history and cannot be edited. '
            'They are hidden from the Charges and By family views.</p>'
            '<div class="box tw"><table><thead><tr><th>When (ET)</th><th>Who</th><th>Action</th><th>Details</th></tr></thead>'
            f'<tbody>{"".join(otr)}</tbody></table></div></details>'
        )
    body = (
        '<p class=lead style="margin:0 0 10px">Scoutbook import history, newest first. Times are Eastern (ET). '
        'This log is read-only \u2014 payment records change in Scoutbook, then the import is re-run.</p>'
        f'{sync_tbl}{old_html}'
    )
    return P.page(s, u, "Payments log", "log", body, "/leaders/payments")

def export_events(P, s, u, q):
    from payments import today
    slug = (q.get("charge", [""]) or [""])[0].strip()
    with A.db() as c:
        S.ensure_schema(c)
        evs = S.charge_events(c)
    if slug:
        evs = [e for e in evs if e["slug"] == slug]
    o = io.StringIO()
    w = csv.writer(o)
    w.writerow([
        "Event", "Charged date", "Name", "Scout/Adult", "Family",
        "Amount due", "Amount paid", "Balance", "Status",
        "Row date", "Row type", "Row amount", "Description",
        "Payment Log ID", "BSA Member ID", "Match",
    ])
    for ev in evs:
        for p in ev["people"]:
            kind = _kind_label(p["kind"])
            base = [
                ev["name"], ev.get("first_date") or "",
                p["name"], kind, p.get("family") or "",
                f'{p["due_e4"]/10000:.2f}', f'{p["paid_e4"]/10000:.2f}',
                f'{p["bal_e4"]/10000:.2f}', p["st"],
            ]
            txs = p["txs"] or [None]
            for t in txs:
                if t is None:
                    w.writerow(base + ["", "", "", "", "", p.get("bsa_member_id") or "", p.get("match_how") or ""])
                else:
                    w.writerow(base + [
                        (t.get("log_date") or "")[:10],
                        t.get("payment_type") or "",
                        f'{(t.get("amount_e4") or 0)/10000:.2f}',
                        t.get("description") or "",
                        t.get("payment_log_id") or "",
                        p.get("bsa_member_id") or t.get("bsa_member_id") or "",
                        p.get("match_how") or t.get("match_how") or "",
                    ])
    fn = f'T456_payments_{slug or "all"}_{today().isoformat()}.csv'
    return s.send(
        200, o.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8",
        hdr=[("Content-Disposition", f'attachment; filename="{fn}"'), ("Cache-Control", "no-store")],
    )

def blocked_write(s):
    return s.send(
        403,
        "This payments tracker is read-only. Change records in Scoutbook, then re-run the import.",
        "text/plain; charset=utf-8",
    ) or True


def _fmt_range(P, start_d, end_d):
    a, b = start_d.isoformat(), end_d.isoformat()
    if a == b:
        return P.fdate(a)
    return P.fdate(a) + " \u2013 " + P.fdate(b)

def _ev_person_rows(P, B, people):
    rows = []
    for p in people:
        if p.get("due_e4", 0) <= 0 and p.get("st") in (EMDASH, None, ""):
            continue
        href = _person_href(B, p)
        nm = P.dname(p["name"], p["kind"] if p["kind"] in ("scout", "adult") else "adult")
        kind = _kind_label(p["kind"])
        flags = []
        if p.get("overdue"):
            flags.append('<span class="payst p-unpaid">Overdue</span>')
        elif p.get("due_soon"):
            flags.append('<span class="payst p-tbd">Due soon</span>')
        st = p.get("st") or EMDASH
        hist = []
        for t in p.get("txs") or []:
            amt = t.get("amount_e4") or 0
            cls = "pos" if amt > 0 else ("neg" if amt < 0 else "")
            hist.append(
                f'<li><span>{esc((t.get("log_date") or "")[:10])} \u00b7 '
                f'<b class="{cls}">{esc(S.money_e4(amt))}</b> {esc(t.get("payment_type") or "")}'
                f'{(" " + DOT + " " + esc(t["description"])) if t.get("description") else ""}'
                f'<small> \u00b7 Log {esc(t.get("payment_log_id") or "")}</small></span></li>'
            )
        more = ""
        if hist:
            more = (f'<details class=pmore><summary>Scoutbook history ({len(hist)})</summary>'
                    f'<ul class=hist>{"".join(hist)}</ul></details>')
        rows.append(
            f'<div class=prow data-st="{esc((st if st!="Owed" else "unpaid").lower())}">'
            f'<div class=pwho><b><a href="{href}">{esc(nm)}</a></b>'
            f'<small>{esc(kind)}{(" " + DOT + " " + esc(p["family"]) + " family") if p.get("family") else ""}</small></div>'
            f'<div class=pnum><span><small>Charged</small>{esc(S.money_e4(p["due_e4"]))}</span>'
            f'<span><small>Paid / credited</small>{esc(S.money_e4(p["paid_e4"]))}</span>'
            f'<span><small>Left</small>{esc(S.money_e4(p.get("owed_e4") or 0))}</span></div>'
            f'<div class=pst><span class="payst {_st_class("Unpaid" if st=="Owed" else st)}">{esc(st)}</span> {"".join(flags)}</div>'
            f'{more}</div>'
        )
    if not rows:
        return '<p class=help>No one has a Scoutbook charge on this item yet.</p>'
    return f'<div class=plist>{"".join(rows)}</div>'

def _ev_card(P, B, ev, kind="event"):
    if kind == "event":
        title = ev["title"]
        dates = _fmt_range(P, ev["start_date"], ev["end_date"])
        loc = ev.get("location") or ""
        slug = ev.get("uid") or ""
    else:
        title = ev["label"]
        dates = ""
        if ev.get("first_date"):
            if ev.get("last_date") and ev["last_date"] != ev["first_date"]:
                dates = P.fdate(ev["first_date"]) + " \u2013 " + P.fdate(ev["last_date"])
            else:
                dates = P.fdate(ev["first_date"])
        loc = ""
        slug = ""
    review = ""
    if ev.get("needs_review"):
        cands = ev.get("candidate_titles") or []
        review = ('<span class="payst p-tbd">Needs review</span>'
                  + (f'<small> Equally near: {esc(", ".join(cands))}</small>' if cands else ""))
    if ev.get("not_yet_charged"):
        status = '<div class=evnone>Not yet charged in Scoutbook</div>'
        counts = ""
        outstanding = ""
        amt = ""
    else:
        status = ""
        overdue = ev.get("n_overdue") or 0
        owed = ev.get("n_owed") or 0
        counts = (
            f'<span data-l="Charged">{ev["n_charged"]}</span>'
            f'<span data-l="Paid or credited">{ev["n_paid"]}</span>'
            f'<span data-l="Partial">{ev["n_partial"]}</span>'
            f'<span data-l="Owed / overdue">{owed} / {overdue}</span>'
        )
        outstanding = f'<span data-l="Total outstanding">{esc(S.money_e4(ev.get("outstanding_e4") or 0))}</span>'
        amt = f'<span data-l="Charge per person">{esc(ev.get("amount_label") or EMDASH)}</span>'
    drill = _ev_person_rows(P, B, ev.get("people") or [])
    summary = "Who was charged" if ev.get("n_charged") else "People"
    return (
        f'<article class=ev>'
        f'<div class="evcols evbody">'
        f'<div class=evtitle data-l="Event"><b>{esc(title)}</b>'
        f'<small>{esc(dates)}{(" " + DOT + " " + esc(loc)) if loc else ""}</small></div>'
        f'{amt}{counts}{outstanding}</div>'
        f'{status}{review}'
        f'<details class=evdrill><summary>{summary}</summary>{drill}</details>'
        f'</article>'
    )

def _dues_strip(P, B, view):
    current = view.get("dues") or []
    past = view.get("dues_past") or []
    if not current and not past and not view.get("deadlines"):
        return ""

    def one(d):
        if d.get("not_yet_charged") or d.get("expected"):
            return (
                '<div class=duesitem>'
                f'<div><b>{esc(d["label"])}</b><small>Current recharter cycle</small></div>'
                '<div class=evnone>Not yet charged in Scoutbook</div></div>'
            )
        overdue = d.get("n_overdue") or 0
        flag = ""
        if overdue:
            flag = f'<span class="payst p-unpaid">{overdue} overdue</span>'
        elif d.get("due_soon_event"):
            flag = f'<span class="payst p-tbd">{d["n_due_soon"]} due soon</span>'
        dates = P.fdate(d["first_date"]) if d.get("first_date") else ""
        extra = (" " + DOT + " " + esc(d["amount_label"]) + " / person") if d.get("amount_label") else ""
        return (
            '<div class=duesitem>'
            f'<div><b>{esc(d["label"])}</b><small>Charged {esc(dates) if dates else EMDASH}{extra}</small></div>'
            f'<div class=pnum><span><small>Charged</small>{d["n_charged"]}</span>'
            f'<span><small>Paid</small>{d["n_paid"]}</span>'
            f'<span><small>Owed</small>{d["n_owed"]}</span>'
            f'<span><small>Outstanding</small>{esc(S.money_e4(d.get("outstanding_e4") or 0))}</span></div>'
            f'{flag}'
            f'<details class=evdrill><summary>Who was charged</summary>'
            f'{_ev_person_rows(P, B, d.get("people") or [])}</details>'
            f'</div>'
        )

    items = "".join(one(d) for d in current)
    past_box = _past_years_box("".join(one(d) for d in past), len(past))
    dead = ""
    if view.get("deadlines"):
        lis = "".join(
            f'<li>{esc(ev["title"])} \u2014 {_fmt_range(P, ev["start_date"], ev["end_date"])}</li>'
            for ev in view["deadlines"]
        )
        dead = f'<p class=help>Calendar due dates (not event cards):</p><ul>{lis}</ul>'
    rec = view.get("recharter_year") or S.current_recharter_year()
    return (
        '<section class=duesstrip><h3>Dues &amp; orders</h3>'
        '<p class=help>Dues, recharter, registration and similar orders for the current cycle '
        f'(Recharter {esc(rec)}) stay here, not in the event cards. Older years are under Past years '
        'and are not in these counts. Overdue uses the same rule as events: the due date has passed '
        "(or the charge is in force) and the person's overall Scoutbook account balance is negative.</p>"
        f'{items}{past_box}{dead}</section>'
    )

def pg_events(P, s, u, q=None):
    import pay_events as E
    B = A.G["BASE"]
    with A.db() as c:
        S.ensure_schema(c)
        view = E.build_events_view(c, P.today())
    head_cols = (
        '<div class="evcols evhdr" aria-hidden=true>'
        '<span>Event</span><span>Charge per person</span><span>Charged</span>'
        '<span>Paid or credited</span><span>Partial</span><span>Owed / overdue</span>'
        '<span>Total outstanding</span></div>'
    )
    def section(title, evs, empty):
        if not evs:
            return f'<section class=evsec><h3>{esc(title)}</h3><div class=empty2><p>{esc(empty)}</p></div></section>'
        cards = "".join(_ev_card(P, B, ev) for ev in evs)
        return f'<section class=evsec><h3>{esc(title)} ({len(evs)})</h3>{head_cols}{cards}</section>'
    upcoming = section(
        "Upcoming", view["upcoming"],
        "No paid events on the troop calendar in the next 90 days.",
    )
    recent = section(
        "Recent", view["recent"],
        "No paid events ended in the last 60 days.",
    )
    unmatched = ""
    if view["unmatched"]:
        cards = "".join(_ev_card(P, B, g, kind="group") for g in view["unmatched"])
        unmatched = (
            '<section class=evsec><h3>Charged but not on calendar '
            f'({len(view["unmatched"])})</h3>'
            '<p class=help>These Scoutbook charges look like event fees but did not uniquely match '
            "a current troop-calendar event. They stay here until they are pinned or the calendar "
            "covers them \u2014 they are not attached to a later, similarly named outing.</p>"
            f'{cards}</section>'
        )
    hint = (
        '<div class=rohint><b>Charged does not mean unpaid.</b> A Charge in Scoutbook is what was billed. '
        'A person is \u201cpaid\u201d only when a Payment or Credit is linked or labeled to that event. '
        'Many payments are generic (for example \u201cZelle \u2026\u201d) and will not auto-clear an event. '
        'Someone is overdue only after the event has started (or a related due date has passed) '
        '<em>and</em> their overall Scoutbook account balance is negative. '
        'These pages are read-only \u2014 change a charge in Scoutbook and re-run the import.</div>'
    )
    src = (
        f'<p class=help>Calendar dates come from the {esc(view["calendar_source_label"])} '
        "Meetings, PLC, court of honor, service projects and fundraising (including popcorn) are not paid-event cards. "
        "A campout, lock-in or summer camp appears here from the troop calendar even before a charge is logged, "
        'marked \u201cNot yet charged in Scoutbook.\u201d</p>'
    )
    body = (
        f'<p class=lead style="margin:0 0 10px">Upcoming paid events on the troop calendar (next 90 days) '
        f'and recent ones (last 60 days), with Scoutbook charges matched when a fee has been logged.</p>'
        f'{hint}{src}{upcoming}{recent}{unmatched}{_dues_strip(P, B, view)}'
    )
    return P.page(s, u, "Upcoming & recent events", "events", body, "/leaders/payments")
def route_get(P, s, u, path, q):
    if path in ("/leaders/payments", "/leaders/payments/"):
        # 2026-11-11 (Unit Leader): Scoutbook accounts is the default view. Old default-URL links that carry
        # charge filters (?f= / ?q=) still open the Charges view, now at /leaders/payments/charges.
        if q.get("f") or q.get("q"):
            return A.redirect(s, "/leaders/payments/charges?" + urllib.parse.urlencode({k: v[0] for k, v in q.items()})) or True
        return pg_accounts(P, s, u, q) or True
    if path == "/leaders/payments/charges":
        return pg_charges(P, s, u, q) or True
    if path == "/leaders/payments/people":
        return pg_families(P, s, u, q) or True
    if path == "/leaders/payments/accounts":
        return pg_accounts(P, s, u, q) or True
    if path == "/leaders/payments/accounts/person":
        return pg_person(P, s, u, q) or True
    if path == "/leaders/payments/log":
        return pg_activity(P, s, u) or True
    if path == "/leaders/payments/events":
        return pg_events(P, s, u, q) or True
    if path == "/leaders/payments/export.csv":
        return export_events(P, s, u, q) or True
    if path == "/leaders/payments/new":
        return A.redirect(s, "/leaders/payments") or True
    m = re.fullmatch(r"/leaders/payments/charge/([A-Za-z0-9-]{1,80})", path)
    if m:
        slug = m.group(1)
        if slug.isdigit():
            return A.redirect(s, "/leaders/payments/charges") or True
        return pg_event(P, s, u, slug.lower(), q) or True
    return False
