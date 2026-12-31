"""Troop 456 Scout Portal — separate Streamlit app at example.org/scouts/ (adapted from the 789 scout portal).
Shared troop login (env SCOUT_PORTAL_USER / SCOUT_PORTAL_PASS), 30-day signed cookie."""
import os, json, hmac, hashlib, time, re, datetime as dt
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="Scout Portal · Troop 456", page_icon=str(Path(__file__).parent/"static"/"pwa"/"icon-192.png"), layout="wide")
# PWA icon (2026-11-01): unit logo for Add to Home Screen; assets via Streamlit static serving at /scouts/app/static/pwa/
components.html("""<script>(function(){var d=parent.document,h=d.head,P="/scouts/app/static/pwa/";
h.querySelectorAll('link[rel="apple-touch-icon"],link[rel="manifest"]').forEach(function(e){e.remove()});
function add(t,a){var e=d.createElement(t);for(var k in a)e.setAttribute(k,a[k]);h.appendChild(e)}
add("link",{rel:"manifest",href:P+"manifest.webmanifest"});add("link",{rel:"apple-touch-icon",sizes:"180x180",href:P+"apple-touch-icon-180.png"});
add("meta",{name:"apple-mobile-web-app-capable",content:"yes"});add("meta",{name:"mobile-web-app-capable",content:"yes"});
add("meta",{name:"apple-mobile-web-app-title",content:"T456 Scouts"});add("meta",{name:"theme-color",content:"#8c1d18"});})();</script>""", height=0)
C = Path(os.environ.get("SCOUT_CONTENT_DIR", "/content"))  # not CONTENT_DIR: shared .env points that at Pack 123
PUB = C / "site" / "public"
PLC = Path(os.environ.get("PLC_DIR", "/plc"))
USER = os.environ.get("SCOUT_PORTAL_USER", "")
PASS = os.environ.get("SCOUT_PORTAL_PASS", "")
SECRET = (os.environ.get("SCOUT_PORTAL_SECRET") or (PASS + "t456-scouts")).encode()
CK, DAYS = "t456_scout", 30

def _sig(exp): return hmac.new(SECRET, f"{USER}|{exp}".encode(), hashlib.sha256).hexdigest()
def _valid(tok):
    try:
        exp, s = tok.split(".", 1); return int(exp) > time.time() and hmac.compare_digest(s, _sig(exp))
    except Exception: return False
def _setcookie(val, age, name=None):
    components.html(f"<script>parent.document.cookie='{name or CK}={val}; Max-Age={age}; Path=/scouts; SameSite=Lax; Secure';</script>", height=0)
# Soft-remember "who am I" (not a login): cookie t456_scout_who = <b64 name>.<exp>.<hmac(who|name|exp)>
import base64 as _b64
WK = "t456_scout_who"
def _wsig(n, exp): return hmac.new(SECRET, f"who|{n}|{exp}".encode(), hashlib.sha256).hexdigest()
def _wmake(n):
    exp = str(int(time.time()) + DAYS * 86400)
    return f"{_b64.urlsafe_b64encode(n.encode()).decode().rstrip('=')}.{exp}.{_wsig(n, exp)}"
def _wread(tok):
    try:
        e, exp, sg = tok.split(".", 2); n = _b64.urlsafe_b64decode(e + "=" * (-len(e) % 4)).decode()
        return n if int(exp) > time.time() and hmac.compare_digest(sg, _wsig(n, exp)) else None
    except Exception: return None

# 2026-11-11 (Unit Leader): leader-portal credentials also open the Scout Portal. The leader portal checks them itself over the
# internal docker network (same PBKDF2 hashes, same 15-minute lockout counters); this app never reads the leader DB.
AUTH_URL = os.environ.get("T456_AUTH_URL", "http://t456-site:8121/internal/scout-auth")
AUTH_KEY = os.environ.get("T456_INTERNAL_KEY", "")
LK, NOSSO = "t456_scout_l", "t456_scout_nosso"
def _lauth(**kw):
    if not AUTH_KEY: return {"ok": False, "err": "off"}
    import urllib.request, urllib.parse
    try:
        rq = urllib.request.Request(AUTH_URL, data=urllib.parse.urlencode(kw).encode(), headers={"X-T456-Internal": AUTH_KEY})
        return json.loads(urllib.request.urlopen(rq, timeout=6).read().decode())
    except Exception: return {"ok": False, "err": "down"}
def _lsig(uid, exp): return hmac.new(SECRET, f"leader|{uid}|{exp}".encode(), hashlib.sha256).hexdigest()
def _lmake(uid):
    exp = str(int(time.time()) + DAYS * 86400); return f"{uid}.{exp}.{_lsig(uid, exp)}"
def _lread(tok):
    try:
        uid, exp, sg = tok.split(".", 2); return uid if int(exp) > time.time() and hmac.compare_digest(sg, _lsig(uid, exp)) else None
    except Exception: return None
def _cip():
    h = st.context.headers
    return ((h.get("Cf-Connecting-Ip") or (h.get("X-Forwarded-For") or "").split(",")[0]).strip() or "unknown")[:64]

