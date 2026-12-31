"""Treasurer mailbox (contact@example.com on Purelymail): setup guide shared by the leader-portal page and the PDF.
2026-11-16 (Unit Leader): leaders-only. Never put a password in here."""
WEBMAIL_URL = "https://purelymail.com/user/login"   # Purelymail "Webmail Login" page (nav 'Webmail' -> inbox.purelymail.com redirects here)
WEBMAIL_INBOX = "https://inbox.purelymail.com/"
ADDR = "contact@example.com"
PDF_NAME = "T456_Treasurer_Webmail_Setup.pdf"

def guide_body(base="", portal=True):
    """HTML fragment. portal=True adds the open-webmail / PDF buttons for the leader page."""
    btns = (f'<p class=tmbtns><a class="tmb tmgo" href="{WEBMAIL_URL}" target="_blank" rel="noopener">Open Treasurer Webmail &#8599;</a>'
            f'<a class=tmb href="{base}/leaders/treasurer-mail/{PDF_NAME}">&#128196; Download the PDF guide</a></p>') if portal else ""
    return f'''<div class=tmg>
<p class=tmlead>For <b>Sample Adult N</b>, Unit Treasurer. The troop treasurer mailbox is <b>{ADDR}</b>, hosted by Purelymail. You can read it in a web browser or add it to the iPhone Mail app.</p>
{btns}
<div class=tmkey><b>Your sign-in</b><br>Email / username: <b>{ADDR}</b> (always the full address)<br>Password: <b>provided separately by Unit Leader</b>. It is never sent by email or text.</div>

<h3>1. Read mail on the web</h3>
<ol>
<li>Go to <b>example.org/mail</b>. It takes you to the Purelymail <b>Webmail Login</b> page ({WEBMAIL_URL.replace("https://","")}).</li>
<li>Leaders can also use the leader portal: <b>Finance &rsaquo; Treasurer Webmail</b> (opens in a new tab).</li>
<li>Enter <b>{ADDR}</b> and the password, then tap <b>Login</b>.</li>
<li>Tip: bookmark the page. On iPhone, tap Share &rsaquo; <b>Add to Home Screen</b> for a one-tap icon.</li>
</ol>

<h3>2. Add it to the iPhone Mail app</h3>
<ol>
<li>Open <b>Settings &rsaquo; Apps &rsaquo; Mail &rsaquo; Mail Accounts &rsaquo; Add Account &rsaquo; Other &rsaquo; Add Mail Account</b>.<br><span class=tmnote>Older iOS (17 and earlier): <b>Settings &rsaquo; Mail &rsaquo; Accounts &rsaquo; Add Account &rsaquo; Other &rsaquo; Add Mail Account</b>.</span></li>
<li>Name: <b>Sample Adult N, Troop 456 Treasurer</b> &middot; Email: <b>{ADDR}</b> &middot; Password: (from Unit Leader) &middot; Description: <b>T456 Treasurer</b>. Tap <b>Next</b>.</li>
<li>Choose <b>IMAP</b> at the top, then fill in both servers:
<table class=tmt><tr><th></th><th>Incoming mail server</th><th>Outgoing mail server</th></tr>
<tr><td>Host name</td><td><b>imap.purelymail.com</b></td><td><b>smtp.purelymail.com</b></td></tr>
<tr><td>User name</td><td><b>{ADDR}</b></td><td><b>{ADDR}</b></td></tr>
<tr><td>Password</td><td>(from Unit Leader)</td><td>(from Unit Leader). <b>Required</b>, not optional</td></tr>
<tr><td>Port / security</td><td><b>993</b>, SSL on</td><td><b>465</b>, SSL on</td></tr></table></li>
<li>Tap <b>Next</b>, keep <b>Mail</b> switched on, then tap <b>Save</b>.</li>
<li>To check the ports later: <b>Settings &rsaquo; Apps &rsaquo; Mail &rsaquo; Mail Accounts &rsaquo; T456 Treasurer &rsaquo; Account</b>.
Under <b>Advanced</b>, set Use SSL on and Server Port <b>993</b>. Under <b>Outgoing Mail Server &rsaquo; smtp.purelymail.com</b>, set Use SSL on, Authentication <b>Password</b>, and Server Port <b>465</b>.</li>
</ol>
<p class=tmnote>Settings verified against Purelymail's technical setup page (Nov 16, 2026). If port 465 will not connect, Purelymail also accepts outgoing port <b>587</b> with STARTTLS (on iPhone, set port 587).</p>

<h3>3. Quick tips</h3>
<ul>
<li><b>Signature (iPhone):</b> Settings &rsaquo; Apps &rsaquo; Mail &rsaquo; <b>Signature</b> &rsaquo; <b>Per Account</b>. Under T456 Treasurer, type something like: <i>Sample Adult N, Treasurer, Troop 456 Example Community &middot; {ADDR}</i>.</li>
<li><b>Signature (webmail):</b> Settings &rsaquo; <b>Identities</b> &rsaquo; {ADDR} &rsaquo; Signature &rsaquo; Save.</li>
<li><b>Send as treasurer@ from the iPhone:</b> in a new message, tap the <b>Cc/Bcc, From</b> line, tap <b>From</b>, and choose <b>{ADDR}</b>. Replies to mail that came to the treasurer box use it automatically.</li>
<li><b>Make it the default:</b> Settings &rsaquo; Apps &rsaquo; Mail &rsaquo; <b>Default Account</b> &rsaquo; T456 Treasurer (only if most of your mail on this phone is troop mail).</li>
<li><b>Sign-in fails?</b> Use the full address as the user name and check the password with Unit Leader. If two-factor sign-in is ever turned on for this mailbox, the iPhone needs an <b>app password</b> from Unit Leader instead of the normal one.</li>
</ul>
<p class=tmfoot>Questions or a new password: ask Unit Member. Please never email or text the password.</p>
</div>'''

