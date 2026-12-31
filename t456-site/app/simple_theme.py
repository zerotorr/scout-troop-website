"""Troop 456 'simple' theme (2026-11-11): solid light backgrounds, clear hierarchy, larger type,
progressive disclosure. Loaded last so it overrides the older glass/photo styling.
Kill switch: env T456_CLASSIC=1 brings the previous look back without a revert."""
import os
ON = os.environ.get("T456_CLASSIC") != "1"
SANS = 'system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif'
CSS = """
html,body{background:#f6f3ea!important;color:#1f2937}
.bgph{display:none!important}
.frame{border:0!important;border-top:6px solid #ffd200!important;padding:0 18px 0!important;min-height:auto!important;background:transparent!important}
.wrap{max-width:1060px!important}
header{background:#c8102e!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border:0!important;border-radius:0 0 14px 14px!important;box-shadow:none!important;padding:10px 20px!important;gap:16px!important}
header h1{color:#fff!important;-webkit-text-stroke:0!important;text-shadow:none!important;font-size:clamp(24px,3.2vw,38px)!important;letter-spacing:.2px;white-space:normal!important}
header img{height:70px!important}header img.badge{height:74px!important}
.hdate{color:#ffe9a8!important;font-size:13px!important}
.wrap>nav{background:#fff!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border:1px solid #e7e0cc!important;border-radius:12px!important;box-shadow:none!important;padding:6px!important;gap:2px!important;margin:12px 0!important;justify-content:center}
nav a{flex:0 1 auto!important;background:transparent!important;color:#7a0000!important;box-shadow:none!important;border-radius:8px!important;padding:9px 13px!important;font:600 15.5px/1.2 %(s)s!important;text-decoration:none}
nav a .ic{display:none}nav a:hover{background:#fdf3d4!important}
nav a.cur{background:#c8102e!important;color:#fff!important}
main{background:#fff!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border:1px solid #e7e0cc!important;border-radius:14px!important;box-shadow:none!important;padding:30px 40px!important;font-size:18px!important;line-height:1.65!important;color:#1f2937}
main h2{color:#a0001c;border-bottom:2px solid #f2e7c6;padding-bottom:4px;margin-top:28px}main h2:first-child{margin-top:4px}
main p,main li{max-width:72ch}
.card{background:#fffdf7!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border:1px solid #efe5c8!important;border-top:4px solid #c8102e!important;box-shadow:none!important}
.cards{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))!important}
.divider{display:none!important}
.herophoto,.hero{border:0!important;border-radius:12px!important}
.sbanner{background:#fff6d6!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border:1px solid #f0d98a!important;box-shadow:none!important;border-radius:10px!important}
.gallery img{border:0!important;border-radius:8px!important}
details.alb{border:1px solid #efe5c8;border-radius:10px;margin:10px 0;background:#fffdf7}
details.alb>summary{cursor:pointer;padding:12px 16px;font-weight:700;color:#7a0000;list-style:none}
details.alb>summary::-webkit-details-marker{display:none}details.alb>summary::before{content:"\\25B8  ";color:#c8102e}details.alb[open]>summary::before{content:"\\25BE  "}
details.alb>summary small{color:#6b7280;font-weight:400;margin-left:6px}
details.alb .gallery{padding:0 12px 12px}
.bcard{background:#fffdf7!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border:1px solid #efe5c8!important;box-shadow:none!important}
table td,table th{border-color:#ece6d6!important}table th{background:#fdf3d4!important}
footer{background:transparent!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;color:#6b5a3a!important;padding:18px 10px 26px!important;font-size:14px!important;border-radius:0!important}
footer details{max-width:900px;margin:0 auto 10px}footer details>summary{cursor:pointer;color:#7a0000;font-weight:600;font-size:15px}
footer .creed{margin-top:10px!important}footer .creed h4{color:#7a0000}footer .oath{color:#4b3f2a}
.t456sw{display:inline-block;margin-left:10px;padding:3px 10px;border-radius:999px;background:#fff;color:#a0001c!important;font:600 13px %(s)s;text-decoration:none;border:1px solid #f0d98a;vertical-align:middle}
@media(max-width:768px){
 .frame{padding:0 8px!important}header{border-radius:0 0 10px 10px!important;padding:8px 12px!important}header img{height:48px!important}header img.badge{height:50px!important}
 .wrap>nav{flex-direction:row!important;flex-wrap:nowrap!important;overflow-x:auto;justify-content:flex-start;-webkit-overflow-scrolling:touch}
 nav a{white-space:nowrap;padding:10px 12px!important;font-size:15px!important;border-radius:8px!important}
 main{padding:16px 16px!important;font-size:17px!important;border-radius:12px!important}
}
""" % {"s": SANS}
# Adult Leader Portal: light, solid, no photo/underlay; loaded at the end of the portal body.
LP_CSS = """
body.lp,html:has(body.lp){background:#f4f5f7!important}
body.lp .frame{border-top-color:#c8102e!important}
body.lp .lpu,body.lp #critters{display:none!important}
body.lp main{color:#1f2937!important;font:16px/1.6 %(s)s!important}
body.lp footer{display:none!important}
.lphead{background:#fff!important;border:1px solid #e5e7eb!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;color:#374151!important;font:14px %(s)s!important}
.lpbadge{background:#c8102e!important;color:#fff!important;box-shadow:none!important;font-family:%(s)s!important}
.lphead .who{color:#4b5563!important}.lphead .who b{color:#111827!important}.lphead a{color:#a0001c!important;font-weight:600}
.lpgrid{grid-template-columns:230px minmax(0,1fr)!important;gap:20px!important}
.lpside{background:#fff!important;border:1px solid #e5e7eb!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;padding:8px!important}
.lpside details{border-bottom:1px solid #f1f2f4}.lpside details:last-of-type{border-bottom:0}
.lpside summary{cursor:pointer;list-style:none;padding:9px 10px;font:700 12px %(s)s;letter-spacing:.06em;text-transform:uppercase;color:#6b7280}
.lpside summary::-webkit-details-marker{display:none}.lpside summary::after{content:"+";float:right;color:#9ca3af}.lpside details[open]>summary::after{content:"\\2212"}
.lpside h6{color:#6b7280!important;font-family:%(s)s!important}
.lpside a,.lpside button{color:#1f2937!important;font:500 14.5px %(s)s!important}
.lpside a:hover{background:#f3f4f6!important;border-color:transparent!important}
.lpside a.on{background:#fdecef!important;border-color:#f5c2cb!important;color:#a0001c!important;box-shadow:none!important;font-weight:700!important}
.lpside button{color:#6b7280!important;font-size:12.5px!important}
.lpmain h2{color:#111827!important;text-shadow:none!important;font:700 26px %(s)s!important;margin:2px 0 12px!important;border:0!important}
.lpmain h3{font:700 16px %(s)s!important;letter-spacing:0!important;text-transform:none!important;color:#a0001c!important;margin:4px 0 10px!important}
.lpmain p,.lpmain>p,.lpmain>.meta,.lpmain>h3,.lpmain>div>p.meta{color:#374151!important;background:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;text-shadow:none!important}
.lpmain>p,.lpmain>.meta{padding:0!important}
.lpmain a{color:#a0001c}
.lpmain .box,.lpmain .lcardl,.lpmain details.box,.lpmain .note,.lpmain .upl,.lpmain .faq details,.lpmain .card,.lpmain .tile,.lpmain .xt,.lpmain .pm{background:#fff!important;color:#1f2937!important;border:1px solid #e5e7eb!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;border-radius:12px!important}
.lpmain .kpi{background:#fff!important;border:1px solid #e5e7eb!important;border-top:4px solid var(--k,#3b82f6)!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
.lpmain .kpi b{color:#111827!important;font-family:%(s)s!important}.lpmain .kpi span{color:#4b5563!important;letter-spacing:.03em!important}.lpmain .kpi small{color:#6b7280!important}
.lpmain .kpi::after,.lpmain .kpi .ki{display:none!important}
.lpmain summary{color:#a0001c!important}.lpmain .box summary b{color:#a0001c!important}
.lpmain table,.lpmain table.lt{color:#1f2937!important;border:1px solid #e5e7eb!important;font-size:14.5px!important;background:#fff!important}
.lpmain table th,.lpmain table.lt th{background:#f9fafb!important;color:#374151!important;font:700 12.5px %(s)s!important;letter-spacing:.02em!important;text-transform:none!important;border-bottom:1px solid #e5e7eb!important}
.lpmain table td{border-bottom:1px solid #f0f1f3!important;color:#1f2937!important}
.lpmain table tr:hover td{background:#fafafa!important}
.lpmain .tt td:first-child,.lpmain .tt th:first-child{background:#f9fafb!important}
.lpmain input,.lpmain select,.lpmain textarea{background:#fff!important;color:#111827!important;border:1px solid #d1d5db!important;font:15px %(s)s!important}
.lpmain input:focus,.lpmain select:focus,.lpmain textarea:focus{box-shadow:0 0 0 2px rgba(200,16,46,.25)!important}
.lpmain button,.lpmain .f button{background:#c8102e!important;color:#fff!important;border:0!important;box-shadow:none!important;font:600 14px %(s)s!important}
.lpmain label{color:#374151!important}.lpmain .meta,.lpmain small,.lpmain .empty,.lpmain .asof{color:#6b7280!important}
.lpmain .warn{background:#fffbeb!important;border:1px solid #fde68a!important;border-left:5px solid #f59e0b!important;color:#78350f!important}
.lpmain .err{background:#fef2f2!important;border:1px solid #fecaca!important;border-left:5px solid #ef4444!important;color:#991b1b!important}
.lpmain .qlinks a{background:#fff!important;border:1px solid #e5e7eb!important;color:#111827!important;box-shadow:none!important}.lpmain .qlinks a:hover{border-color:#c8102e!important}.lpmain .qlinks a small{color:#6b7280!important}
.lpmain .subt a{background:#fff!important;color:#374151!important;border:1px solid #d1d5db!important;text-shadow:none!important}.lpmain .subt a.on{background:#a0001c!important;color:#fff!important;border-color:#a0001c!important}
.lpmain .s-current{background:#ecfdf5!important;color:#065f46!important;border-color:#6ee7b7!important}.lpmain .s-expiring{background:#fffbeb!important;color:#92400e!important;border-color:#fcd34d!important}
.lpmain .s-expired{background:#fef2f2!important;color:#991b1b!important;border-color:#fca5a5!important}.lpmain .s-missing,.lpmain .s-na{background:#f3f4f6!important;color:#374151!important;border-color:#d1d5db!important}
.lpmain .rd.ok{background:#ecfdf5!important;color:#065f46!important}.lpmain .rd.no{background:#f3f4f6!important;color:#4b5563!important}
.lpmain .bar i{box-shadow:none!important}
.lpmain .cal td{background:#fff!important}.lpmain .cal td.t{outline:2px solid #c8102e!important}
.lpmain .dl li{border-bottom:1px solid #f0f1f3!important}
.lpmain .ac{color:#1d4ed8!important;background:#eff6ff!important;border-color:#bfdbfe!important}
.lpmain .csvb,.csvb{color:#a0001c!important;background:#fff!important;border:1px solid #d1d5db!important}
.lpmain .pm h4{color:#a0001c!important}
.bpq{background:#fffbea!important;border-left-color:#e0b000!important}.bpq blockquote{color:#374151!important}.bpq figcaption a{color:#8a6d00!important}
.lcardl.bp{border-color:#f0d98a!important;box-shadow:none!important}.lcardl.bp h3{color:#7a5b00!important}
.lpfoot{background:transparent!important;border:0!important;color:#6b7280!important;font:italic 13px Georgia,serif!important;padding:6px 2px!important}.lpfoot a{color:#8a6d00!important}
.lpmain .tmpban{background:#fef2f2!important;color:#991b1b!important;border-color:#fca5a5!important}.lpmain .tmpban a{color:#a0001c!important}
details.lpmore{margin:16px 0}details.lpmore>summary{cursor:pointer;font-weight:700;color:#a0001c;padding:8px 0}
.lpmain .lgrid{gap:14px!important}

/* payment tracker (payments.py / payments_sb.py) light versions */
.pay{color:#1f2937!important}
.pay .paynote,.pay .lead,.pay>.help,.pay>h3,.pay .tools>.help{background:transparent!important;color:#374151!important;text-shadow:none!important}
.pay .paynote{background:#fffbea!important}
.pay .sc,.pay .pbox,.pay .empty2,.pay a.cc,.pay .prow,.pay .arow,.pay .ev,.pay .duesstrip,.pay details.pastyrs,.pay table.sbtx,.pay .sbbadge,.pay .stick,.pay .fam>header,.pay .mcard,.lpmain .xt{background:#fff!important;color:#1f2937!important;border-top-color:#e5e7eb!important;border-right-color:#e5e7eb!important;border-bottom-color:#e5e7eb!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
.pay .sbbadge,.pay .duesstrip{border-left-color:#e0b000!important}
.pay .empty2{border:1px dashed #d1d5db!important}.pay .empty2 p{color:#4b5563!important}
.pay .sc span,.lpmain .xt span{color:#4b5563!important}
.pay b,.pay h4,.pay h5,.pay .sc b,.pay .pwho b,.pay .pnum span,.pay .abal,.pay .evtitle b,.pay .evbody>span,.pay .duesitem b,.pay .stick b.bg,.pay .cc h4,.pay .mcard h5,.pay .fsec h4,.pay .fam h3,.lpmain .xt b,.pay .evtitle,.pay .ev{color:#111827!important}
.pay details.pbox>summary,.pay .go,.pay .pwho a,.pay .evnone,.pay .evhdr,.pay .pick h6,.pay table.lt td code,.pay details.pmore>summary,.pay .evdrill>summary,.pay .evsec h3,.pay .duesstrip h3,.pay .sbbadge a,.pay .evbody>span::before,.pay .evtitle::before,.pay table.sbtx th{color:#8a5a00!important}
.pay details.pbox.dz>summary{color:#991b1b!important}.pay details.pastyrs>summary{color:#374151!important}
.pay .chip,.pay .sbbadge .pill{background:#fff7d6!important;color:#7a4b00!important;border-color:#f0d98a!important}
.pay .unq{background:#fffbeb!important;color:#78350f!important}.pay .unq h4,.pay details.unq>summary,.pay .unq th,.pay .unq p{color:#92400e!important}
.pay .rohint,.pay .warnbox{background:#eff6ff!important;color:#1e3a8a!important}
.pay .revbox{background:#fff7ed!important;color:#7c2d12!important}.pay .revbox h4{color:#9a3412!important}
.pay .errbox{background:#fef2f2!important;color:#991b1b!important}
.pay .tog a,.pay .fch a,.lpmain nav.paynav a{background:#fff!important;color:#374151!important;border:1px solid #d1d5db!important}
.pay .tog a.on,.pay .fch a.on,.lpmain nav.paynav a.on{background:#a0001c!important;color:#fff!important;border-color:#a0001c!important}
.lpmain .pay .pb.gh{background:#fff!important;color:#7a4b00!important;border:1px solid #e0b000!important}.lpmain .pay .pb.dg{background:#fef2f2!important;color:#991b1b!important;border:1px solid #fca5a5!important}
.pay table.sbtx th{background:#f9fafb!important}.pay table.sbtx .neg{color:#b91c1c!important}
.pay .ff label,.pay .pick label{color:#374151!important}
.na li{color:#1f2937!important}
.lpmain .fchips a.fchip{color:#374151!important;background:#fff!important}.lpmain .fchips a.fchip.on{background:#a0001c!important;color:#fff!important}
.lpmain .apptabs a.on,.lpmain .rs button.on{color:#fff!important}
/* mobile app chrome */
body.lp .mtop{background:#fff!important;border-top:3px solid #c8102e!important;box-shadow:0 1px 0 #e5e7eb!important}
body.lp .mtop h1{color:#111827!important}body.lp .mtop h1::after{color:#fff!important;background:#c8102e!important}
body.lp .mtabs{background:#fff!important;border-top:1px solid #e5e7eb!important}
body.lp .mtabs a,body.lp .mtabs summary{color:#6b7280!important}body.lp .mtabs a.on,body.lp .mtabs summary.on{color:#a0001c!important;text-shadow:none!important}
body.lp .mmenu{background:#fff!important;border:1px solid #e5e7eb!important}body.lp .mmenu a{color:#1f2937!important}
@media(max-width:700px){.lpmain .box,.lpmain .lcardl,.lpmain .kpi{background:#fff!important}.lpmain table.mc tr{background:#fff!important;border:1px solid #e5e7eb!important}.lpmain table.mc td::before{color:#6b7280!important;font-family:%(s)s!important}}
""" % {"s": SANS}
# App start-page "Switch" link: only shown once the iOS app start page has stored a choice.
# appended to simple_theme.py
# ---- 2026-11-11 pass 3 (Unit Leader): more colour & contrast. Palette from the troop logo:
# red #c8102e / dark red #8a0f22 / gold #f2c230 / charcoal #24262b / warm tint #efe7d8. Text #1b1b1f (AA on white/tint).
COLOR_CSS = """
html,body{background:#efe7d8!important;color:#1b1b1f}
main{border:1px solid #d9cdb6!important;box-shadow:0 2px 6px rgba(60,40,10,.10)!important;color:#1b1b1f!important}
.wrap>nav{border:1px solid #d9cdb6!important;box-shadow:0 1px 3px rgba(60,40,10,.10)!important}
header{border-bottom:4px solid #f2c230!important}
main h2{color:#8a0f22!important;border-bottom:3px solid #f2c230!important}
main button,main .f button,main input[type=submit]{background:#c8102e!important;color:#fff!important;border:0!important}
main button:hover{background:#8a0f22!important}
main label{color:#1b1b1f!important}
@media(max-width:768px){body.mauth main>style+h2,body.mauth main>h2{color:#8a0f22!important;text-shadow:none!important}
 body.mauth main p,body.mauth main label,body.mapp main>p,body.mapp main>small{color:#1b1b1f!important;text-shadow:none!important}
 body.mapp main>p a:not(.tab):not(.sbtn){color:#a0001c!important}body.mauth main{background:#fff!important}}
"""
LP_COLOR = """
body.lp,html:has(body.lp){background:#efe7d8!important}
body.lp main,.lpmain{color:#1b1b1f!important}
.lphead{background:#fff!important;border:1px solid #d9cdb6!important;border-bottom:3px solid #f2c230!important;box-shadow:0 1px 3px rgba(60,40,10,.10)!important;color:#1b1b1f!important}
.lphead .who{color:#3a3a40!important}.lphead a{color:#a0001c!important}
/* sidebar: solid charcoal, white text, gold active */
.lpside{background:#24262b!important;border:0!important;box-shadow:0 2px 6px rgba(0,0,0,.18)!important;padding:10px 8px!important;border-radius:12px!important}
.lpside details{border-bottom:1px solid #3a3d44!important}
.lpside summary{color:#f2c230!important}.lpside summary::after{color:#f2c230!important}
.lpside a,.lpside button{color:#fff!important;border:1px solid transparent!important}
.lpside a:hover{background:#3a3d44!important;color:#fff!important}
.lpside a.on{background:#f2c230!important;color:#1b1b1f!important;border-color:#f2c230!important;font-weight:800!important}
.lpside button{color:#d6d6da!important}
/* page title */
.lpmain h2{color:#1b1b1f!important;padding-bottom:6px!important;border-bottom:4px solid #c8102e!important;display:inline-block}
.lpmain>p,.lpmain p{color:#2a2a30!important}
/* cards: white on tint, real borders + shadow */
.lpmain .box,.lpmain .lcardl,.lpmain details.box,.lpmain .note,.lpmain .upl,.lpmain .faq details,.lpmain .card,.lpmain .tile,.lpmain .xt,.lpmain .pm{border:1px solid #d9cdb6!important;box-shadow:0 2px 6px rgba(60,40,10,.10)!important;overflow:hidden}
/* section headings inside a card become coloured bands; the first one spans the card top */
.lpmain .box>h3,.lpmain .lcardl>h3,.lpmain .card>h3{background:#c8102e!important;color:#fff!important;padding:8px 14px!important;border-radius:8px!important;margin:14px 0 10px!important;font:700 16px %(s)s!important}
.lpmain .box>h3:first-child,.lpmain .lcardl>h3:first-child,.lpmain .card>h3:first-child{margin:-14px -16px 12px!important;border-radius:0!important}
.lpmain .box>h3 a,.lpmain .lcardl>h3 a{color:#fff!important;text-decoration:underline}
.lpmain>h3,.lpmain>div>h3:not(.box h3){color:#1b1b1f!important;border-left:6px solid #f2c230!important;padding:2px 0 2px 10px!important}
.lcardl.bp>h3{background:#f2c230!important;color:#1b1b1f!important}
/* KPIs: gold band, red number */
.lpmain .kpi{border:1px solid #d9cdb6!important;border-top:6px solid #f2c230!important;box-shadow:0 2px 6px rgba(60,40,10,.10)!important}
.lpmain .kpi b{color:#a0001c!important}.lpmain .kpi span{color:#1b1b1f!important;font-weight:700!important}
/* tables */
.lpmain table,.lpmain table.lt{border:1px solid #d9cdb6!important}
.lpmain table th,.lpmain table.lt th{background:#24262b!important;color:#fff!important}
.lpmain table td{border-bottom:1px solid #ece4d4!important}
.lpmain table tr:nth-child(even) td{background:#faf7f0!important}
/* buttons */
.lpmain button,.lpmain .f button{background:#c8102e!important;color:#fff!important}.lpmain button:hover{background:#8a0f22!important}
.lpmain .csvb,.csvb{background:#fff!important;color:#8a0f22!important;border:2px solid #c8102e!important;font-weight:700!important}
.lpmain .qlinks a{border:1px solid #d9cdb6!important;border-left:6px solid #c8102e!important;box-shadow:0 1px 3px rgba(60,40,10,.10)!important}
/* collapsibles */
.lpmain details>summary{color:#8a0f22!important;font-weight:700}
details.lpmore{background:#fff;border:1px solid #d9cdb6;border-radius:10px;padding:2px 14px}
.lpmain .subt a.on,.pay .tog a.on,.pay .fch a.on,.lpmain nav.paynav a.on,.lpmain .fchips a.fchip.on{background:#24262b!important;border-color:#24262b!important;color:#f2c230!important}
.lpfoot{color:#4a4a50!important}
.lpside details.fin{background:#3a2f12!important;border:1px solid #f2c230!important;border-radius:8px;margin:6px 0}
.lpside details.fin>summary{color:#f2c230!important}
/* Payments > Scoutbook accounts: rows are obviously clickable (2026-11-11, Unit Leader) */
.pay .ahint{margin:4px 0 8px!important;font-weight:700;color:#8a0f22!important}
.pay .arow{cursor:pointer;grid-template-columns:minmax(0,1.5fr) auto auto!important;gap:8px 16px!important;align-items:center;transition:background .12s}
.pay .arow b{color:#a0001c!important;text-decoration:none}
.pay .arow:hover,.pay .arow:focus-visible{background:#fff6d6!important;border-top-color:#f2c230!important;border-right-color:#f2c230!important;border-bottom-color:#f2c230!important;box-shadow:0 2px 8px rgba(60,40,10,.18)!important}
.pay .arow:hover b,.pay .arow:focus-visible b{text-decoration:underline}
.pay .atail{display:flex;flex-direction:column;align-items:flex-end;gap:4px;min-width:0}
.pay .ago{font:700 14px system-ui,-apple-system,"Segoe UI",sans-serif;color:#a0001c;white-space:nowrap}
@media(max-width:700px){.pay .arow{grid-template-columns:1fr auto!important}.pay .atail{align-items:flex-start}}
body.lp .mtop{border-top:3px solid #c8102e!important;border-bottom:3px solid #f2c230!important}
body.lp .mtabs{background:#24262b!important}body.lp .mtabs a,body.lp .mtabs summary{color:#e6e6ea!important}body.lp .mtabs a.on,body.lp .mtabs summary.on{color:#f2c230!important}
""" % {"s": SANS}
CSS = CSS + COLOR_CSS
LP_CSS = LP_CSS + LP_COLOR