st.markdown("""<style>
html,body,.stApp,[data-testid=stAppViewContainer],[data-testid=stMain],.main,.block-container,[data-testid=stMainBlockContainer]{width:100%!important;max-width:100vw!important;min-width:0!important;overflow-x:hidden}
:root{--g:#2f4a2a;--k:#c9a227}
.stApp{background:#f6f3ea}
[data-testid=stSidebar]{background:var(--g)} [data-testid=stSidebar] *{color:#fff!important}
.hdr{background:linear-gradient(90deg,#2f4a2a,#4b6b3c);color:#fff;padding:18px 22px;border-radius:14px;margin-bottom:14px;border-bottom:4px solid var(--k)}
.hdr h1{margin:0;font-size:1.6rem;color:#fff}.hdr p{margin:2px 0 0;opacity:.9}
.card{background:#fff;border-radius:12px;padding:14px 16px;border-left:5px solid var(--k);margin-bottom:10px}
@media(max-width:640px){.hdr h1{font-size:1.25rem}}
.tb-hero{--hh:clamp(200px,30vw,380px);position:relative;overflow:hidden;isolation:isolate;height:var(--hh);border-radius:16px;background:#0d2a1f;margin-bottom:16px;border-bottom:4px solid var(--k);box-shadow:0 6px 18px rgba(0,0,0,.18)}
.tb-scene{position:absolute;width:max(100%,calc(var(--hh)*2.6016));aspect-ratio:1280/492;height:auto;left:50%;top:50%;transform:translate(-50%,-56%);pointer-events:none;z-index:1}
.tb-scene img{position:absolute;display:block;height:auto}
.tb-scene img.tb-s-base{left:0;top:0;width:100%;height:100%;z-index:0}
.tb-s-orb{z-index:1;animation:tbfloat6 4.5s ease-in-out infinite;filter:drop-shadow(0 0 .6vw rgba(255,235,170,.45))}
.s-night .tb-s-orb{filter:drop-shadow(0 0 .7vw rgba(200,220,255,.5))}
.tb-s-mtn{z-index:2}
@keyframes tbfloat6{0%,100%{transform:translateY(0)}50%{transform:translateY(-.55vw)}}
.tb-scene.s-summer .tb-s-orb{left:58.594%;top:0.000%;width:25.000%}.tb-scene.s-summer .tb-s-mtn{left:47.656%;top:46.341%;width:46.875%}
.tb-scene.s-night .tb-s-orb{left:58.594%;top:2.400%;width:25.000%}.tb-scene.s-night .tb-s-mtn{left:47.656%;top:46.341%;width:46.875%}
.tb-scene.s-dawn .tb-s-orb{left:58.594%;top:4.000%;width:25.000%}.tb-scene.s-dawn .tb-s-mtn{left:47.656%;top:46.341%;width:46.875%}
.tb-scene.s-fall .tb-s-orb{left:59.141%;top:3.049%;width:25.000%}.tb-scene.s-fall .tb-s-mtn{left:48.203%;top:43.089%;width:46.875%}
.tb-scene.s-spring .tb-s-orb{left:59.375%;top:3.455%;width:25.000%}.tb-scene.s-spring .tb-s-mtn{left:48.438%;top:45.528%;width:46.875%}
.tb-scene.s-winter .tb-s-orb{left:59.375%;top:3.659%;width:25.000%}.tb-scene.s-winter .tb-s-mtn{left:48.438%;top:45.935%;width:46.875%}
.block-container{padding-top:3.6rem!important}
.stApp,.stApp p,.stApp label,.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp li,.stApp small,[data-testid=stMetricValue] *,[data-testid=stExpander] *,[data-testid=stCaptionContainer] *,[data-testid=stWidgetLabel] *,[data-testid=stCheckbox] *{color:#1f2d1b}
.stApp input{background:#fff!important;color:#1f2d1b!important}
[data-baseweb=input]{background:#fff!important;border:1px solid #b8ad8c!important}
[data-testid=stSidebar] *{color:#fff!important}
.card{color:#1f2d1b}[data-testid=stExpander] details{background:#fff}[data-testid=stExpander] summary{background:#fbf7ea!important;border-left:5px solid var(--k);border-radius:10px}[data-testid=stExpander] summary,[data-testid=stExpander] summary *{color:#1f2d1b!important;font-weight:700}

[data-testid=stSidebar],[data-testid=stSidebarCollapsedControl],[data-testid=stSidebarCollapseButton],[data-testid=stExpandSidebarButton]{display:none!important}
header[data-testid=stHeader]{background:transparent}
.block-container{max-width:1200px}
[data-testid=stButtonGroup]{flex-wrap:wrap;gap:6px}
[data-testid=stButtonGroup] button{background:#fff!important;border:1px solid #c9bf9c!important;border-radius:999px!important;padding:6px 14px!important;font-weight:600}
[data-testid=stButtonGroup] button[kind$=Active],[data-testid=stButtonGroup] button[aria-checked=true]{background:#2f4a2a!important;border-color:#2f4a2a!important}
[data-testid=stButtonGroup] button[kind$=Active] *,[data-testid=stButtonGroup] button[aria-checked=true] *{color:#fff!important}
[data-testid=stBaseButton-secondary]{background:#7a2e1f!important;border:0!important;border-radius:999px!important}
[data-testid=stBaseButton-secondary] *{color:#fff!important}
[data-testid=stToolbar],[data-testid=stDecoration]{display:none!important}
[data-baseweb=select]>div{background:#fff!important}[data-baseweb=select] *{color:#1f2d1b!important}
.sp-body-ph{margin:0 0 8px;background:#fff;padding:6px;border-radius:10px;box-shadow:0 2px 8px rgba(0,0,0,.12)}.sp-body-ph img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:6px;display:block}.sp-body-ph figcaption{font-size:.8rem;color:#4b5a44;padding-top:4px;text-align:center}
.sp-sub{font-size:.85rem;margin:-6px 0 10px}.sp-sub a{color:#2f4a2a}
@media(max-width:700px){[data-testid=stButtonGroup] button{padding:4px 10px!important;font-size:.85rem}}
.tb-title{position:absolute;left:3%;top:8%;z-index:5;color:#fff;text-shadow:0 2px 8px rgba(0,0,0,.65);line-height:1.15}
.tb-title .tt1{font:700 clamp(1.3rem,3.2vw,2.4rem) Georgia,serif}
.tb-title .tt2{font-weight:600;font-size:clamp(.9rem,1.7vw,1.3rem);color:#f3df9a}
.tb-title .tt3{font-size:clamp(.7rem,1.1vw,.9rem);opacity:.92;max-width:44ch}
.sp-pics{position:absolute;left:3%;bottom:7%;z-index:4;display:flex;gap:1.2%;width:46%}
.sp-ph{margin:0;flex:1;background:#fbf7ea;padding:4px 4px 10px;border-radius:3px;box-shadow:0 4px 12px rgba(0,0,0,.45);transform:rotate(-3deg)}
.sp-ph1{transform:rotate(2deg) translateY(-6%)}.sp-ph2{transform:rotate(-1.5deg)}
.sp-ph img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:2px}
@media(max-width:700px){.tb-hero{--hh:clamp(200px,58vw,300px)}.sp-pics{width:62%;bottom:5%}.sp-ph2{display:none}.tb-title .tt3{display:none}}
@media(prefers-reduced-motion:reduce){.tb-s-orb{animation:none}}

:root{--g:#8c1d18;--k:#f2c230;--r:#8c1d18;--rd:#5a0f0b}
.stApp{background:radial-gradient(1100px 520px at 0% -5%,rgba(242,194,48,.35),transparent 60%),radial-gradient(900px 600px at 105% 0%,rgba(140,29,24,.22),transparent 60%),radial-gradient(800px 500px at 50% 115%,rgba(140,29,24,.14),transparent 60%),repeating-linear-gradient(135deg,rgba(140,29,24,.04) 0 2px,transparent 2px 22px),linear-gradient(180deg,#fdf6e3,#f3e6c8)!important;background-attachment:fixed!important}
.stApp h2,.stApp h3{font-family:Georgia,serif;color:#5a0f0b!important;border-bottom:2px solid rgba(242,194,48,.7);padding-bottom:4px}
.card{border-left:6px solid var(--r)!important;border-radius:14px;box-shadow:0 3px 14px rgba(90,15,11,.10);transition:transform .15s,box-shadow .15s;background:linear-gradient(180deg,#fff,#fffaf0)}
.card:hover{transform:translateY(-2px);box-shadow:0 8px 20px rgba(90,15,11,.16)}
[data-testid=stExpander] details{box-shadow:0 3px 14px rgba(90,15,11,.10);border-radius:12px;border:1px solid #ecdcb5}
[data-testid=stExpander] summary{border-left:6px solid var(--r)!important}
[data-testid=stMetric]{background:#fff;border-radius:14px;padding:10px 14px;border-top:4px solid var(--k);box-shadow:0 3px 14px rgba(90,15,11,.10)}
[data-testid=stMetricValue] *{color:#8c1d18!important;font-family:Georgia,serif}
[data-testid=stButtonGroup]{background:rgba(255,255,255,.7);backdrop-filter:blur(4px);padding:8px;border-radius:999px;box-shadow:0 2px 10px rgba(90,15,11,.12);border:1px solid #ecdcb5}
[data-testid=stButtonGroup] button{border:1px solid #e3cf98!important}
[data-testid=stButtonGroup] button:hover{border-color:#8c1d18!important}
[data-testid=stButtonGroup] button[kind$=Active],[data-testid=stButtonGroup] button[aria-checked=true]{background:linear-gradient(180deg,#a8261f,#7a140f)!important;border-color:#7a140f!important;box-shadow:0 2px 8px rgba(122,20,15,.4)}
[data-testid=stBaseButton-primary],[data-testid=stFormSubmitButton] button{background:linear-gradient(180deg,#a8261f,#7a140f)!important;border:0!important;border-radius:999px!important;color:#fff!important}
[data-testid=stFormSubmitButton] button *{color:#fff!important}
[data-testid=stForm]{background:#fff;border-radius:16px;border:1px solid #ecdcb5;border-top:5px solid var(--k);box-shadow:0 6px 20px rgba(90,15,11,.12);max-width:520px}
.sp-sub a,.stApp a{color:#8c1d18}
.t1-hero{position:relative;overflow:hidden;isolation:isolate;min-height:clamp(190px,24vw,280px);border-radius:20px;margin-bottom:16px;border:2px solid rgba(242,194,48,.8);border-bottom:6px solid var(--k);box-shadow:0 10px 28px rgba(60,10,5,.3);background:linear-gradient(180deg,#2b1a4a 0%,#b8452a 42%,#f29a3c 70%,#7a1712 100%)}
.t1-hero.s-winter{background:linear-gradient(180deg,#1d2b55,#4c6f9c 55%,#b9d3ee)}
.t1-hero.s-spring{background:linear-gradient(180deg,#7fb6e8,#ffd9a8 60%,#e9806b)}
.t1-hero.s-summer{background:linear-gradient(180deg,#4aa3e0,#ffe28a 62%,#f0913a)}
.t1-scene{position:absolute;inset:0;width:100%;height:100%;z-index:0}
.t1-stars{fill:#fff;opacity:.7;animation:t1tw 3s ease-in-out infinite alternate}.s-summer .t1-stars,.s-spring .t1-stars{display:none}
.t1-sun{fill:#fff1b8;animation:t1f 6s ease-in-out infinite}.t1-glow{animation:t1p 4s ease-in-out infinite}
.t1-cloud{fill:#fff;opacity:.35;animation:t1d 40s linear infinite}
.t1-m0{fill:#8a3a2a;opacity:.7}.t1-m1{fill:#6b1a14;opacity:.9}.s-winter .t1-m0{fill:#e3ebf6}.s-summer .t1-m0,.s-spring .t1-m0{fill:#6f8f6a}.t1-snow{fill:#fbe9d0;opacity:.55}.t1-m2{fill:#3d0d0a}.t1-trees{fill:#1c0504}
.s-winter .t1-m1{fill:#c9d6ea}.s-winter .t1-m2{fill:#5f7699}.s-winter .t1-trees{fill:#16233a}.s-winter .t1-snow{fill:#fff}
.s-summer .t1-m1,.s-spring .t1-m1{fill:#3f6b3a}.s-summer .t1-m2,.s-spring .t1-m2{fill:#2a4a28}.s-summer .t1-trees,.s-spring .t1-trees{fill:#142812}
.t1-tent{fill:#f2c230}.t1-door{fill:#5a1410}
.t1-fire{fill:#ffb02e;transform-origin:985px 294px;animation:t1fl .7s ease-in-out infinite alternate}.t1-fire .f2{fill:#ffe46b}.t1-fglow{fill:rgba(255,170,40,.35)}
[data-testid=stTabs] [role=tablist]{gap:10px;flex-wrap:wrap;border-bottom:0!important;padding:4px 0 10px}
[data-testid=stTabs] [data-baseweb=tab-highlight],[data-testid=stTabs] [data-baseweb=tab-border]{display:none!important}
[data-testid=stTabs] button[role=tab]{background:linear-gradient(180deg,#fffaf0,#f3e6c8)!important;border:2px solid #d9c28a!important;border-radius:999px!important;padding:10px 20px!important;height:auto!important;box-shadow:0 2px 6px rgba(90,15,11,.15);transition:transform .12s,box-shadow .12s;cursor:pointer}
[data-testid=stTabs] button[role=tab] p{color:#5a0f0b!important;font-weight:700!important;font-size:1rem!important;margin:0}
[data-testid=stTabs] button[role=tab]:hover{border-color:#8c1d18!important;transform:translateY(-1px);box-shadow:0 4px 10px rgba(90,15,11,.22)}
[data-testid=stTabs] button[role=tab][aria-selected=true]{background:linear-gradient(180deg,#a8261f,#7a140f)!important;border-color:#f2c230!important;box-shadow:0 4px 12px rgba(122,20,15,.45)}
[data-testid=stTabs] button[role=tab][aria-selected=true] p{color:#fff!important}
@media(max-width:700px){[data-testid=stTabs] [role=tablist]{gap:6px}[data-testid=stTabs] button[role=tab]{flex:1 1 100%;justify-content:center;padding:12px 14px!important}}
@keyframes t1f{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
@keyframes t1p{0%,100%{opacity:.8}50%{opacity:1}}
@keyframes t1tw{from{opacity:.35}to{opacity:.85}}
@keyframes t1d{from{transform:translateX(-300px)}to{transform:translateX(1300px)}}
@keyframes t1fl{from{transform:scale(.9,.85)}to{transform:scale(1.05,1.12)}}
.t1-fleur{position:absolute;right:-20px;top:-40px;font-size:220px;line-height:1;color:rgba(242,194,48,.12);z-index:1;pointer-events:none}
.t1-inner{position:relative;z-index:2;display:flex;gap:20px;align-items:center;padding:24px 28px;max-width:820px}
.t1-badge{width:clamp(84px,11vw,136px);height:auto;flex:none;filter:drop-shadow(0 6px 14px rgba(0,0,0,.55));font-size:72px;animation:t1f 7s ease-in-out infinite}
.t1-plate{background:linear-gradient(135deg,rgba(60,8,6,.78),rgba(122,20,15,.55));backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);padding:12px 18px;border-radius:14px;border-left:5px solid var(--k);box-shadow:0 6px 18px rgba(0,0,0,.3)}
.stApp .t1-hero h1{margin:0;color:#fff!important;font:700 clamp(1.5rem,3.6vw,2.6rem) Georgia,serif;text-shadow:0 2px 10px rgba(0,0,0,.6);padding:0;border:0}
.stApp .t1-hero p{margin:3px 0 0;color:#fbe9b4!important}
.stApp .t1-k{color:var(--k)!important;font-weight:800;letter-spacing:.18em;font-size:.76rem}
@media(max-width:640px){.t1-inner{padding:14px;gap:10px}.t1-fleur{font-size:140px}}
@media(prefers-reduced-motion:reduce){.t1-sun,.t1-fire,.t1-cloud,.t1-badge,.t1-stars,.t1-glow{animation:none}}

/* v3 polish */
.block-container,[data-testid=stMainBlockContainer]{max-width:1100px!important;width:100%!important;padding-left:1.5rem!important;padding-right:1.5rem!important;margin:0 auto!important}
.gp h5{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap}.mbip{display:grid;gap:.55rem}.mbi{display:flex;gap:.6rem;align-items:center}.mbch i{display:inline-block;min-width:1.3rem;text-align:center;font-style:normal;font-size:.72rem;background:#e3ecf7;color:#1f3d63;border-radius:8px;padding:0 .3rem;margin:.1rem .15rem 0 0}.ring{flex:0 0 auto;width:52px;height:52px;border-radius:50%;display:inline-grid;place-items:center}.ring b{width:40px;height:40px;border-radius:50%;background:#fff;display:grid;place-items:center;font-size:.8rem;color:#1f2d1b}@media(max-width:600px){.ring{width:44px;height:44px}.ring b{width:33px;height:33px;font-size:.72rem}}
.stApp p,.stApp li,.stApp label{font-size:1.05rem}
[data-testid=stCaptionContainer],[data-testid=stCaptionContainer] *{color:#4a3a2a!important;font-size:.98rem!important}
.stApp small{color:#5a4632!important;font-size:.92rem}
.t1-fleur{display:none}
.t1-cloud{opacity:.18}
.t1-inner{max-width:none;padding:28px 34px;gap:26px}
.t1-badge{border-radius:50%;padding:6px;background:radial-gradient(circle,rgba(255,244,200,.55),rgba(255,244,200,0) 70%);box-shadow:0 0 0 3px rgba(242,194,48,.85),0 0 28px rgba(242,194,48,.55);filter:drop-shadow(0 6px 14px rgba(0,0,0,.5))}
.t1-plate{background:linear-gradient(90deg,rgba(40,6,4,.72),rgba(90,15,11,.35) 80%,transparent);border-radius:12px;border-left:4px solid var(--k);box-shadow:none;padding:14px 24px 14px 20px}
.stApp .t1-hero h1{font-size:clamp(1.9rem,4.4vw,3.2rem)}
.stApp .t1-hero p{font-size:clamp(.95rem,1.4vw,1.15rem);color:#fff3cf!important;text-shadow:0 1px 6px rgba(0,0,0,.7)}
.stApp .t1-k{font-size:.85rem;text-shadow:0 1px 4px rgba(0,0,0,.7)}
[data-testid=stForm]{max-width:480px;margin:8px auto 0!important;padding:22px 26px!important}
[data-testid=stFormSubmitButton] button{padding:.6rem 1.6rem!important;font-size:1.08rem!important;font-weight:700!important;width:100%}
.sp-center{text-align:center}
.ev{display:flex;gap:16px;align-items:center}
.ev-d{flex:none;width:62px;text-align:center;border-radius:12px;background:linear-gradient(180deg,#a8261f,#7a140f);color:#fff!important;padding:6px 0;box-shadow:0 2px 8px rgba(122,20,15,.35)}
.ev-d b,.ev-d span{display:block;color:#fff!important;line-height:1.1}.ev-d span{font-size:.72rem;letter-spacing:.12em;color:#f9dd8a!important}.ev-d b{font:700 1.5rem Georgia,serif}
.ev-t{font-weight:700;font-size:1.06rem}.ev-m{color:#5a4632;font-size:.93rem}
.chips{display:flex;flex-wrap:wrap;gap:10px}
.chip{background:#fff;border:1px solid #ecdcb5;border-left:5px solid var(--r);border-radius:12px;padding:8px 14px;box-shadow:0 2px 8px rgba(90,15,11,.08)}
.chip i{display:block;font-style:normal;font-size:.75rem;letter-spacing:.1em;text-transform:uppercase;color:#8c1d18;font-weight:700}
.note{background:#fff8e6;border:1px solid #ecdcb5;border-left:6px solid var(--k);border-radius:12px;padding:14px 18px;color:#5a0f0b}
/* v4: nav, events, gaps, mobile */
[data-testid=stElementContainer]:has([data-testid=stButtonGroup]),[data-testid=stElementContainer]:has([data-testid=stButtonGroup])>div,.stButtonGroup,div:has(>[data-testid=stButtonGroup]){width:100%!important;max-width:100%!important}
[data-testid=stButtonGroup]>div{flex:1 1 auto}
[data-testid=stButtonGroup]{width:100%;border-radius:22px!important;justify-content:center}
[data-testid=stButtonGroup]>div,[data-testid=stButtonGroup] [role=radiogroup]{width:100%;display:flex;flex-wrap:wrap;gap:6px;justify-content:center}
[data-testid=stButtonGroup] button{flex:1 1 auto}
.sp-sub{font-size:1rem!important;margin:2px 0 14px!important}.sp-sub a{font-weight:700;text-decoration:none;background:#fff;border:1px solid #ecdcb5;border-radius:999px;padding:5px 14px;display:inline-block;box-shadow:0 2px 6px rgba(90,15,11,.08)}
.ev-b{flex:1;min-width:0}.ev-r{flex:none;margin-left:auto;text-align:right}
.ev-cd{display:inline-block;background:#fff4cf;border:1px solid #f2c230;color:#5a0f0b!important;border-radius:999px;padding:3px 12px;font-size:.85rem;font-weight:700;white-space:nowrap}
.ev-cd.soon{background:linear-gradient(180deg,#a8261f,#7a140f);border-color:#7a140f;color:#fff!important}
.ev-tag{display:inline-block;font-size:.72rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#8c1d18;margin-right:6px}
.gp{margin:6px 0 12px}.gp h5{margin:4px 0 6px;font:700 1rem Georgia,serif;color:#5a0f0b}
.gp-bar{height:8px;border-radius:99px;background:#f1e4c3;overflow:hidden;margin:2px 0 8px}.gp-bar i{display:block;height:100%;background:linear-gradient(90deg,#a8261f,#f2c230)}
.gp ul{margin:0 0 6px;padding-left:0;list-style:none}.gp li{font-size:.95rem!important;padding:3px 0;border-bottom:1px dashed #ecdcb5}
.gp li b{display:inline-block;min-width:2.6em;color:#8c1d18}
.gp .lab{font-size:.78rem;font-weight:800;letter-spacing:.08em;text-transform:uppercase;margin:6px 0 2px}
.gp .lab.n{color:#8c1d18}.gp .lab.w{color:#8a6d1f}
.gp-done{background:#eef6e8;border-left:5px solid #4b7a3a;border-radius:10px;padding:8px 12px}
.rk{display:inline-block;background:#fff4cf;border:1px solid #f2c230;border-radius:999px;padding:1px 10px;font-size:.8rem;font-weight:700;color:#5a0f0b}
@media(max-width:700px){
 .block-container,[data-testid=stMainBlockContainer]{padding-left:.7rem!important;padding-right:.7rem!important;padding-top:2.6rem!important}
 .t1-hero{min-height:150px;border-radius:16px}
 .t1-inner{padding:14px 12px!important;gap:12px!important;align-items:center}
 .t1-badge{width:68px!important;height:68px!important;flex:none}
 .t1-plate{padding:8px 12px!important}
 .stApp .t1-hero h1{font-size:1.6rem!important}
 .stApp .t1-hero p{font-size:.82rem!important}.stApp .t1-k{font-size:.66rem!important;letter-spacing:.12em}
 [data-testid=stButtonGroup]{padding:6px!important;border-radius:16px!important}
 [data-testid=stButtonGroup] button{padding:5px 8px!important;font-size:.82rem!important}
 [data-testid=stHorizontalBlock]:has([data-testid=stMetric]){flex-direction:row!important;flex-wrap:nowrap!important;gap:6px!important}
 [data-testid=stHorizontalBlock]:has([data-testid=stMetric])>div{min-width:0!important;flex:1 1 0!important;width:auto!important}
 [data-testid=stMetric]{padding:6px 8px!important}[data-testid=stMetricLabel] *{font-size:.72rem!important;white-space:normal!important}[data-testid=stMetricValue] *{font-size:1.5rem!important}
 .ev{gap:10px}.ev-d{width:50px}.ev-d b{font-size:1.2rem}.ev-t{font-size:.98rem}
 .ev-r{display:none}.ev-cdm{display:inline-block!important;margin-top:3px}
 .chip{padding:6px 10px;flex:1 1 40%}
 .stApp h2,.stApp h3{font-size:1.3rem}
}
.ev-cdm{display:none}
/* v6: header/nav + details */
.st-key-navmob{display:none}
.st-key-toprow [data-testid=stHorizontalBlock]{flex-wrap:nowrap!important;align-items:center}
.st-key-toprow [data-testid=stHorizontalBlock]>div{min-width:0!important}
.st-key-toprow .sp-sub{margin:0!important}
details.more{margin:2px 0 6px}details.more>summary{cursor:pointer;font-size:.85rem;font-weight:700;color:#8c1d18;list-style:none}details.more>summary::-webkit-details-marker{display:none}
details.rq>summary{cursor:pointer;font-size:.9rem;padding:3px 0;border-bottom:1px dashed #ecdcb5}details.rq>summary b{color:#8c1d18}details.rq ul{padding-left:14px!important}
.ev-t .ev-cdm{margin:0 0 0 6px!important;vertical-align:middle}.ev-t .ev-cd{font-size:.72rem;padding:1px 8px}
@media(max-width:480px){
 .st-key-navd{display:none!important}.st-key-navmob{display:block!important}
 .st-key-toprow [data-testid=stHorizontalBlock]{flex-direction:row!important}
 .st-key-toprow [data-testid=stHorizontalBlock]>div{flex:1 1 0!important;width:auto!important}
 .st-key-toprow button{padding:2px 10px!important;min-height:32px!important;font-size:.8rem!important}
 .st-key-toprow .sp-sub a{padding:4px 10px;font-size:.82rem}
 .block-container,[data-testid=stMainBlockContainer]{padding-top:1.2rem!important}
 .t1-hero{min-height:96px!important;margin-bottom:8px!important}.t1-inner{padding:10px!important}.t1-badge{width:44px!important;height:44px!important}.stApp .t1-k{font-size:.58rem!important}.stApp .t1-hero h1{font-size:1.2rem!important}
 .hide-ph{display:none}
}
/* v5: mobile condensation */
.cnt{font-size:.9rem;color:#5a4632;margin:2px 0 8px}
@media(max-width:700px){
 .stApp p,.stApp li,.stApp label{font-size:.95rem}
 [data-testid=stCaptionContainer],[data-testid=stCaptionContainer] *{font-size:.85rem!important}
 .card{padding:9px 11px;margin-bottom:7px;border-radius:10px}.card:hover{transform:none}
 .ev-d{width:44px;padding:4px 0}.ev-d b{font-size:1.05rem}.ev-d span{font-size:.62rem}.ev-t{font-size:.92rem}.ev-m{font-size:.82rem}
 [data-testid=stExpander] summary{padding:.45rem .6rem!important}[data-testid=stExpander] summary *{font-size:.92rem!important}
 [data-testid=stExpanderDetails]{padding:.4rem .6rem .6rem!important}
 [data-testid=stVerticalBlock]{gap:.55rem!important}
 .stApp h2,.stApp h3{font-size:1.12rem!important;margin:.3rem 0 .2rem!important}.stApp h4,.stApp h5{font-size:1rem!important}
 .gp li{font-size:.86rem!important;padding:2px 0}.gp h5{font-size:.92rem}
 .chip{font-size:.85rem;padding:5px 8px}
 .t1-hero{min-height:118px!important}.t1-badge{width:52px!important;height:52px!important}.stApp .t1-hero h1{font-size:1.35rem!important}.stApp .t1-hero p{display:none}
 [data-testid=stHorizontalBlock]:has([data-testid=stSelectbox]),[data-testid=stHorizontalBlock]:has([data-testid=stTextInput]){flex-direction:row!important;flex-wrap:nowrap!important;gap:6px!important}
 [data-testid=stHorizontalBlock]:has([data-testid=stSelectbox])>div,[data-testid=stHorizontalBlock]:has([data-testid=stTextInput])>div{min-width:0!important;flex:1 1 0!important;width:auto!important}
 [data-testid=stWidgetLabel] *{font-size:.8rem!important}
 [data-testid=stDownloadButton] button{width:100%}
}
</style>""", unsafe_allow_html=True)
# 2026-11-11 simplify (v7): solid light background, compact header, bigger readable type. Kill switch: SCOUT_PORTAL_CLASSIC=1
SIMPLE = os.environ.get("SCOUT_PORTAL_CLASSIC") != "1"
if SIMPLE: st.markdown("""<style>
.stApp{background:#efe7d8!important}
.block-container,[data-testid=stMainBlockContainer]{max-width:980px!important;padding-top:1.6rem!important}
.stApp p,.stApp li,.stApp label{font-size:1.1rem!important;line-height:1.6}
.stApp h2,.stApp h3,.stApp h4{font-family:system-ui,-apple-system,"Segoe UI",sans-serif!important;color:#8a0f22!important;border-bottom:0!important}
.stApp h3{font-size:1.45rem!important}.stApp h4{font-size:1.2rem!important}
.t7-hdr{display:flex;align-items:center;gap:16px;background:#c8102e;border-radius:14px;padding:14px 20px;margin:0 0 12px;border-bottom:5px solid #f2c230;box-shadow:0 2px 6px rgba(60,40,10,.15)}
.t7-hdr img{width:64px;height:64px;border-radius:50%;background:#fff;padding:2px;flex:none}
.t7-hdr .k{color:#f2c230!important;font:800 .78rem system-ui,sans-serif;letter-spacing:.14em;text-transform:uppercase}
.stApp .t7-hdr h1{margin:0!important;padding:0!important;color:#fff!important;font:700 clamp(1.5rem,3vw,2.1rem) Georgia,serif!important}
.stApp .t7-hdr p{margin:2px 0 0!important;color:#fbe9b4!important;font-size:.95rem!important}
[data-testid=stButtonGroup]{background:#fff!important;backdrop-filter:none!important;box-shadow:none!important;border:1px solid #e7dcc0!important;border-radius:14px!important;padding:6px!important}
[data-testid=stButtonGroup] button{border:0!important;background:transparent!important;box-shadow:none!important;font-size:1rem!important;padding:8px 14px!important}
[data-testid=stButtonGroup] button[kind$=Active],[data-testid=stButtonGroup] button[aria-checked=true]{background:#f2c230!important;box-shadow:none!important}[data-testid=stButtonGroup] button[kind$=Active] *,[data-testid=stButtonGroup] button[aria-checked=true] *{color:#1b1b1f!important;font-weight:800!important}
.card,[data-testid=stExpander] details,[data-testid=stMetric],[data-testid=stForm]{box-shadow:none!important;background:#fff!important}
.card:hover{transform:none!important;box-shadow:none!important}
[data-testid=stMetric]{border:1px solid #ecdcb5!important;border-top:4px solid #f2c230!important}
[data-testid=stExpander] summary{background:#fff!important}
[data-testid=stTabs] button[role=tab]{box-shadow:none!important;background:#fff!important;border:1px solid #d9c28a!important}
[data-testid=stTabs] button[role=tab][aria-selected=true]{background:#c8102e!important;border-color:#c8102e!important}
.sp-sub a{box-shadow:none!important}
.t7-sw{font:600 .9rem system-ui,sans-serif;margin-left:10px}
.block-container,[data-testid=stMainBlockContainer]{max-width:1080px!important}
details.gpx{background:#fff;border:1px solid #ecdcb5;border-radius:12px;padding:6px 12px;margin:10px 0}
details.gpx>summary{cursor:pointer;list-style:none}details.gpx>summary::-webkit-details-marker{display:none}
details.gpx>summary h5{margin:2px 0!important}.gpn{font:600 .85rem system-ui,sans-serif;color:#8c1d18;margin-left:auto}
@media(max-width:700px){[data-testid=stTabs] [role=tablist]{flex-wrap:nowrap!important;gap:4px!important}[data-testid=stTabs] button[role=tab]{flex:1 1 0!important;padding:8px 4px!important}[data-testid=stTabs] button[role=tab] p{font-size:.85rem!important;white-space:normal!important;text-align:center}
 [data-testid=stMetricValue] *{font-size:1.25rem!important}}
@media(max-width:700px){.block-container,[data-testid=stMainBlockContainer]{padding-top:.8rem!important}
 .t7-hdr{padding:10px 12px;gap:10px;border-radius:12px}.t7-hdr img{width:44px;height:44px}.t7-hdr p{display:none}.stApp .t7-hdr h1{font-size:1.3rem!important}
 .stApp p,.stApp li,.stApp label{font-size:1.02rem!important}}
/* 2026-11-11 pass 3: colour + contrast (palette shared with the leader portal) */
[data-testid=stButtonGroup]{background:#24262b!important;border:0!important;box-shadow:0 2px 6px rgba(0,0,0,.18)!important}
[data-testid=stButtonGroup] button:not([aria-checked=true]):not([kind$=Active]) *{color:#fff!important}
.card,[data-testid=stExpander] details,[data-testid=stMetric],[data-testid=stForm],details.gpx,.gp,.mbi{border:1px solid #d9cdb6!important;box-shadow:0 2px 6px rgba(60,40,10,.10)!important}
.card{border-left:6px solid #c8102e!important}
[data-testid=stMetric]{border-top:6px solid #f2c230!important}[data-testid=stMetricValue] *{color:#a0001c!important}
.stApp h3{border-left:6px solid #f2c230!important;padding-left:10px!important}
.gp h5,details.gpx>summary h5{color:#8a0f22!important}
.stApp p,.stApp li{color:#1b1b1f}
.stApp [data-testid=stBaseButton-primary],.stApp button[kind=primary],.stApp [data-testid=stFormSubmitButton] button{background:#c8102e!important;border-color:#c8102e!important;color:#fff!important}
.stApp [data-testid=stBaseButton-primary] *,.stApp [data-testid=stFormSubmitButton] button *{color:#fff!important}
.t7-sw,.sp-sub a{color:#a0001c!important;font-weight:700}
</style>""", unsafe_allow_html=True)