PORTAL_CSS="""
.tmg{max-width:880px;background:#fff;color:#1d1d1f;border:1px solid #e3d6b8;border-top:5px solid #c8102e;border-radius:12px;padding:16px 22px;box-shadow:0 2px 10px rgba(0,0,0,.08)}
.tmg *{color:inherit}
.tmg p,.tmg li,.tmg td,.tmg span,.tmg b,.tmg strong,.tmg em,.tmg i,.tmg div{color:#1d1d1f!important;background:transparent!important}
.tmg h3{margin:20px 0 6px;color:#a00d25!important;background:transparent!important;border-bottom:3px solid #ffd200;padding:0 0 3px;font-size:1.12em}
.tmg ol,.tmg ul{line-height:1.6;padding-left:24px;margin:6px 0;background:transparent!important}.tmg li{margin:4px 0}
.tmg .tmkey{background:#fff8dc!important;border:1px solid #f0d878;border-left:6px solid #ffd200;border-radius:8px;padding:9px 13px;margin:10px 0}
.tmg .tmkey *{background:transparent!important}
.tmg .tmnote,.tmg .tmnote *{font-size:.92em;color:#555!important}
.tmg .tmfoot,.tmg .tmfoot *{color:#7a0000!important;font-weight:700}
.tmg table.tmt{border-collapse:collapse;margin:8px 0;background:#fff!important}
.tmg .tmt th,.tmg .tmt td{border:1px solid #e0c9c9;padding:6px 10px;text-align:left}
.tmg .tmt th{background:#c8102e!important;color:#fff!important}.tmg .tmt tr:nth-child(even) td{background:#fdf3f3!important}
.tmg a{color:#a00d25!important}
.tmbtns{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0}
.tmbtns .tmb{display:inline-block;padding:9px 16px;border-radius:20px;background:#fff!important;color:#7a0000!important;text-decoration:none;border:2px solid #ffd200;font-weight:700}
.tmbtns .tmgo{background:#c8102e!important;color:#fff!important;border-color:#c8102e}
"""

PDF_CSS = """@page{size:Letter;margin:0.45in 0.55in 0.5in}*{box-sizing:border-box}
body{font-family:-apple-system,"Helvetica Neue",Arial,sans-serif;color:#1d1d1f;font-size:10.6pt;line-height:1.38;margin:0}
.ban{display:flex;align-items:center;justify-content:space-between;background:#c8102e;border-bottom:6px solid #ffd200;border-radius:10px;padding:10px 18px;color:#fff}
.ban img{height:62px}.ban .t{text-align:center}.ban h1{font-family:Georgia,serif;font-size:22pt;margin:0;color:#fff}.ban .s{color:#ffd200;font-weight:700;font-size:11pt;letter-spacing:.04em}
h2{color:#7a0000;font-size:15pt;margin:12px 0 2px}h3{color:#c8102e;font-size:12pt;margin:12px 0 4px;border-bottom:2px solid #ffd200;padding-bottom:2px}
ol,ul{margin:4px 0;padding-left:20px}li{margin:3px 0}
.tmkey{border:1px solid #e6c200;border-left:6px solid #ffd200;background:#fffbe8;border-radius:8px;padding:7px 11px;margin:8px 0}
.tmnote{color:#555;font-size:9.4pt}.tmfoot{margin-top:10px;font-weight:700;color:#7a0000}
table.tmt{border-collapse:collapse;margin:6px 0;width:100%;font-size:9.8pt}.tmt th,.tmt td{border:1px solid #d9b3b3;padding:4px 7px;text-align:left}.tmt th{background:#c8102e;color:#fff}.tmt tr:nth-child(even) td{background:#fff7f7}
.ft{position:fixed;bottom:0;left:0;right:0;font-size:8pt;color:#888;text-align:center}"""

def pdf_html(badge_uri, logo_uri, date_txt):
    return f'''<!doctype html><html><head><meta charset=utf-8><title>Troop 456 Treasurer Mailbox Setup</title><style>{PDF_CSS}</style></head><body>
<div class=ban><img src="{badge_uri}" alt=""><div class=t><h1>Troop 456, Example Community</h1><div class=s>TREASURER MAILBOX SETUP</div></div><img src="{logo_uri}" alt=""></div>
<h2>contact@example.com: web and iPhone setup</h2>
{guide_body(portal=False)}
<div class=ft>Troop 456 Example Community &middot; Leaders only &middot; {date_txt} &middot; No passwords are included in this guide.</div>
</body></html>'''