# 2026-11-11 mobile: LP_CSS set .lpgrid to 230px 1fr with !important, which beat
# portal_ui's @media(max-width:900px){.lpgrid{grid-template-columns:1fr}}.
# When .lpside is display:none, the remaining .lpmain was placed in the 230px
# first column, squishing the whole leaders portal to the left on phones/tablets.
LP_CSS += """
@media(max-width:900px){
.lpgrid{grid-template-columns:minmax(0,1fr)!important;gap:12px!important;width:100%!important}
.lpside{display:none!important}
.lpmain{min-width:0;max-width:100%;width:100%}
}
"""

SWITCH_JS = """<script>(function(){try{if(!/(?:^|; )t456_app_choice=/.test(document.cookie))return;var a=document.createElement("a");a.className="t456sw";a.href="/scouts/?app=1&switch=1";a.textContent="\\u21C4 Switch";
var t=document.querySelector(".mtop")||document.querySelector(".lphead")||document.querySelector("header h1");if(t)t.appendChild(a)}catch(e){}})()</script>"""
NAVMAP = {"Home": "/", "About": "/about", "Meetings": "/meetings", "Calendar": "/calendar", "Join / Contact": "/join", "Library": "/library", "Adult Leaders": "/leaders", "Scribe's Corner": None}
# iOS app start page. Caddy serves this for example.org/scouts/?app=1 (the app's fixed entry URL)
# unless the URL carries go=scouts. Choice is remembered in localStorage + a cookie (1 year).
START_HTML = r"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Troop 456</title><meta name=robots content="noindex"><meta name=theme-color content="#c8102e"><link rel=icon type=image/png href="/favicon.png">
<script>(function(){var K="t456_app_choice",q=new URLSearchParams(location.search),v=q.get("v")||"";
var D={scouts:"/scouts/?app=1&go=scouts"+(v?"&v="+encodeURIComponent(v):""),leaders:"/leaders?app=1"};
window.T456GO=function(c){try{localStorage.setItem(K,c)}catch(e){}document.cookie=K+"="+c+"; Max-Age=31536000; Path=/; SameSite=Lax; Secure";location.replace(D[c])};
if(q.get("switch")!=="1"){var c=null;try{c=localStorage.getItem(K)}catch(e){}if(!c){var m=document.cookie.match(/(?:^|; )t456_app_choice=(\w+)/);c=m&&m[1]}
 if(D[c]){document.documentElement.className="go";location.replace(D[c])}}})()</script>