def _logo():
    import base64
    for f in (Path(__file__).parent / "static" / "troop-badge.png", C / "static" / "troop-badge.png"):
        if f.exists(): return "data:image/png;base64," + base64.b64encode(f.read_bytes()).decode()
    return ""

def _season():
    m = dt.date.today().month
    return "winter" if m in (12, 1, 2) else "spring" if m in (3, 4, 5) else "summer" if m in (6, 7, 8) else "fall"

def banner(page, sub):
    t = "Scout Portal" if page == "Login" else page
    if SIMPLE:
        lg = _logo(); img = f'<img src="{lg}" alt="Troop 456 badge">' if lg else ""
        st.markdown(f'<div class="t7-hdr">{img}<div><div class="k">Troop 456 · Scout Portal</div><h1>{t}</h1><p>{sub}</p></div></div>', unsafe_allow_html=True); return
    se = _season(); lg = _logo()
    img = f'<img class="t1-badge" src="{lg}" alt="Troop 456 badge">' if lg else '<div class="t1-badge">⚜️</div>'
    trees = "".join(f'<path d="M{x} 300 l{14+x%9} -{48+x%37} l{14+x%9} {48+x%37}z"/>' for x in range(0, 1220, 38))
    stars = "".join(f'<circle cx="{(x*137)%1200}" cy="{(x*53)%120+8}" r="{1+x%2}"/>' for x in range(40))
    st.markdown(f"""<div class="t1-hero s-{se}">
<svg class="t1-scene" viewBox="0 0 1200 300" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
<defs><radialGradient id="t1g"><stop offset="0" stop-color="#fff4c2"/><stop offset=".55" stop-color="#ffd25a" stop-opacity=".55"/><stop offset="1" stop-color="#ffb300" stop-opacity="0"/></radialGradient></defs>
<g class="t1-stars">{stars}</g>
<circle cx="930" cy="95" r="120" fill="url(#t1g)" class="t1-glow"/><circle class="t1-sun" cx="930" cy="95" r="44"/>
<g class="t1-cloud"><ellipse cx="200" cy="60" rx="70" ry="16"/><ellipse cx="240" cy="50" rx="45" ry="16"/><ellipse cx="700" cy="40" rx="60" ry="12"/></g>
<path class="t1-m0" d="M0 300 L0 208 L10 207 L20 198 L30 198 L40 193 L50 174 L60 170 L70 179 L80 164 L90 154 L100 160 L110 149 L120 148 L130 142 L140 141 L150 133 L160 142 L170 145 L180 142 L190 153 L200 152 L210 150 L220 165 L230 164 L240 164 L250 168 L260 178 L270 172 L280 178 L290 179 L300 168 L310 167 L320 153 L330 155 L340 138 L350 139 L360 123 L370 103 L380 98 L390 94 L400 93 L410 81 L420 80 L430 80 L440 81 L450 85 L460 91 L470 94 L480 99 L490 114 L500 115 L510 127 L520 128 L530 133 L540 132 L550 130 L560 138 L570 140 L580 138 L590 134 L600 133 L610 130 L620 135 L630 128 L640 131 L650 129 L660 145 L670 144 L680 138 L690 154 L700 146 L710 154 L720 161 L730 172 L740 179 L750 169 L760 184 L770 177 L780 192 L790 192 L800 201 L810 205 L820 196 L830 209 L840 193 L850 189 L860 193 L870 181 L880 173 L890 164 L900 164 L910 147 L920 138 L930 142 L940 125 L950 125 L960 121 L970 106 L980 100 L990 99 L1000 105 L1010 100 L1020 105 L1030 104 L1040 113 L1050 114 L1060 120 L1070 125 L1080 127 L1090 135 L1100 148 L1110 142 L1120 140 L1130 141 L1140 150 L1150 147 L1160 142 L1170 154 L1180 157 L1190 153 L1200 165 L1200 300Z"/>
<path class="t1-snow" d="M370 103 L380 98 L390 94 L400 93 L410 81 L420 80 L430 80 L440 81 L450 85 L460 91 L470 94 L480 99 L480 110 L470 100 L460 110 L450 100 L440 110 L430 100 L420 110 L410 100 L400 110 L390 100 L380 110 L370 100Z M970 106 L980 100 L990 99 L1000 105 L1010 100 L1020 105 L1030 104 L1040 113 L1050 114 L1060 120 L1060 125 L1050 115 L1040 125 L1030 115 L1020 125 L1010 115 L1000 125 L990 115 L980 125 L970 115Z"/>
<path class="t1-m1" d="M0 300 L0 196 L10 192 L20 197 L30 185 L40 189 L50 188 L60 182 L70 191 L80 183 L90 189 L100 187 L110 188 L120 198 L130 203 L140 202 L150 207 L160 209 L170 217 L180 215 L190 213 L200 217 L210 209 L220 216 L230 202 L240 192 L250 184 L260 177 L270 175 L280 160 L290 159 L300 148 L310 139 L320 143 L330 133 L340 132 L350 140 L360 148 L370 156 L380 165 L390 177 L400 183 L410 188 L420 201 L430 205 L440 207 L450 210 L460 212 L470 214 L480 210 L490 204 L500 210 L510 197 L520 196 L530 198 L540 187 L550 189 L560 185 L570 193 L580 191 L590 192 L600 200 L610 195 L620 208 L630 212 L640 210 L650 216 L660 221 L670 223 L680 215 L690 214 L700 202 L710 205 L720 199 L730 197 L740 188 L750 172 L760 163 L770 156 L780 143 L790 136 L800 129 L810 128 L820 126 L830 135 L840 127 L850 135 L860 147 L870 158 L880 158 L890 173 L900 179 L910 193 L920 201 L930 206 L940 201 L950 207 L960 208 L970 218 L980 217 L990 204 L1000 205 L1010 204 L1020 196 L1030 194 L1040 194 L1050 184 L1060 176 L1070 187 L1080 181 L1090 182 L1100 187 L1110 183 L1120 183 L1130 188 L1140 187 L1150 182 L1160 197 L1170 201 L1180 206 L1190 208 L1200 210 L1200 300Z"/>
<path class="t1-m2" d="M0 300 L0 271 L15 267 L30 266 L45 256 L60 253 L75 250 L90 240 L105 235 L120 234 L135 228 L150 217 L165 218 L180 213 L195 217 L210 214 L225 211 L240 223 L255 224 L270 226 L285 229 L300 230 L315 234 L330 239 L345 240 L360 245 L375 244 L390 242 L405 248 L420 247 L435 246 L450 241 L465 244 L480 240 L495 239 L510 238 L525 238 L540 243 L555 243 L570 243 L585 243 L600 246 L615 245 L630 248 L645 245 L660 254 L675 251 L690 252 L705 246 L720 252 L735 246 L750 236 L765 237 L780 239 L795 232 L810 231 L825 227 L840 221 L855 225 L870 227 L885 224 L900 223 L915 227 L930 235 L945 238 L960 235 L975 240 L990 244 L1005 246 L1020 250 L1035 246 L1050 249 L1065 244 L1080 240 L1095 243 L1110 241 L1125 243 L1140 240 L1155 240 L1170 243 L1185 245 L1200 254 L1200 300Z"/>
<g class="t1-trees">{trees}</g>
<g class="t1-tent"><path d="M1040 296 L1100 226 L1160 296Z"/><path class="t1-door" d="M1090 296 L1100 262 L1110 296Z"/></g>
<g class="t1-fire"><ellipse class="t1-fglow" cx="985" cy="292" rx="40" ry="10"/><path d="M980 294 q12 -40 0 -56 q26 22 12 56z"/><path class="f2" d="M980 294 q-14 -26 2 -38 q2 16 12 38z"/></g>
</svg>
<div class="t1-fleur">⚜</div>
<div class="t1-inner">{img}<div class="t1-plate"><div class="t1-k">TROOP 456 · SCOUT PORTAL</div><h1>{t}</h1><p>{sub}</p></div></div>
</div>""", unsafe_allow_html=True)

tok = st.context.cookies.get(CK, "")
if st.session_state.pop("clrck", None): _setcookie("", 0); _setcookie("", 0, LK); _setcookie("1", 12 * 3600, NOSSO)
_L = None
if not st.session_state.get("ok") and not (_valid(tok) and not st.session_state.get("out")) and not st.session_state.get("out") and not st.context.cookies.get(NOSSO):
    _lu = _lread(st.context.cookies.get(LK, ""))  # remembered leader sign-in on this device
    if _lu: _L = _lauth(mode="uid", uid=_lu)
    if not (_L and _L.get("ok")) and st.context.cookies.get("t456s"): _L = _lauth(mode="sess", tok=st.context.cookies.get("t456s"))  # already signed in to the leader portal
    if _L and _L.get("ok"): st.session_state.ok = True; st.session_state.leader = _L
if st.session_state.get("ok") or (_valid(tok) and not st.session_state.get("out")):
    st.session_state.ok = True
else:
    banner("Login", "Sign in with the troop scout login.")
    if not PASS and not AUTH_KEY:
        st.error("Scout Portal login is not configured yet. Ask a leader."); st.stop()
    st.markdown("""<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1"><div data-v="20261101b" style="display:none">login-v20261101b</div><!-- login-v20261101b --><style>
html,body,.stApp,[data-testid=stAppViewContainer],[data-testid=stMain],.main,.block-container,[data-testid=stMainBlockContainer]{width:100%!important;max-width:100vw!important;min-width:0!important;overflow-x:hidden}
[data-testid=stSidebar],[data-testid=stSidebarCollapsedControl]{display:none!important}
.st-key-loginbox,.st-key-loginbox [data-testid=stForm]{width:100%!important;max-width:min(440px,100%)!important;min-width:0!important;margin-left:auto!important;margin-right:auto!important;box-sizing:border-box!important}
.st-key-loginbox input,.st-key-loginbox textarea,.st-key-loginbox [data-testid=stTextInput],.st-key-loginbox [data-baseweb=input]{width:100%!important;min-width:0!important;box-sizing:border-box!important}
.st-key-loginbox button,.st-key-loginbox button p,.st-key-loginbox button span{white-space:nowrap!important;word-break:normal!important;overflow-wrap:normal!important;letter-spacing:normal!important;writing-mode:horizontal-tb!important;transform:none!important;font-size:1rem!important}
.st-key-loginbox button{width:100%!important;min-width:0!important}
</style>""", unsafe_allow_html=True)
    _l = st.container(key="loginbox")
    with _l, st.form("login"):
        u = st.text_input("Username"); p = st.text_input("Password", type="password")
        keep = st.checkbox("Keep me signed in for 30 days", value=True)
        if st.form_submit_button("Enter Scout Portal", type="primary"):
            _lk = _lauth(mode="lock", username=u, ip=_cip())
            if _lk.get("locked"): st.error("Too many failed attempts. Please wait 15 minutes and try again.")
            elif PASS and hmac.compare_digest(u.strip(), USER) and hmac.compare_digest(p, PASS):
                st.session_state.ok = True; st.session_state.clrnosso = True
                if keep:
                    exp = str(int(time.time()) + DAYS * 86400); st.session_state.setck = f"{exp}.{_sig(exp)}"
                st.rerun()
            else:
                _r = _lauth(mode="pw", username=u, password=p, ip=_cip())  # fallback: leader-portal account
                if _r.get("ok"):
                    st.session_state.ok = True; st.session_state.leader = _r; st.session_state.clrnosso = True
                    if keep: st.session_state.setlk = _lmake(_r["uid"])
                    st.rerun()
                elif _r.get("err") == "locked": st.error("Too many failed attempts. Please wait 15 minutes and try again.")
                elif _r.get("err") == "must_change": st.error("Please finish setting your new password on the leader portal (example.org/leaders) first, then sign in here.")
                else: st.error("Wrong username or password.")
    st.markdown('<div class="sp-center" style="margin-top:.4rem">Adult leaders: sign in with your leader portal username and password.</div><div class="sp-center"><a href="https://example.org/">← Back to public site</a></div>', unsafe_allow_html=True); st.stop()