<style>html,body{margin:0;height:100%;background:#f6f3ea;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#1f2937}
html.go body{visibility:hidden}
.w{min-height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:28px 20px calc(28px + env(safe-area-inset-bottom));box-sizing:border-box;text-align:center}
img{width:120px;height:120px;border-radius:50%;background:#fff;box-shadow:0 0 0 4px #ffd200}
h1{font:700 30px Georgia,serif;color:#a0001c;margin:16px 0 4px}p{margin:0 0 26px;color:#4b5563;font-size:17px}
.b{display:block;width:100%;max-width:360px;box-sizing:border-box;margin:0 0 14px;padding:22px 18px;border-radius:16px;border:0;font:700 22px system-ui,-apple-system,sans-serif;cursor:pointer;text-decoration:none}
.b small{display:block;font:500 15px system-ui,sans-serif;margin-top:4px;opacity:.9}
.s{background:#c8102e;color:#fff}.l{background:#fff;color:#7a0000;border:2px solid #c8102e}
.n{font-size:14px;color:#6b7280;margin-top:10px;max-width:360px}</style></head>
<body><div class=w><img src="/troop-badge.png" alt="Troop 456 badge"><h1>Troop 456</h1><p>Who's using the app?</p>
<button class="b s" onclick="T456GO('scouts')">Scouts<small>Scout Portal: advancement, patrol, calendar</small></button>
<button class="b l" onclick="T456GO('leaders')">Leaders<small>Adult leader portal (leader sign-in)</small></button>
<div class=n>We'll remember your choice on this device. Use the "Switch" link at the top of either portal to change it.</div></div></body></html>"""

# Light-on-dark text colours used by older leader-portal modules (inline CSS + chart options) -> dark equivalents.
REMAP = [("#cfe3f5","#374151"),("#9fb3c8","#4b5563"),("#e8f1fa","#1f2937"),("#e2e8f0","#374151"),("#cfd8e3","#4b5563"),("#ffe680","#8a5a00"),("#7fe3ff","#a0001c"),("#bff3ff","#a0001c"),("#9be7ff","#a0001c"),("rgba(159,179,200,.15)","rgba(0,0,0,.08)")]
def remap(h):
    for a, b in REMAP: h = h.replace(a, b).replace(a.upper(), b)
    return h