if st.session_state.get("setlk"): _setcookie(st.session_state.pop("setlk"), DAYS * 86400, LK)
if st.session_state.pop("clrnosso", None): _setcookie("", 0, NOSSO)

def load(n):
    try: return json.loads((C / "data" / n).read_text())
    except Exception: return {}

PAGES = ["My Advancement", "Home", "What to Teach", "Patrols", "Counselors", "Troop Calendar", "Meetings", "PLC Notes"]
LEADER = st.session_state.get("leader")
if st.session_state.get("nav") is None: st.session_state.nav = st.session_state.get("lastnav", "My Advancement" if (not LEADER or LEADER.get("kids")) else "Home")
page = st.session_state.nav; st.session_state.lastnav = page

banner(page, (f"Leader view (read-only) · {LEADER.get('display','')}" if LEADER else "For scouts and patrol leaders") + f" · advancement data as of {load('sessions.json').get('as_of','?')}")
def _navm(): st.session_state.nav = st.session_state.navm
st.session_state.navm = page
with st.container(key="navd"): st.segmented_control("Pages", PAGES, key="nav", label_visibility="collapsed")
with st.container(key="navmob"): st.selectbox("Page", PAGES, key="navm", on_change=_navm, label_visibility="collapsed")
with st.container(key="toprow"):
    nc = st.columns([4, 1], vertical_alignment="center")
    _sw = ' <a class="t7-sw" href="/scouts/?app=1&switch=1" target="_top">⇄ Switch to Leaders</a>' if st.context.cookies.get("t456_app_choice") else (' <a class="t7-sw" href="/leaders" target="_top">Leader portal →</a>' if LEADER else "")
    nc[0].markdown(f'<div class="sp-sub"><a href="https://example.org/">← Public site</a>{_sw}</div>', unsafe_allow_html=True)
    if nc[1].button("Sign out", icon=":material/logout:", use_container_width=True):
        st.session_state.clear(); st.session_state.out = True; st.session_state.clrck = True; st.rerun()


S = load("sessions.json").get("sessions", []); P = load("patrols.json"); M = load("mbc.json")
RK = load("ranks.json").get("ranks", {}); rk_ = lambda n: RK.get(n, "No rank yet")
import html as _h
GP = load("gaps.json"); GG = GP.get("gaps", {})
RQ_TOPIC = {
 "Scout": {"1":"Scout Spirit & the Scout Law","2":"Troop & patrol, Scout Spirit","3":"Patrol method","4":"Knots & rope care","5":"Pocketknife safety","6":"Child protection / youth safety","7":"Scoutmaster conference"},
 "Tenderfoot": {"1":"Camping & outdoor ethics","2":"Cooking","3":"Tools & knots","4":"First aid & nature","5":"Hiking & buddy system","6":"Fitness","7":"Citizenship & service"},
 "Second Class": {"1":"Camping & outdoor ethics","2":"Cooking & fire safety","3":"Navigation","5":"Aquatics","6":"First aid & safety","7":"Fitness & drug awareness","8":"Citizenship & money","9":"Personal safety"},
 "First Class": {"1":"Camping & outdoor ethics","2":"Cooking & meal planning","3":"Tools & lashings","4":"Navigation & orienteering","5":"Nature","6":"Aquatics","7":"First aid & safety","8":"Fitness","9":"Citizenship & service"},
}
def _rqt(rank, k): return _h.escape(RQ_TOPIC.get(rank, {}).get(k, "Requirement " + k))
def _grp(items, rank=''):
    li = lambda c, t: f"<li><b>{c}</b> {_h.escape(t)}</li>"
    if len(items) <= 8: return "<ul>" + "".join(li(c, t) for c, t in items) + "</ul>"
    gs = {}
    for c, t in items: gs.setdefault(re.match(r"\d+", c).group(0) if re.match(r"\d+", c) else c, []).append((c, t))
    o = "<ul>"
    for k, v in gs.items():
        if len(v) == 1: o += li(*v[0])
        else: o += f'<li style="list-style:none"><details class="rq"><summary><b>{k}</b> {_rqt(rank, k)} ({len(v)} parts)</summary><ul>' + "".join(li(c, t) for c, t in v) + "</ul></details></li>"
    return o + "</ul>"
def gaps_html(m):
    g = GG.get(m)
    if g is None: return '<div class="note">No Scoutbook advancement record found for this scout.</div>'
    if not g: return '<div class="gp-done">✅ No open rank requirements in Scoutbook.</div>'
    h = ""
    for i, r in enumerate(g):
        n, w, tot = len(r["need"]), len(r["signoff"]), r["total"]; pct = round(100 * (tot - n - w) / tot) if tot else 0
        hd = f'<span class="ring" style="background:conic-gradient(#2e7d32 {pct*3.6}deg,#dfe6da 0)"><b>{pct}%</b></span>{r["rank"]} <span class="rk">{tot - n - w} of {tot} approved</span>'
        fold = SIMPLE and i > 0  # 2026-11-11 simplify: next rank open, later ranks collapsed
        h += (f'<details class="gp gpx"><summary><h5>{hd}<span class="gpn">{n} needed · tap to open</span></h5></summary>' if fold else f'<div class="gp"><h5>{hd}</h5>') + f'<div class="gp-bar"><i style="width:{pct}%"></i></div>'
        if n: h += f'<div class="lab n">Still needed ({n})</div>' + _grp(r["need"], r["rank"])
        if w: h += f'<div class="lab w">Done — waiting for leader sign-off ({w})</div><ul>' + "".join(f"<li><b>{c}</b> {_h.escape(t)}</li>" for c, t in r["signoff"]) + "</ul>"
        h += "</details>" if fold else "</div>"
    return h
MBD = load("merit_badges.json"); MBS = MBD.get("scouts", {})
AWD = load("awards.json")
def mb_html(m, full=True):
    d = MBS.get(m)
    if not d: return '<div class="note">No merit badge records in Scoutbook for this scout.</div>'
    E = lambda x: _h.escape(x)
    h = '<div class="gp"><h5>Merit badge counts</h5><ul>'
    for g in d["goals"]:
        h += f'<li><b>{g["rank"]}</b>: {g["have_total"]} of {g["need_total"]} badges · {min(g["have_eagle"], g["need_eagle"])} of {g["need_eagle"]} Eagle-required ' + ("✅" if g["met"] else "") + "</li>"
    h += "</ul></div>"
    if d["eagle_missing"]:
        h += f'<div class="gp"><h5>Eagle-required still to earn <span class="rk">{d["eagle_count"]} of 14 done</span></h5><div class="gp-bar"><i style="width:{round(100*d["eagle_count"]/14)}%"></i></div><ul>' + "".join(f"<li>{E(b)}</li>" for b in d["eagle_missing"]) + "</ul></div>"
    if d["in_progress"]:
        import re as _re
        h += '<div class="gp"><h5>In progress <span class="rk">' + str(len(d["in_progress"])) + ' badge' + ('s' if len(d["in_progress"]) != 1 else '') + '</span></h5><div class="mbip">'
        try: _cat = json.loads((C / "data" / "mb_req_totals.json").read_text())
        except Exception: _cat = {}
        _cb, _al = _cat.get("badges", {}), _cat.get("aliases", {})
        _cbl = {k.lower(): v for k, v in _cb.items()}
        def _tot(nm):
            nm2 = _al.get(nm, nm); b = _cb.get(nm2) or _cbl.get(nm2.lower()) or _cbl.get(nm2.lower().replace(" mb", "").strip())
            if not b and nm2.lower().endswith(" merit badge"): b = _cbl.get(nm2.lower()[:-12].strip())
            return (b or {}).get("total")
        for p in sorted(d["in_progress"], key=lambda x: -x["reqs_done"]):
            a = p["reqs_approved"]
            n = len({c.strip().rstrip('.').lower() for c in p.get("codes", [])}) or p["reqs_done"]
            tot = _tot(p["name"])
            tops = sorted({int(m.group(1)) for c in p.get("codes", []) for m in [_re.match(r"\s*(\d+)", c)] if m})
            chips = "".join(f"<i>{t}</i>" for t in tops)
            if tot:
                pct = min(100, round(100 * n / tot))
                ring = f'<span class="ring" title="{pct}% complete" style="background:conic-gradient(#2e7d32 {pct*3.6}deg,#dfe6da 0)"><b>{pct}%</b></span>'
                sub = f'{n} of {tot} requirements signed ({pct}%) · {max(0, tot - n)} left · {a} counselor-approved'
            else:
                ring = f'<span class="ring" style="background:#dfe6da"><b>{n}</b></span>'
                sub = f'{n} requirement{"s" if n != 1 else ""} signed (badge total not in catalog) · {a} counselor-approved'
            h += (f'<div class="mbi">{ring}'
                  f'<div><b>{E(p["name"])}</b>{" 🦅" if p["eagle"] else ""}<div class="rk">{sub}</div>'
                  + (f'<div class="mbch">Reqs started: {chips}</div>' if chips else "") + '</div></div>')
        h += '</div><div class="rk" style="margin-top:.4rem">Ring = % of the badge\'s official requirements signed in Scoutbook. Counselor approval shown as text.</div></div>'
    if full and d["earned"]:
        pend = [b for b in d["earned"] if b["status"] == "pending"]; ok = [b for b in d["earned"] if b["status"] != "pending"]
        h += f'<details class="rq"><summary><b>Earned ({len(ok)})</b> — 🦅 = Eagle-required</summary><ul>' + "".join(f'<li>{E(b["name"])}{" 🦅" if b["eagle"] else ""} <small>{b["date"]}</small></li>' for b in ok) + "</ul></details>"
        if pend: h += '<div class="lab w">Completed — waiting for approval</div><ul>' + "".join(f"<li>{E(b['name'])}</li>" for b in pend) + "</ul>"
    return h
ROSTER = sorted(set(RK) | {m for mem in P.get("patrols", {}).values() for m in mem} | set(GG), key=lambda n: (n.split()[-1], n))
PAT_OF = {m: pn for pn, mem in P.get("patrols", {}).items() for m in mem}
if "who" not in st.session_state and LEADER:
    _k = [n for n in LEADER.get("kids", []) if n in ROSTER]; st.session_state.who = _k[0] if _k else None
if "who" not in st.session_state:
    _w = _wread(st.context.cookies.get(WK, ""))
    st.session_state.who = _w if _w in ROSTER else None
    if st.context.cookies.get(WK) and not st.session_state.who: st.session_state.clrwho = True
if st.session_state.pop("clrwho", None): _setcookie("", 0, WK)
if st.session_state.get("setwho"): _setcookie(st.session_state.pop("setwho"), DAYS * 86400, WK)
who = st.session_state.who
def aw_html(m):
    d = AWD.get("scouts", {}).get(m) or {}; E = lambda x: _h.escape(x)
    ea, ip = d.get("earned", []), d.get("in_progress", [])
    if not ea and not ip: return '<div class="gp"><h5>No awards in Scoutbook yet</h5><div class="rk">Totin\' Chip, Firem\'n Chit, Mile Swim, NOAA and other Scouts BSA awards show here once they\'re recorded.</div></div>'
    h = ""
    if ip:
        h += '<div class="gp"><h5>In progress</h5><div class="mbip">' + "".join(f'<div class="mbi"><span class="ring" style="background:conic-gradient(#1565c0 360deg,#dfe6da 0)"><b>{p["reqs_done"]}</b></span><div><b>{E(p["name"])}</b><div class="rk">{p["reqs_done"]} requirement part{"s" if p["reqs_done"] != 1 else ""} signed (total not in Scoutbook export)</div></div></div>' for p in ip) + '</div></div>'
    if ea:
        h += f'<div class="gp"><h5>Earned <span class="rk">{len(ea)}</span></h5><ul>' + "".join(f'<li>✅ <b>{E(b["name"])}</b> <span class="rk">{b["date"]}{" · pending approval" if b["status"] == "pending" else ""}</span></li>' for b in ea) + "</ul></div>"
    return h

def _pick_ui(title):
    st.markdown(f"#### {title}")
    st.caption("Leader view: pick any scout to see their advancement." if st.session_state.get("leader") else "This just shows your own page — it's remembered on this device for 30 days. You can change it anytime.")
    c = st.columns([3, 1], vertical_alignment="bottom")
    sel = c[0].selectbox("Your name", ROSTER, index=None, placeholder="Type to search your name", key="whosel")
    if c[1].button("That's me", type="primary", use_container_width=True, disabled=not sel):
        st.session_state.who = sel; st.session_state.pop("whochg", None)
        if not LEADER: st.session_state.setwho = _wmake(sel)
        st.session_state.pop("whochg", None); st.session_state.pop("viewing", None); st.rerun()
if page == "My Advancement" and (not who or st.session_state.get("whochg")):
    _pick_ui("Pick a scout to view" if LEADER else "Who are you?")
    if who and st.button("Cancel"): st.session_state.pop("whochg", None); st.rerun()
    st.stop()

@st.cache_data(ttl=600)
def _ics_text():
    import urllib.request
    try: return urllib.request.urlopen(os.environ.get("T456_ICS_URL", "http://t456-site:8121/calendar.ics"), timeout=5).read().decode("utf-8", "ignore")
    except Exception: return ""

def ics_events():
    txt = _ics_text()
    txt = re.sub(r"\r?\n[ \t]", "", txt); out = []
    for b in txt.split("BEGIN:VEVENT")[1:]:
        g = lambda k: (re.search(rf"^{k}[^:\n]*:(.*)$", b, re.M) or [None, ""])[1].strip()
        d = g("DTSTART")[:8]
        try: day = dt.datetime.strptime(d, "%Y%m%d").date()
        except Exception: continue
        t = g("DTSTART"); tm = f"{t[9:11]}:{t[11:13]}" if len(t) >= 13 else ""
        out.append((day, tm, g("SUMMARY").replace("\\,", ","), g("LOCATION").replace("\\,", ",")))
    return sorted(out)

def _t12(tm):
    try: return dt.datetime.strptime(tm, "%H:%M").strftime("%-I:%M %p")
    except Exception: return tm

def evcard(d, tm, s, l):
    import html as _h
    n = (d - dt.date.today()).days
    cd = "Today" if n == 0 else "Tomorrow" if n == 1 else f"In {n} days" if 1 < n < 60 else ""
    kind = "Campout" if re.search(r"camp|overnight", s, re.I) else "Meeting" if re.search(r"meeting|plc", s, re.I) else "Service" if re.search(r"food|service|clean", s, re.I) else "Outing" if re.search(r"hike|trip|outing", s, re.I) else ""
    pill = f'<span class="ev-cd{" soon" if 0 <= n <= 2 else ""}">{cd}</span>' if cd else ""
    meta = " · ".join(x for x in (_t12(tm), _h.escape(l)) if x) or "Details in the Stack Team App"
    st.markdown(f'<div class="card ev"><div class="ev-d"><span>{d:%b}</span><b>{d.day}</b><span>{d:%a}</span></div><div class="ev-b"><div class="ev-t">{_h.escape(s)}' + (f'<span class="ev-cdm">{pill}</span>' if pill else "") + '</div><div class="ev-m">' + (f'<span class="ev-tag">{kind}</span>' if kind else "") + f'{meta}</div></div><div class="ev-r">{pill}</div></div>', unsafe_allow_html=True)

if page == "My Advancement":
    pn = PAT_OF.get(who); me = who
    _v = st.session_state.get("viewing")
    if _v and (_v == me or _v not in ROSTER): st.session_state.pop("viewing", None); _v = None
    who = _v or me; g = GG.get(who) or []
    hc = st.columns([3, 1], vertical_alignment="center")
    if _v:
        hc[0].markdown(f"### 👀 Viewing {_h.escape(who)}")
        if hc[1].button(f"Back to {me.split()[0]}", icon=":material/arrow_back:", type="primary", use_container_width=True):
            st.session_state.pop("viewing", None); st.rerun()
        st.info(f"You're looking at a patrolmate's advancement. Your own page ({me}) is still remembered — tap **Back** to return.")
    else:
        hc[0].markdown(f"### 👋 {_h.escape(who)}")
        if hc[1].button("Change scout", icon=":material/swap_horiz:", use_container_width=True):
            st.session_state.whochg = True; st.rerun()
    m1, m2, m3 = st.columns(3)
    m1.metric("Current rank", rk_(who))
    m2.metric("Working on", g[0]["rank"] if g else "—")
    m3.metric("Requirements left", len(g[0]["need"]) if g else 0)
    _mbm = MBD.get("scouts", {}).get(who, {}); _awm = AWD.get("scouts", {}).get(who, {})
    _ranks_left = len(g[0]["need"]) if g else 0
    t1, t2, t3 = st.tabs([f"📋 Advancements", f"🎖 Merit Badges ({len(_mbm.get('earned', []))} · {len(_mbm.get('in_progress', []))} in progress)", f"🏅 Awards ({len(_awm.get('earned', []))})"])
    with t1:
        st.markdown(f"#### 📋 Remaining rank requirements <small>(Scoutbook as of {GP.get('as_of','?')})</small>", unsafe_allow_html=True)
        st.markdown(gaps_html(who), unsafe_allow_html=True)
        st.caption("Scout through First Class can be worked at the same time. From First Class on, all remaining Star, Life and Eagle requirements are shown. Scoutbook is the official record — ask a leader if something looks wrong.")
    with t2:
        st.markdown(f"#### 🎖 Merit badges <small>(Scoutbook as of {MBD.get('as_of','?')})</small>", unsafe_allow_html=True)
        st.markdown(mb_html(who), unsafe_allow_html=True)
        st.caption("Partial work not entered in Scoutbook won't appear.")
    with t3:
        st.markdown(f"#### 🏅 Awards <small>(Scoutbook as of {AWD.get('as_of','?')})</small>", unsafe_allow_html=True)
        st.markdown(aw_html(who), unsafe_allow_html=True)
    with st.expander(f"🏕 My patrol: {pn + ' Patrol' if pn else 'not assigned yet'}", expanded=False):
        if pn:
            st.markdown(f"**Patrol Leader:** {_h.escape(P.get('pl', {}).get(pn, '—'))}")
            st.caption("Tap a name to see their advancement.")
            for i, m in enumerate(P["patrols"][pn]):
                gm = GG.get(m) or []
                info = f"{rk_(m)}" + (f" · next {gm[0]['rank']}, {len(gm[0]['need'])} left" if gm else "")
                rc = st.columns([2, 3], vertical_alignment="center")
                lab = m + (" (you)" if m == me else "") + (" 👀" if m == who and m != me else "")
                if rc[0].button(lab, key=f"pv_{i}", icon=":material/person:", use_container_width=True, type="primary" if m == who else "secondary", disabled=(m == who)):
                    if m == me: st.session_state.pop("viewing", None)
                    else: st.session_state.viewing = m
                    st.rerun()
                rc[1].caption(info)
        else: st.info("You're not in a patrol in Scoutbook yet. Ask your SPL or a leader.")
elif page == "Home":
    c = st.columns(3)
    c[0].metric("Suggested sessions", len(S))
    c[1].metric("Patrols", len(P.get("patrols", {})))
    c[2].metric("Troop counselors", len(M.get("counselors", [])))
    up = [e for e in ics_events() if e[0] >= dt.date.today()][:8]
    st.subheader("Coming up")
    for d, tm, s, l in up[:3]: evcard(d, tm, s, l)
    if len(up) > 3:
        with st.expander(f"Show more ({len(up) - 3})"):
            for d, tm, s, l in up[3:]: evcard(d, tm, s, l)
    yl = P.get("youth_leaders", []); pls = P.get("pl", {})
    _c = [(r, n) for r, n in yl] + [(f"{k} PL", v) for k, v in pls.items()]
    with st.expander(f"⚜️ Youth leaders ({len(_c)})"):
      st.markdown('<div class="chips">' + "".join(f'<div class="chip"><i>{r}</i>{n}</div>' for r, n in _c) + '</div>' if _c else "Not listed in Scoutbook yet.", unsafe_allow_html=True)
elif page == "What to Teach":
    st.caption("Open a session, then a requirement, to see who still needs it.")
    _rks = sorted({it["rank"] for s in S for it in s.get("items", [])})
    f1, f2 = st.columns([1, 1])
    _rf = f1.selectbox("Rank", ["All ranks"] + _rks, key="wt_rank")
    _q = f2.text_input("Search", placeholder="skill or scout", key="wt_q").lower().strip()
    _hit = lambda it: (_rf == "All ranks" or it["rank"] == _rf) and (not _q or _q in f"{it['code']} {it['title']} {it.get('text','')} {' '.join(it.get('need', []))}".lower())
    _shown = 0
    for s in S:
        _its = [it for it in s.get("items", []) if _hit(it)]
        if not _its and (_rf != "All ranks" or (_q and _q not in s["title"].lower())): continue
        if not _its: _its = s.get("items", []) if _rf == "All ranks" else []
        _shown += 1
        with st.expander(f"{s['title']}  ·  {len(s.get('who', []))}👤 {len(_its)} reqs"):
            st.markdown(f"*{s.get('hint','')}*  \n**Youth lead:** {s.get('youth','')}")
            for it in _its:
                with st.expander(f"{it['rank']} {it['code']} · {it['title']} ({len(it.get('need', []))})"):
                    st.write(it["text"]); _nd = [f"{n} ({rk_(n)})" for n in it.get("need", [])]
                    st.markdown("**Still needs:** " + (", ".join(_nd[:5]) or "—") + (f' <details class="more" style="display:inline"><summary>+{len(_nd)-5} more</summary>{", ".join(_nd[5:])}</details>' if len(_nd) > 5 else ""), unsafe_allow_html=True)
    if not _shown: st.info("No sessions match that filter.")
elif page == "Patrols":
    import html as _h
    pl = P.get("pl", {}); GP = load("gaps.json"); GG = GP.get("gaps", {})
    with st.expander("ℹ️ About this page"):
        st.caption(f"Open a scout to see the rank requirements Scoutbook still shows as not done (as of {GP.get('as_of','?')}). "
                   "Scout through First Class can be worked at the same time. Scoutbook is the official record.")
    def _grp(items, rank=''):
        li = lambda c, t: f"<li><b>{c}</b> {_h.escape(t)}</li>"
        if len(items) <= 8: return "<ul>" + "".join(li(c, t) for c, t in items) + "</ul>"
        gs = {}
        for c, t in items: gs.setdefault(re.match(r"\d+", c).group(0) if re.match(r"\d+", c) else c, []).append((c, t))
        o = "<ul>"
        for k, v in gs.items():
            if len(v) == 1: o += li(*v[0])
            else: o += f'<li style="list-style:none"><details class="rq"><summary><b>{k}</b> {_rqt(rank, k)} ({len(v)} parts)</summary><ul>' + "".join(li(c, t) for c, t in v) + "</ul></details></li>"
        return o + "</ul>"
    def gaps_html(m):
        g = GG.get(m)
        if g is None: return '<div class="note">No Scoutbook advancement record found for this scout.</div>'
        if not g: return '<div class="gp-done">✅ No open rank requirements in Scoutbook.</div>'
        h = ""
        for r in g:
            n, w, tot = len(r["need"]), len(r["signoff"]), r["total"]; pct = round(100 * (tot - n - w) / tot) if tot else 0
            h += f'<div class="gp"><h5><span class="ring" style="background:conic-gradient(#2e7d32 {pct*3.6}deg,#dfe6da 0)"><b>{pct}%</b></span>{r["rank"]} <span class="rk">{tot - n - w} of {tot} approved</span></h5><div class="gp-bar"><i style="width:{pct}%"></i></div>'
            if n: h += f'<div class="lab n">Still needed ({n})</div>' + _grp(r["need"], r["rank"])
            if w: h += f'<div class="lab w">Done — waiting for leader sign-off ({w})</div><ul>' + "".join(f"<li><b>{c}</b> {_h.escape(t)}</li>" for c, t in r["signoff"]) + "</ul>"
            h += "</div>"
        return h
    pats = list(P.get("patrols", {}).items())
    f1, f2 = st.columns([1, 1])
    _pf = f1.selectbox("Patrol", ["All patrols"] + [pn for pn, _ in pats], key="pt_p")
    _q = f2.text_input("Find scout", placeholder="name", key="pt_q").lower().strip()
    pats = [(pn, [m for m in mem if not _q or _q in m.lower()]) for pn, mem in pats if _pf in ("All patrols", pn)]
    pats = [x for x in pats if x[1] or not _q]
    if not pats: st.info("No scouts match.")
    _one = len(pats) == 1 or bool(_q)
    for row in range(0, len(pats), 2):
        cols = st.columns(2)
        for col, (pn, mem) in zip(cols, pats[row:row + 2]):
            with col, st.expander(f"🏕 {pn} Patrol · {len(mem)} scouts · PL {pl.get(pn,'—')}", expanded=_one):
                for m in mem:
                    g = GG.get(m) or []
                    with st.expander(f"{m}  ·  {rk_(m)}"):
                        if g: st.markdown(f"**Next:** {g[0]['rank']} — {len(g[0]['need'])} left")
                        st.markdown(gaps_html(m), unsafe_allow_html=True)
                        st.markdown(mb_html(m, full=False), unsafe_allow_html=True)
    st.caption(f"{P.get('unassigned',0)} scouts not yet assigned to a patrol. From First Class on, all remaining Star, Life and Eagle requirements are shown, plus merit badge progress.")
elif page == "Counselors":
    import csv as _csv
    def _nm(n):
        n = re.sub(r"\(.*?\)", "", n).strip()
        return " ".join(reversed([x.strip() for x in n.split(",", 1)])) if "," in n else n
    AREA = C / "data" / "mbc_area.csv"; AREA = AREA if AREA.exists() else None
    area = list(_csv.DictReader(open(AREA, encoding="utf-8-sig"))) if AREA else []
    TC = M.get("counselors", []); tk = {c["name"].split()[0].lower() + " " + c["name"].split()[-1].lower() for c in TC}
    allb = sorted({b for c in TC for b in c["badges"]} | {r["Badge"] for r in area})
    f1, f2 = st.columns([2, 1])
    sel = f1.selectbox("Merit badge", ["All merit badges"] + allb, help="Troop counselors are listed first, then outside (area) counselors.")
    q = f2.text_input("Or search counselor / badge")
    if sel == "All merit badges" and not q: st.caption("Pick a badge to see outside counselors for it.")
    def card(name, badges, tag, city=""):
        col = "#8c1d18" if tag == "Troop" else "#8a6d1f"
        st.markdown(f'<div class="card"><span style="background:{col};color:#fff;border-radius:999px;padding:1px 9px;font-size:.75rem;margin-right:6px">{tag}</span><b>{name}</b>' + (f" <small>· {city}</small>" if city else "") + (f"<br>{badges}" if badges else "") + "</div>", unsafe_allow_html=True)
    ql = q.lower().strip()
    if sel != "All merit badges":
        tin = [c for c in TC if sel in c["badges"]]
        out = sorted({(_nm(r["Counselor"]), r.get("City", "")) for r in area if r["Badge"] == sel and (_nm(r["Counselor"]).split()[0].lower() + " " + _nm(r["Counselor"]).split()[-1].lower()) not in tk})
        st.subheader(f"{sel}")
        st.caption(f"{len(tin)} troop counselor(s) · {len(out)} outside counselor(s) in the Anytown (00000) area")
        st.markdown("##### ⚜️ Troop counselors")
        for c in tin: card(c["name"], ", ".join(c["badges"]), "Troop")
        if not tin: st.info("No troop adult covers this badge yet — use an outside counselor below.")
        st.markdown("##### Outside merit badge counselors")
        for n, city in out:
            if not ql or ql in n.lower(): card(n, "", "Outside", city)
        if not out: st.caption("None found in the area list.")
        rest = [c for c in TC if c not in tin]
        with st.expander(f"Other troop counselors ({len(rest)})"):
            for c in rest: card(c["name"], ", ".join(c["badges"]), "Troop")
    else:
        _tl = [(c, [x for x in c["badges"] if not ql or ql in x.lower() or ql in c["name"].lower()]) for c in TC]
        _tl = [(c, b) for c, b in _tl if b]
        with st.expander(f"⚜️ Troop counselors ({len(_tl)})", expanded=bool(ql)):
            for c, b in _tl: card(c["name"], ", ".join(b), "Troop")
        if ql:
            st.markdown("##### Outside merit badge counselors")
            hits = {}
            for r in area:
                n = _nm(r["Counselor"])
                if ql in r["Badge"].lower() or ql in n.lower(): hits.setdefault((n, r.get("City", "")), []).append(r["Badge"])
            for (n, city), bs in sorted(hits.items())[:60]: card(n, ", ".join(sorted(set(bs))), "Outside", city)
        pass
    # 2026-11-11 (Unit Leader): full by-badge list (A–Z), not only Eagle-required, so badges like Chess appear. Names follow last-name order from mbc.json (built from mbc_counselors.csv + T456 adults).
    byb = {}
    for c in TC:
        for b in c["badges"]:
            byb.setdefault(b, []).append(c["name"])
    with st.expander(f"Troop counselors by badge ({len(byb)})", expanded=(sel == "All merit badges" and not ql)):
        for b in sorted(byb, key=lambda x: x.lower()):
            st.markdown(f"- **{b}** — {', '.join(byb[b])}")
        if not byb: st.caption("No troop counselors recorded yet.")
    _eg = [(e, [c["name"] for c in TC if e in c["badges"]]) for e in M.get("eagle", [])]; _eg = [x for x in _eg if x[1]]
    with st.expander(f"🦅 Eagle-required badges with a troop counselor ({len(_eg)})"):
      for e, who in _eg: st.markdown(f"- **{e}** — {', '.join(who)}")
      if not _eg: st.markdown('<div class="note">No troop adult is listed yet as counselor for an Eagle-required badge. Use the outside counselor search above.</div>', unsafe_allow_html=True)
    st.caption("Outside counselors: Scoutbook area search (names/city only). Contact counselors through your Scoutmaster.")
elif page in ("Troop Calendar", "Meetings"):
    ev = [e for e in ics_events() if e[0] >= dt.date.today()]
    if page == "Meetings": ev = [e for e in ev if re.search(r"meeting|plc|court of honor", e[2], re.I)]
    else: st.markdown("[📅 Subscribe](webcal://example.org/calendar.ics) · [.ics](https://example.org/calendar.ics) · RSVP in Team App")
    ev = ev[:80]
    _K = lambda s: "Campout" if re.search(r"camp|overnight", s, re.I) else "Meeting" if re.search(r"meeting|plc|court of honor", s, re.I) else "Service" if re.search(r"food|service|clean", s, re.I) else "Outing" if re.search(r"hike|trip|outing", s, re.I) else "Other"
    _mons = list(dict.fromkeys(f"{d:%B %Y}" for d, *_ in ev))
    f1, f2 = st.columns([1, 1])
    _mf = f1.selectbox("Month", ["All months"] + _mons, key=f"cal_m_{page}")
    _kinds = sorted({_K(e[2]) for e in ev})
    _kf = f2.selectbox("Type", ["All types"] + _kinds, key=f"cal_k_{page}") if page != "Meetings" and len(_kinds) > 1 else "All types"
    ev = [e for e in ev if _mf in ("All months", f"{e[0]:%B %Y}") and _kf in ("All types", _K(e[2]))]
    _grp = {}
    for e in ev: _grp.setdefault(f"{e[0]:%B %Y}", []).append(e)
    for i, (mn, es) in enumerate(_grp.items()):
        with st.expander(f"📅 {mn} · {len(es)} event{'s' if len(es) != 1 else ''}", expanded=(i == 0 or _mf != "All months")):
            for d, tm, s, l in es: evcard(d, tm, s, l)
    if not ev: st.info("No upcoming items match." if _mf != "All months" or _kf != "All types" else "No upcoming items on the Scoutbook calendar.")
elif page == "PLC Notes":
    with st.expander("ℹ️ About the PLC"):
      st.caption("The PLC (SPL presiding, ASPL, patrol leaders, troop guide, scribe) meets monthly to fine-tune next month's plan. "
                "[Scouting America PLC guide](https://troopleader.scouting.org/troop-planning/monthly/patrol-leaders-council/) · Troop Leader Guidebook Vol. 1, p. 37")
    OFF = {"PLC-Meeting-Agenda.pdf": "PLC Meeting Agenda (official)",
           "Fillable-Meeting-Plan.pdf": "Troop Meeting Planning Sheet (fillable)",
           "(555) 010-0100-Scout-Planning-Worksheet.pdf": "Project Planning Worksheet (fillable)"}
    with st.expander("📋 Official Scouting America PLC forms"):
        for fn, lab in OFF.items():
            f = PLC / fn
            if f.exists(): st.download_button(f"⬇ {lab}", f.read_bytes(), fn, key=fn)
    fs = sorted([f for f in PLC.glob("*") if f.suffix.lower() == ".pdf" and f.name not in OFF], key=lambda f: f.stat().st_mtime, reverse=True)
    DESC = {}
    import datetime as _dt, calendar as _cal
    def _pdate(f):
        m = re.search(r"(20\d\d)[-_. ]?(0[1-9]|1[0-2])(?:[-_. ]?([0-3]\d))?", f.name)
        if m: return int(m.group(1)), int(m.group(2))
        d = _dt.datetime.fromtimestamp(f.stat().st_mtime); return d.year, d.month
    st.markdown(f"#### 🗒 Troop 456 PLC notes ({len(fs)})")
    if not fs: st.markdown('<div class="note">🗒 No Troop 456 PLC notes posted yet. Adult leaders add them for the PLC.</div>', unsafe_allow_html=True)
    _grp = {}
    for f in fs: y, mo = _pdate(f); _grp.setdefault(y, {}).setdefault(mo, []).append(f)
    for i, y in enumerate(sorted(_grp, reverse=True)):
        with st.expander(f"📅 {y} ({sum(len(v) for v in _grp[y].values())})", expanded=(i == 0)):
            for j, mo in enumerate(sorted(_grp[y], reverse=True)):
                with st.expander(f"{_cal.month_name[mo]} {y} ({len(_grp[y][mo])})", expanded=(i == 0 and j == 0)):
                    for f in _grp[y][mo]:
                        t, ds = DESC.get(f.name, (f.stem.replace("_", " ").replace("-", " "), ""))
                        st.markdown(f"**{t}**" + (f"  \n<small>{ds}</small>" if ds else ""), unsafe_allow_html=True)
                        st.download_button("⬇ Download PDF", f.read_bytes(), f.name, key=f.name, use_container_width=True)

if st.session_state.get("setck"):
    _setcookie(st.session_state.pop("setck"), DAYS * 86400)
