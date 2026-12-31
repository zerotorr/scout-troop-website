"""Troop 456 site: public pages + password-protected private area.
Stdlib only, same approach as the example.org hub (hub.py): shared password from env,
HMAC-signed session cookie, private data read from CSVs at request time (never in public/).
Env: T456_PASSWORD (required), T456_SECRET (cookie key), PORT (default 8121)."""
import csv, mimetypes, hashlib, hmac, html, os, secrets, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
D=os.path.dirname(os.path.abspath(__file__)); PW=os.environ.get("T456_PASSWORD"); NOAUTH=os.environ.get("T456_NO_AUTH")=="1"
import threading as _bthr
_BTL=_bthr.local()
BARE_HOSTS={"example.org","www.example.org"}
class _DynBase(object):
    """Per-request base path ('' on example.org, '/t456' via example.org). Behaves like a str in f-strings, +, bool."""
    def __init__(s,d): s._d=d
    def v(s): return getattr(_BTL,"b",s._d)
    def __str__(s): return s.v()
    def __repr__(s): return repr(s.v())
    def __format__(s,f): return format(s.v(),f)
    def __add__(s,o): return s.v()+str(o)
    def __radd__(s,o): return str(o)+s.v()
    def __bool__(s): return bool(s.v())
    def __len__(s): return len(s.v())
    def __eq__(s,o): return s.v()==(str(o) if isinstance(o,_DynBase) else o)
    def __ne__(s,o): return not s.__eq__(o)
    def __hash__(s): return hash(s.v())
    def __getattr__(s,n): return getattr(s.v(),n)
def _set_base(headers,default):
    xp=headers.get("X-Forwarded-Prefix")
    host=(headers.get("X-Forwarded-Host") or headers.get("Host") or "").split(":")[0].strip().lower()
    if host in BARE_HOSTS: b=""
    elif xp is not None: b=xp.strip().rstrip("/")
    else: b=default
    if b and not b.startswith("/"): b="/"+b
    _BTL.b=b
KEY=(os.environ.get("T456_SECRET") or secrets.token_hex(32)).encode(); PORT=int(os.environ.get("PORT","8121")); BASE=_DynBase(os.environ.get("BASE_PATH","").rstrip("/")); HOST=os.environ.get("BIND","127.0.0.1")
CSS="""*{box-sizing:border-box}html{scroll-behavior:smooth}#photos{scroll-margin-top:12px}html,body{margin:0;background:#c8102e;font-family:Georgia,serif;color:#222}
.frame{border:18px solid #ffd200;border-bottom:0;min-height:100vh;overflow:visible;padding:18px 24px}
.wrap{max-width:1100px;margin:0 auto}
header{display:flex;justify-content:space-between;align-items:center;gap:20px}header h1{flex:1;text-align:center!important}
header h1{margin:0;text-align:right;line-height:1.05;white-space:nowrap;font-size:clamp(30px,4.5vw,56px);color:#c8102e;-webkit-text-stroke:1.5px #ffd200;paint-order:stroke fill;text-shadow:2px 2px 0 #ffd200,-2px -2px 0 #ffd200,2px -2px 0 #ffd200,-2px 2px 0 #ffd200}
header h1 span{display:inline}header img{height:120px;width:auto;flex:none}header img.badge{height:124px}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}nav a{flex:1 1 auto;background:#ffd200;color:#7a0000;padding:10px 14px;border-radius:8px;font-weight:bold;text-decoration:none;text-align:center;box-shadow:0 2px 0 #7a0000}
main{background:#fffbe8;border:4px solid #ffd200;border-radius:10px;padding:20px 28px;font-size:17px;line-height:1.5}
h2{color:#a0001c;border-bottom:3px solid #ffd200}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top}th{background:#ffd200}
input,button{font-size:17px;padding:10px;margin-top:8px;border-radius:6px;border:2px solid #ffd200}button{background:#c8102e;color:#ffd200;font-weight:bold}
#pwaw{position:fixed;inset:0;z-index:50;background:#c8102e;border:10px solid #ffd200;display:flex;align-items:center;justify-content:center;padding:20px;overflow:auto}
.pw-in{text-align:center;max-width:420px;width:100%;color:#ffd200}.pw-in img{width:min(70%,260px);height:auto;filter:drop-shadow(0 4px 6px rgba(0,0,0,.35))}.pw-in h2{color:#c8102e;-webkit-text-stroke:1.5px #ffd200;paint-order:stroke fill;text-shadow:2px 2px 0 #ffd200,-2px -2px 0 #ffd200,2px -2px 0 #ffd200,-2px 2px 0 #ffd200;font-size:34px;border:0;margin:14px 0 6px}
.pw-in p{color:#fff3c4;margin:0 0 18px}.pw-b{display:block;background:#ffd200;color:#7a0000;font-weight:bold;font-size:19px;padding:14px;border-radius:10px;text-decoration:none;margin:10px 0;box-shadow:0 3px 0 #7a0000}.pw-2{background:#fff3c4}.pw-n{background:none;border:0;color:#ffd200;text-decoration:underline;font-size:16px;margin-top:8px;cursor:pointer;width:auto}
footer{color:#ffd200;text-align:center;margin-top:16px;font-size:14px}
.ic{width:1.15em;height:1.15em;vertical-align:-.2em;margin-right:.35em;flex:none}nav a{display:flex;align-items:center;justify-content:center}h2 .ic{color:#c8102e}
.hero{display:block;width:100%;height:auto;aspect-ratio:1100/360;border-radius:8px;border:4px solid #ffd200;margin-bottom:6px}
.sbanner{display:block;margin:8px 0;padding:10px 14px;border-radius:12px;background:rgba(255,210,0,.85);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);border:2px solid #c8102e;color:#7a0000;text-decoration:none;text-align:center;font-size:1.05em;box-shadow:0 3px 12px rgba(0,0,0,.25)}.sbanner:hover{background:#ffd200}
.herotxt{text-align:center;font-size:1.25em;color:#7a0000;font-weight:bold;margin:8px 0}
.divider{display:block;width:100%;height:28px;margin:18px 0 4px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:12px 0}
.card{background:#fff;border:3px solid #ffd200;border-top:8px solid #c8102e;border-radius:10px;padding:14px;text-align:center;box-shadow:0 3px 0 #e6c200}
.card .ic{width:52px;height:52px;color:#c8102e;margin:0 0 6px;stroke-width:1.6}.card h3{margin:4px 0;color:#7a0000}.card p{margin:0;font-size:.93em}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}.gallery img{width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:6px;border:3px solid #ffd200}
.ph{aspect-ratio:4/3;border:3px dashed #c8102e;border-radius:6px;display:flex;align-items:center;justify-content:center;color:#c8102e;background:#fff3f3}.ph .ic{width:40px;height:40px;margin:0}
.gallery a{position:relative;display:block}.gallery a span{position:absolute;left:3px;right:3px;bottom:3px;background:rgba(0,0,0,.6);color:#fff;font-size:12px;padding:3px 6px;border-radius:0 0 4px 4px;line-height:1.25}
.evt{color:#7a0000;margin:16px 0 6px}.evt small{color:#666;font-weight:normal;font-size:.75em}
#lbx{position:fixed;inset:0;background:rgba(0,0,0,.88);display:flex;flex-direction:column;align-items:center;justify-content:center;z-index:9;padding:12px;cursor:zoom-out}#lbx[hidden]{display:none}#lbx img{max-width:100%;max-height:85vh;border:4px solid #ffd200;border-radius:6px}#lbx p{color:#ffd200;text-align:center;margin:8px}
.herogrid{display:grid;grid-template-columns:2fr 3fr;gap:10px;align-items:stretch}.herogrid .hero{height:100%;aspect-ratio:auto;margin:0}.herophoto{margin:0;position:relative;border:4px solid #ffd200;border-radius:8px;overflow:hidden}.herophoto img{width:100%;height:100%;object-fit:cover;display:block;min-height:300px}.herophoto figcaption{position:absolute;bottom:0;left:0;right:0;background:rgba(122,0,0,.8);color:#ffd200;font-size:13px;padding:4px 8px}
.more{text-align:center;margin:14px 0}.btn{display:inline-flex;align-items:center;background:#c8102e;color:#ffd200;padding:12px 22px;border-radius:8px;font-weight:bold;text-decoration:none;border:3px solid #ffd200;box-shadow:0 3px 0 #7a0000}
.hdate{display:block;font-size:14px;font-weight:normal;color:#fff3c4;-webkit-text-stroke:0;text-shadow:none;letter-spacing:1px;margin-top:6px}
.creed{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;text-align:center;margin:6px auto 12px;max-width:1100px}.creed h4{margin:0 0 4px;font-size:15px;letter-spacing:1px;text-transform:uppercase}.creed .oath{margin:0;max-width:none}
.oath{max-width:800px;margin:6px auto;font-style:italic;line-height:1.5}.law{font-size:12px;letter-spacing:.3px;opacity:.9}
@media(max-width:768px){.creed{grid-template-columns:1fr;gap:12px}.btn{display:flex;justify-content:center}.herogrid{grid-template-columns:1fr}.herogrid .hero{aspect-ratio:1100/360}.herophoto{border-width:3px;border-radius:0}.gallery{grid-template-columns:1fr 1fr;gap:6px}.cards{grid-template-columns:1fr 1fr;gap:8px}.card{padding:10px 6px}.card .ic{width:40px;height:40px}.hero{border-width:3px;border-radius:0}.divider{margin:12px 0 2px}.frame{border-width:5px 5px 0;padding:6px 0 8px}.wrap{max-width:none}header{gap:8px;padding:0 6px}header h1{white-space:normal;font-size:clamp(22px,7.6vw,52px)}header h1 span{display:block}header img{height:clamp(56px,17vw,120px)}header img.badge{height:clamp(58px,18vw,124px)}header{gap:6px}
nav{flex-direction:column;gap:6px;margin:10px 0}nav a{padding:13px;font-size:18px;border-radius:0}main{padding:6px;border-width:3px;border-radius:0;font-size:17px}main h2{margin:12px 0 8px}table{font-size:14px;width:100%}td,th{padding:4px}input,button{width:100%}footer{padding:0 6px}}
.bgph{position:fixed;inset:0;z-index:-2;background:#5a0010 center/cover no-repeat}.bgph::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(200,16,46,.22) 0%,rgba(120,0,20,.34) 50%,rgba(30,0,6,.62) 100%)}
.bgph.bgs{opacity:0;transition:opacity 2.5s ease}.bgph.bgs.vis{opacity:1}
html{background:#7a0010}body{background:transparent!important}.frame{background:transparent}
header{background:rgba(200,16,46,.55);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);border:1px solid rgba(255,210,0,.55);border-radius:16px;padding:10px 16px;box-shadow:0 6px 24px rgba(0,0,0,.35)}
.wrap>nav{background:rgba(122,0,0,.42);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);border:1px solid rgba(255,210,0,.45);border-radius:14px;padding:8px;box-shadow:0 4px 18px rgba(0,0,0,.3)}
main{background:rgba(255,251,232,.80)!important;-webkit-backdrop-filter:blur(8px) saturate(1.2);backdrop-filter:blur(8px) saturate(1.2);border:2px solid rgba(255,210,0,.85)!important;border-radius:16px!important;box-shadow:0 10px 34px rgba(0,0,0,.38)}
footer{background:rgba(70,0,12,.72);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);border-radius:16px 16px 0 0;padding:14px 16px!important;margin-top:16px}
.card{background:rgba(255,255,255,.74);-webkit-backdrop-filter:blur(4px);backdrop-filter:blur(4px);box-shadow:0 4px 14px rgba(0,0,0,.15)}
body.mapp .box{background:rgba(255,255,255,.80);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
.mtop,.mtabs,.mmore{display:none}
@media(max-width:768px){body.mapp{-webkit-text-size-adjust:100%;overflow-x:hidden}body.mapp .bgph::after{background:linear-gradient(180deg,rgba(200,16,46,.18),rgba(40,0,8,.45))}
body.mapp main{background:transparent!important;border:0!important;box-shadow:none!important;-webkit-backdrop-filter:none;backdrop-filter:none}
.mtop{background:rgba(200,16,46,.86)!important;-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}.mtabs{background:rgba(255,255,255,.86)!important;-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}
body.mapp .thread .bub{box-shadow:0 1px 2px rgba(0,0,0,.12)}body.mapp .msg:not(.mine) .bub{background:#fff}body.mthread .mdesk2{display:none}
header{border-radius:0 0 14px 14px}.wrap>nav{border-radius:0;padding:6px}main{border-radius:12px!important;margin:0 6px}
body.mapp .frame{border:0;padding:0;min-height:0}body.mapp header,body.mapp .wrap>nav,body.mapp footer,body.mapp .divider,body.mapp .mdesk{display:none!important}
body.mapp main{background:transparent;border:0;border-radius:0;box-shadow:none;margin:0;padding:10px 12px calc(76px + env(safe-area-inset-bottom));max-width:100vw;overflow-x:hidden}
body.mapp.mauth main{padding-bottom:calc(24px + env(safe-area-inset-bottom))}body.mapp.mthread main{padding-bottom:calc(92px + env(safe-area-inset-bottom))}
.mtop{display:flex;position:sticky;top:0;z-index:50;align-items:center;gap:8px;background:#c8102e;color:#fff;border-top:3px solid #ffd200;padding:calc(6px + env(safe-area-inset-top)) calc(10px + env(safe-area-inset-right)) 6px calc(10px + env(safe-area-inset-left));min-height:52px;box-shadow:0 1px 4px rgba(0,0,0,.25)}
.mtop .mb{display:flex;align-items:center;justify-content:center;min-width:44px;min-height:44px;color:#ffd200;text-decoration:none;font-size:26px;line-height:1}
.mtop img{height:34px;width:42px;flex:none;object-fit:contain;border-radius:6px;background:#fff8}.mtop h1{all:unset;flex:1;font:700 18px/1.2 -apple-system,system-ui,Segoe UI,Roboto,sans-serif;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mtabs{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:60;background:#fff;border-top:1px solid #ddd;padding:0 env(safe-area-inset-right) env(safe-area-inset-bottom) env(safe-area-inset-left);box-shadow:0 -1px 6px rgba(0,0,0,.08)}
.mtabs a,.mtabs summary{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:56px;gap:2px;color:#777;text-decoration:none;font:600 11px -apple-system,system-ui,sans-serif;position:relative;list-style:none;cursor:pointer}
.mtabs summary::-webkit-details-marker{display:none}.mtabs details{flex:1;display:flex}.mtabs details summary{width:100%}
.mtabs svg{width:24px;height:24px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.mtabs .on{color:#c8102e}
.mtabs .tb{position:absolute;top:4px;left:calc(50% + 6px);background:#c8102e;color:#fff;border-radius:9px;font-size:10px;padding:1px 5px;min-width:16px;text-align:center}
.mmore{display:block;position:fixed;right:8px;bottom:calc(64px + env(safe-area-inset-bottom));background:#fff;border-radius:12px;box-shadow:0 4px 20px rgba(0,0,0,.25);min-width:200px;overflow:hidden;z-index:70}
.mmore a{display:flex;align-items:center;min-height:48px;padding:0 16px;color:#222;text-decoration:none;border-bottom:1px solid #eee;font:16px -apple-system,system-ui,sans-serif}
body.mthread .mtabs{display:none}
body.mapp .f input:not([type=checkbox]):not([type=hidden]),body.mapp .f select,body.mapp .f textarea,body.mapp input,body.mapp select,body.mapp textarea{font-size:16px;min-height:44px}
body.mapp .f button,body.mapp .sbtn{min-height:44px;font-size:16px;width:100%;text-align:center;justify-content:center}body.mapp a.sbtn{display:flex!important;align-items:center}body.mapp .f label{margin:10px 0}
body.mapp .box{border-radius:12px;border:0;box-shadow:0 1px 3px rgba(0,0,0,.1);background:#fff}
body.mapp h2{font-size:20px;margin:8px 0}body.mapp table{display:block;overflow-x:auto;max-width:100%}
body.mauth main>*{max-width:440px;margin-left:auto;margin-right:auto}body.mauth main{background:transparent}body.mauth main>style+h2,body.mauth main>h2{color:#fff;text-shadow:0 1px 3px #000}body.mauth main p,body.mauth main label{color:#fff;text-shadow:0 1px 3px rgba(0,0,0,.9)}body.mapp .ychip summary{background:rgba(238,244,255,.92)}body.mapp main>p,body.mapp main>small{color:#fff;text-shadow:0 1px 3px rgba(0,0,0,.9)}body.mapp main>p a:not(.tab):not(.sbtn){color:#ffd200}body.mapp main a.tab,body.mapp main a.sbtn{text-shadow:none}body.mauth .f{max-width:none!important}
}
@media(max-width:360px){header{flex-wrap:wrap;justify-content:center}header h1{order:3;flex-basis:100%}}"""
NAV=[("/","Home","tent"),("/about","About","compass"),("/meetings","Meetings","campfire"),("/calendar","Calendar","calendar"),("/#photos","Photos","camera"),("/join","Join / Contact","backpack"),("/library","Library","book"),("/scouts/","Scout Portal","badge"),("/leaders","Adult Leaders","lock")]
ICONS={"chat":'<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M8 11h8M8 14h5"/></svg>','tent': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 20h18M12 4 3 20M12 4l9 16M12 4v16M9 20l3-6 3 6"/></svg>', 'compass': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/></svg>', 'calendar': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>', 'campfire': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c2 3 4 4.5 4 7.5a4 4 0 0 1-8 0C8 8 10 7 12 3z"/><path d="m4 21 16-4M4 17l16 4"/></svg>', 'backpack': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9a6 6 0 0 1 12 0v11a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1z"/><path d="M9 3h6M8 14h8v4H8z"/></svg>', 'canoe': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 13c4 4 16 4 20 0-6 1-14 1-20 0z"/><path d="m7 5 8 12"/><path d="M14 15l2 3"/></svg>', 'lock': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>', 'badge': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="9" r="6"/><path d="m9 14-2 7 5-3 5 3-2-7"/></svg>', 'hands': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12l4-4 4 3 3-3 7 6-5 5-3-2-2 2z"/></svg>', 'camera': '<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="18" height="13" rx="2"/><circle cx="12" cy="13" r="4"/><path d="M8 7l2-3h4l2 3"/></svg>'}
HERO='<svg class=hero viewBox="0 0 1100 360" preserveAspectRatio="xMinYMax slice" role=img aria-label="Campsite by the water at dusk"><defs><linearGradient id=sky x1=0 y1=0 x2=0 y2=1><stop offset=0 stop-color="#1d3b6e"/><stop offset=".55" stop-color="#e8743b"/><stop offset="1" stop-color="#ffd27a"/></linearGradient><linearGradient id=lk x1=0 y1=0 x2=0 y2=1><stop offset=0 stop-color="#3a6ea5"/><stop offset=1 stop-color="#16324f"/></linearGradient><radialGradient id=gl><stop offset=0 stop-color="#ffcf4a" stop-opacity=".8"/><stop offset=1 stop-color="#ffcf4a" stop-opacity="0"/></radialGradient></defs><rect width=1100 height=360 fill="url(#sky)"/><circle cx=820 cy=150 r=46 fill="#fff1b8" opacity=".9"/><g fill="#fff" opacity=".8"><circle cx=120 cy=40 r=1.6/><circle cx=300 cy=70 r=1.2/><circle cx=520 cy=30 r=1.5/><circle cx=980 cy=50 r=1.3/><circle cx=700 cy=60 r=1/></g><path d="M0 230 140 120 250 200 380 90 520 210 640 130 780 220 (555) 010-0100 230V360H0Z" fill="#5b3d6e" opacity=".85"/><path d="M0 250 180 170 330 240 470 160 640 250 (555) 010-0100 245 1100 205V360H0Z" fill="#3c2d55"/><rect y=262 width=1100 height=98 fill="url(#lk)"/><g stroke="#ffd27a" stroke-width="3" opacity=".5"><path d="M780 280h80M800 296h44M770 312h100"/></g><path d="M0 300C200 280 380 290 560 310S900 340 1100 300V360H0Z" fill="#203c22"/><g fill="#112a17"><path d="M505 320l18 -49.050000000000004 -10.799999999999999 0 9.0-32.699999999999996 -8.1 0 9.9-27.25 9.9 27.25-8.1 0 9.0 32.699999999999996-10.799999999999999 0 18 49.050000000000004z"/><path d="M495 305l26 -43.65 -15.6 0 13.0-29.099999999999998 -11.700000000000001 0 14.3-24.25 14.3 24.25-11.700000000000001 0 13.0 29.099999999999998-15.6 0 26 43.65z"/><path d="M623 325l18 -31.95 -10.799999999999999 0 9.0-21.3 -8.1 0 9.9-17.75 9.9 17.75-8.1 0 9.0 21.3-10.799999999999999 0 18 31.95z"/><path d="M559 318l19 -35.550000000000004 -11.4 0 9.5-23.7 -8.55 0 10.450000000000001-19.75 10.450000000000001 19.75-8.55 0 9.5 23.7-11.4 0 19 35.550000000000004z"/><path d="M88 310l19 -49.95 -11.4 0 9.5-33.3 -8.55 0 10.450000000000001-27.75 10.450000000000001 27.75-8.55 0 9.5 33.3-11.4 0 19 49.95z"/><path d="M109 320l21 -34.65 -12.6 0 10.5-23.099999999999998 -9.450000000000001 0 11.55-19.25 11.55 19.25-9.450000000000001 0 10.5 23.099999999999998-12.6 0 21 34.65z"/><path d="M455 314l21 -41.85 -12.6 0 10.5-27.9 -9.450000000000001 0 11.55-23.25 11.55 23.25-9.450000000000001 0 10.5 27.9-12.6 0 21 41.85z"/><path d="M2 322l20 -43.65 -12.0 0 10.0-29.099999999999998 -9.0 0 11.0-24.25 11.0 24.25-9.0 0 10.0 29.099999999999998-12.0 0 20 43.65z"/><path d="M144 306l18 -31.5 -10.799999999999999 0 9.0-21.0 -8.1 0 9.9-17.5 9.9 17.5-8.1 0 9.0 21.0-10.799999999999999 0 18 31.5z"/><path d="M52 315l25 -48.6 -15.0 0 12.5-32.4 -11.25 0 13.750000000000002-27.0 13.750000000000002 27.0-11.25 0 12.5 32.4-15.0 0 25 48.6z"/><path d="M31 307l19 -48.15 -11.4 0 9.5-32.1 -8.55 0 10.450000000000001-26.75 10.450000000000001 26.75-8.55 0 9.5 32.1-11.4 0 19 48.15z"/><path d="M52 325l21 -42.300000000000004 -12.6 0 10.5-28.2 -9.450000000000001 0 11.55-23.5 11.55 23.5-9.450000000000001 0 10.5 28.2-12.6 0 21 42.300000000000004z"/><path d="M652 324l25 -44.1 -15.0 0 12.5-29.4 -11.25 0 13.750000000000002-24.5 13.750000000000002 24.5-11.25 0 12.5 29.4-15.0 0 25 44.1z"/><path d="M965 328l20 -49.95 -12.0 0 10.0-33.3 -9.0 0 11.0-27.75 11.0 27.75-9.0 0 10.0 33.3-12.0 0 20 49.95z"/><path d="M547 324l16 -41.85 -9.6 0 8.0-27.9 -7.2 0 8.8-23.25 8.8 23.25-7.2 0 8.0 27.9-9.6 0 16 41.85z"/><path d="M1027 329l19 -51.75 -11.4 0 9.5-34.5 -8.55 0 10.450000000000001-28.75 10.450000000000001 28.75-8.55 0 9.5 34.5-11.4 0 19 51.75z"/><path d="M488 312l17 -33.75 -10.2 0 8.5-22.5 -7.65 0 9.350000000000001-18.75 9.350000000000001 18.75-7.65 0 8.5 22.5-10.2 0 17 33.75z"/><path d="M1072 318l23 -41.85 -13.799999999999999 0 11.5-27.9 -10.35 0 12.65-23.25 12.65 23.25-10.35 0 11.5 27.9-13.799999999999999 0 23 41.85z"/><path d="M946 308l18 -40.5 -10.799999999999999 0 9.0-27.0 -8.1 0 9.9-22.5 9.9 22.5-8.1 0 9.0 27.0-10.799999999999999 0 18 40.5z"/><path d="M598 307l18 -49.95 -10.799999999999999 0 9.0-33.3 -8.1 0 9.9-27.75 9.9 27.75-8.1 0 9.0 33.3-10.799999999999999 0 18 49.95z"/><path d="M468 324l22 -40.5 -13.2 0 11.0-27.0 -9.9 0 12.100000000000001-22.5 12.100000000000001 22.5-9.9 0 11.0 27.0-13.2 0 22 40.5z"/><path d="M949 308l16 -32.85 -9.6 0 8.0-21.9 -7.2 0 8.8-18.25 8.8 18.25-7.2 0 8.0 21.9-9.6 0 16 32.85z"/></g><path d="M190 318 250 238 310 318Z" fill="#ffd200" stroke="#7a0000" stroke-width="4"/><path d="M250 238 250 318M234 318 250 285 266 318" stroke="#7a0000" stroke-width="4" fill="#7a0000"/><circle cx=390 cy=312 r=60 fill="url(#gl)"/><g stroke="#5a3a1a" stroke-width="6" stroke-linecap=round><path d="M366 322 414 308M366 308 414 322"/></g><path d="M390 270c10 14 18 20 16 34a16 16 0 0 1-32 0c-1-10 8-16 16-34z" fill="#ff7a1a"/><path d="M390 290c5 7 8 10 7 16a7 7 0 0 1-14 0c0-5 4-8 7-16z" fill="#ffe04a"/><path d="M700 300c30 8 90 8 120 0-30 3-90 3-120 0z" fill="#b5651d"/></svg>'
DIV='<svg class=divider viewBox="0 0 1100 40" preserveAspectRatio="none" aria-hidden=true><path d="M0 40 60 22 90 30 150 8 210 30 260 18 330 34 400 12 470 30 540 6 610 28 680 16 750 32 820 10 890 30 960 18 1030 32 1100 14V40Z" fill="#ffd200"/><path d="M20 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M115 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M210 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M305 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M400 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M495 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M590 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M685 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M780 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M875 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M970 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/><path d="M1065 40l9-20-4 0 7-12-3 0 5-8 5 8-3 0 7 12-4 0 9 20z" fill="#7a0000"/></svg>'
def today():
    try:
        from zoneinfo import ZoneInfo; import datetime as _dt
        return _dt.datetime.now(ZoneInfo("America/New_York")).strftime("%m/%d/%Y")
    except Exception: return time.strftime("%m/%d/%Y")
BGS={"Home":"bashore-2026-02.jpg","About":"vac-2026-01.jpg","Meetings":"campout-2026-01.jpg","Upcoming Events":"vac-2026-03.jpg","Join / Contact":"bashore-2026-04.jpg","Adult Leaders":"vac-2026-03.jpg","Calendar":"vac-2026-03.jpg","Scribe's Notes":"campout-2026-01.jpg"}
SLIDES=["bashore-2026-02.jpg","vac-2026-01.jpg","campout-2026-01.jpg","bashore-2026-04.jpg","vac-2026-05.jpg"]
SLIDE_JS="""<script>(function(){if(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches)return;var b=document.querySelector(".bgph");if(!b)return;
window.addEventListener("load",function(){var L=[b],S=JSON.parse(b.dataset.slides||"[]");S.slice(1).forEach(function(u){var d=document.createElement("div");d.className="bgph bgs";d.setAttribute("aria-hidden","true");var im=new Image();im.onload=function(){d.style.backgroundImage="url('"+u+"')"};im.src=u;b.parentNode.insertBefore(d,b.nextSibling);L.push(d)});
var i=0;setInterval(function(){var n=(i+1)%L.length;if(n&&!L[n].style.backgroundImage)return;L[n].classList.add("vis");if(i)L[i].classList.remove("vis");i=n},7000)})})()</script>"""
def page(title,body,priv=False,icon="compass",app="",bcls=""):
    body=body.replace("<h2>","<h2>"+ICONS[icon])
    bg=BGS.get(title,"campout-2026-05.jpg"); bgu=f"{BASE}/photos/web/{bg}"
    slides=json.dumps([f"{BASE}/photos/web/{x}" for x in SLIDES]) if title=="Home" else "[]"
    bgdiv=f'<div class=bgph aria-hidden=true data-slides="{html.escape(slides)}" style="background-image:url(\'{bgu}\')"></div>'+(SLIDE_JS if title=="Home" else "")
    import simple_theme as _ST
    _ON=_ST.ON and (priv or "mauth" in bcls or " lp" in " "+bcls)  # 2026-11-11: public site keeps its original design (Unit Leader); simple theme only on leader pages
    if _ON: bgdiv=""  # 2026-11-11 simplify: solid background, no photo slideshow
    _pre="" if _ON else f'<link rel=preload as=image href="{bgu}">'
    nav="".join(f'<a{" class=cur aria-current=page" if _ON and t==title else ""} href="{BASE}{h}">{ICONS[i]}{t}</a>' for h,t,i in NAV)+(f'<a href="{BASE}/logout">Sign out</a>' if priv else "")
    return f"""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><link rel=icon type=image/png href="{BASE}/favicon.png">{_pre}<link rel=manifest href="{BASE}/manifest.webmanifest"><link rel=apple-touch-icon href="{BASE}/icons/apple-touch-icon-180.png"><meta name=theme-color content="#c8102e"><meta name=t456-base content="{BASE}"><meta name=apple-mobile-web-app-capable content=yes><meta name=mobile-web-app-capable content=yes><meta name=apple-mobile-web-app-title content="Troop 456"><meta name=apple-mobile-web-app-status-bar-style content=default><meta name=application-name content="Troop 456"><title>{title} – Troop 456</title><style>{CSS}{NOTES_CSS if priv else ""}{_ST.CSS if _ON else ""}</style></head>
<body{(' class="mapp '+bcls+'"') if app else ""}>{bgdiv}{app}<div class=frame><div class=wrap><header><img class=badge src="{BASE}/troop-badge.png" alt="Troop 456 Example Community badge"><h1><span>Troop 456, </span><span>Example Community</span><small class=hdate id=hdate>{today()}</small></h1><img src="{BASE}/logo.png" alt="Scouts BSA emblem"></header><nav>{nav}</nav><main>{body}</main>
{DIV}<footer>{"<details><summary>Scout Oath, Scout Law &amp; Outdoor Code</summary>" if _ON else ""}<div class=creed><div><h4>Scout Oath</h4><p class=oath>On my honor I will do my best to do my duty to God and my country and to obey the Scout Law; to help other people at all times; to keep myself physically strong, mentally awake, and morally straight.</p></div><div><h4>Scout Law</h4><p class=oath>A Scout is Trustworthy, Loyal, Helpful, Friendly, Courteous, Kind, Obedient, Cheerful, Thrifty, Brave, Clean, and Reverent.</p></div><div><h4>Outdoor Code</h4><p class=oath>As an American, I will do my best to: Be clean in my outdoor manners, Be careful with fire, Be considerate in the outdoors, and Be conservation minded.</p></div></div>{"</details>" if _ON else ""}Scouts BSA Troop 456 · Example Community, Anytown, USA · Example District, Example Area Council</footer></div></div><script>(function(){{try{{var sa=(window.matchMedia&&matchMedia("(display-mode: standalone)").matches)||navigator.standalone===true;
if(true||!sa||location.pathname.indexOf("{BASE}/leaders")===0||sessionStorage.getItem("t456_notnow"))return;
fetch("{BASE}/leaders/whoami",{{credentials:"same-origin",cache:"no-store"}}).then(function(r){{return r.ok?r.json():null}}).then(function(j){{if(!j||j.li)return;if(j.pending){{location.href="{BASE}/leaders/pending";return}}
var d=document.createElement("div");d.id="pwaw";d.setAttribute("role","dialog");d.setAttribute("aria-modal","true");d.setAttribute("aria-label","Welcome to Troop 456");
d.innerHTML='<div class="pw-in"><img src="{BASE}/troop-badge.png" alt=""><h2>Welcome to Troop 456</h2><p>Sign in for the troop calendar, RSVPs and member resources.</p><a class="pw-b" href="{BASE}/login?next=%2Fmembers%2Fcalendar%3Fsource%3Dpwa&amp;source=pwa">Sign in</a><a class="pw-b pw-2" href="{BASE}/leaders/request?source=pwa">Request an account</a><button type=button class="pw-n">Not now</button></div>';
d.querySelector(".pw-n").onclick=function(){{sessionStorage.setItem("t456_notnow","1");d.remove()}};document.body.appendChild(d);d.querySelector(".pw-b").focus()}}).catch(function(){{}})}}catch(e){{}}}})()</script><script>if("serviceWorker" in navigator)navigator.serviceWorker.register("{BASE}/sw.js",{{scope:"{BASE}/"}}).catch(function(){{}});</script><script>(function(){{var d=new Date(),p=function(n){{return(n<10?"0":"")+n}};document.getElementById("hdate").textContent=p(d.getMonth()+1)+"/"+p(d.getDate())+"/"+d.getFullYear()}})()</script>{_ST.SWITCH_JS if _ON else ""}</body></html>"""
EVENTS=[("Oct 16–18, 2026","Example District Fall Camporee, Example Park, Example City"),("Nov 7 & 14, 2026","Scouting for Food tagging/pickup, 9 AM Lion's Park (with Pack 123)"),("Nov 15, 2026","Day Hike, 10 AM Crow's Nest"),("Dec 4–6, 2026","Lock-In, Example Community Country Club"),("Jan 1, 2027","First Day Hike, Widewater State Park"),("Jan 15–17, 2027","Cabin Camping, Example Camp, Example Town"),("Feb 5–7, 2027","Camping, Example National Park"),("Mar 19–21, 2027","New Scout Campout, Example Camp, Anytown"),("Apr 9–11, 2027","Example District Camporee, Example Camp"),("Apr 27, 2027","Court of Honor"),("May 7–9, 2027","Example National Park"),("Jul 11–17, 2027","Summer Camp, Example Camp, Example Reservation USA"),("Late 2027","Troop 456 100th Anniversary, National Museum of the Marine Corps")]
def evtable(): return "<table><tr><th>Date</th><th>Event</th></tr>"+"".join(f"<tr><td>{d}</td><td>{e}</td></tr>" for d,e in EVENTS)+"</table><p><i>From the draft 2026–27 Year Long Plan; dates may change.</i></p>"
ICONS["book"]='<svg viewBox="0 0 24 24" class=ic aria-hidden=true fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/></svg>'
BINDER_CSS="""<style>.bgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:12px 0}.bcard{background:rgba(255,255,255,.55);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.7);border-radius:14px;padding:14px;box-shadow:0 4px 16px rgba(0,0,0,.18)}.bcard h3{margin:0 0 6px;color:#c8102e}.bdl{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}.bdl a{flex:1 1 140px;text-align:center;background:#c8102e;color:#ffd200;font-weight:bold;padding:12px;border-radius:10px;text-decoration:none;box-shadow:0 2px 0 #7a0000}.bdl a.alt{background:#ffd200;color:#7a0000}.bprev{display:flex;gap:12px;flex-wrap:wrap}.bprev img{width:calc(50% - 6px);min-width:140px;border-radius:8px;border:1px solid rgba(0,0,0,.2);background:#fff}.bcard ul{margin:6px 0;padding-left:20px}</style>"""
PUB={"/":("Home","""@@HERO@@<p class=herotxt>Adventure · Leadership · Service, since 1927</p><h2>Welcome to Troop 456!</h2><p>Scouts BSA Troop 456 has served Example Community and Example County for nearly 100 years, and we celebrate our centennial in 2027. The troop is run by its Scouts. They plan a campout or activity every month, earn merit badges, do service, and grow as leaders.</p>
@@CARDS@@<h2>Recent highlights</h2><ul><li>Trail's End Popcorn 2026: more than $25,000 sold, #3 in the Example District</li><li>Summer Camp 2026 at Bashore Scout Reservation: 40 merit badges earned</li><li>Fall campout at Example State Outdoor Center with a conservation service project</li><li>Led the Pack 123 Bike Rodeo and helped with community service projects</li></ul>"""),
"/about":("About","""<h2>About Troop 456</h2><p>Chartered by the <b>Community Charter Organization</b>, Troop 456 is part of the Example District of the Example Area Council. Scouts are organized into four patrols (Fox, Buffalo, Moose and Raccoon) and are led by an elected Patrol Leaders' Council.</p><p>Our year includes monthly campouts, a winter lock-in, district camporees, a week of summer camp, Courts of Honor, and service to the community. A high-adventure trip to Iceland is planned for 2028–29.</p><h2>Adult Leadership</h2><p>Troop 456 is guided by a Scoutmaster and trained, registered adult volunteers who are all Youth Protection trained.</p>"""),
"/meetings":("Meetings","""<h2>Meeting Information</h2><p><b>When:</b> Tuesday evenings, 7:30 PM (during the school year)<br><b>Where:</b> Community Hall, Example Community, Anytown, USA</p><p>Bring your Scout handbook and wear the Field uniform (Class A) unless you're told otherwise. Check the Members area for each week's plan.</p>"""),
"/events":("Upcoming Events","<h2>Upcoming Events</h2>"+evtable()),
"/binder":("Grubmaster Binder",BINDER_CSS+"""<p class=bback><a href="@@B@@/library">&larr; Back to Library</a></p><h2>Grubmaster &amp; Quartermaster Patrol Box Binder</h2><p>Every Troop 456 patrol box carries a binder that helps the Grubmaster plan meals and shop, and helps the Quartermaster keep the patrol box stocked and checked in. Here is the blank template for any patrol, Scout or family to download and print.</p><div class=bcard><h3>Download the blank template</h3><p>17 printable Letter pages. It lists roles only, with blank write-in lines.</p><div class=bdl><a href="@@B@@/binder/T456_Patrol_Template_Grubmaster_QM_Binder.pdf?v=2" download>Download PDF</a><a class=alt href="@@B@@/binder/T456_Patrol_Template_Grubmaster_QM_Binder.docx?v=2" download>Download Word (DOCX)</a></div></div><div class=bgrid><div class=bcard><h3>What's inside</h3><ul><li>Cover with patrol roles and a write-in roster</li><li>How to use the binder: roles, the campout cycle and reimbursement</li><li>Patrol box equipment checklist and staples list</li><li>End-of-campout inventory sheets</li><li>Shopping and restock lists</li><li>Meal planning worksheets and menu planner</li><li>Duty roster</li></ul></div><div class=bcard><h3>The Golden Rule</h3><p>Do the inventory at the END of every campout, BEFORE the patrol box is closed and stowed in the trailer. No signed inventory sheet means the box isn't done.</p><p>The physical binder lives in the patrol box in the trailer, or with the Quartermaster.</p></div></div><h3 style="color:#7a0000">Patrol binders</h3><div class=bgrid><div class=bcard><h3>Buffalo Patrol</h3><p>Same binder with the patrol name filled in. Roster lines are blank.</p><div class=bdl><a href="@@B@@/binder/T456_Buffalo_Patrol_Grubmaster_QM_Binder.pdf?v=2" download>PDF</a><a class=alt href="@@B@@/binder/T456_Buffalo_Patrol_Grubmaster_QM_Binder.docx?v=2" download>DOCX</a></div></div><div class=bcard><h3>Fox Patrol</h3><p>Same binder with the patrol name filled in. Roster lines are blank.</p><div class=bdl><a href="@@B@@/binder/T456_Fox_Patrol_Grubmaster_QM_Binder.pdf?v=2" download>PDF</a><a class=alt href="@@B@@/binder/T456_Fox_Patrol_Grubmaster_QM_Binder.docx?v=2" download>DOCX</a></div></div><div class=bcard><h3>Moose Patrol</h3><p>Same binder with the patrol name filled in. Roster lines are blank.</p><div class=bdl><a href="@@B@@/binder/T456_Moose_Patrol_Grubmaster_QM_Binder.pdf?v=2" download>PDF</a><a class=alt href="@@B@@/binder/T456_Moose_Patrol_Grubmaster_QM_Binder.docx?v=2" download>DOCX</a></div></div><div class=bcard><h3>Raccoon Patrol</h3><p>Same binder with the patrol name filled in. Roster lines are blank.</p><div class=bdl><a href="@@B@@/binder/T456_Raccoon_Patrol_Grubmaster_QM_Binder.pdf?v=2" download>PDF</a><a class=alt href="@@B@@/binder/T456_Raccoon_Patrol_Grubmaster_QM_Binder.docx?v=2" download>DOCX</a></div></div></div><div class=bcard><h3>Preview</h3><div class=bprev><img src="@@B@@/binder/template-cover.png" alt="Binder cover page preview" loading=lazy><img src="@@B@@/binder/template-inventory.png" alt="End-of-campout inventory page preview" loading=lazy></div></div>"""),
"/privacy":("Privacy Policy","""<h2>Troop 456 Scout Portal: Privacy Policy</h2><p><i>Effective November 1, 2026</i></p>
<p>This policy covers the Troop 456 Scout Portal at example.org/scouts/ and the <b>Troop 456</b> iPhone app, which shows that same portal. Scouts BSA Troop 456 (Example Community, Anytown, USA) runs both as a volunteer unit tool. Unit Member is the site administrator.</p>
<h3>What we use</h3><ul>
<li><b>Shared troop password.</b> Scouts and families sign in with one password shared within the troop. We do not create a separate account, email or password for each Scout.</li>
<li><b>"Who am I" reminder.</b> After sign-in, a Scout picks their name. A cookie on that device remembers the choice for about 30 days, so the portal opens to their own page.</li>
<li><b>Advancement and patrol information.</b> Ranks, merit badges and patrol lists come from the troop's own Scoutbook exports and are stored on troop-run servers. They are shown only to signed-in troop members.</li>
</ul>
<p>Looking at a patrolmate's advancement only lasts for that visit. It does not change the saved "who am I" choice.</p>
<h3>What we don't do</h3><ul><li>No ads and no ad tracking.</li><li>We never sell or rent any information.</li><li>We do not collect Scouts' phone numbers, home addresses, locations, photos or contacts through the app.</li><li>No third-party analytics in the app.</li></ul>
<h3>Kids and parents</h3><p>Scouts under 13 may use the portal. Parents and guardians manage the device. To clear a remembered Scout, tap <b>Change scout</b> in the portal, or clear the site data in Safari or your browser settings. Deleting the iPhone app also clears it. Links that leave the portal in the app sit behind a parent check.</p>
<h3>Questions or requests</h3><p>Parents and guardians can ask us to review, correct or remove a Scout's information shown in the portal. Talk to the Scoutmaster or Committee Chair at a Tuesday 7:30 PM meeting at Community Hall, or reach us through the <a href="@@B@@/join">Join / Contact</a> page.</p>
<h3>Changes</h3><p>If this policy changes, we will update this page and its effective date.</p>"""),
"/join":("Join / Contact","""<h2>Join Troop 456</h2><p>Troop 456 is a Scouts BSA troop for boys ages 11–17. New Scouts are always welcome! Come visit a Tuesday meeting at Community Hall. No appointment needed!</p><p>Dues: $120/year ($30/quarter).</p><h2>Contact</h2><p>Want to learn more or schedule a visit? The best way to reach our Scoutmaster is to stop by a Tuesday 7:30 PM meeting at the Community Hall, or send a request through BeAScout.org (below), and a troop leader will get back to you.</p><p>Join online: <a href="https://beascout.scouting.org/units/b5d8c9b0-15dd-4724-a8da-99c24bb479bc" target="_blank" rel="noopener">Troop 456 on BeAScout.org</a></p>""")}
PICON={"/privacy":"lock","/binder":"book","/library":"book","/counselors":"compass","/scribe":"book","/":"tent","/about":"compass","/meetings":"campfire","/events":"calendar","/join":"backpack"}
CARDS="<div class=cards>"+"".join(f"<div class=card>{ICONS[i]}<h3>{t}</h3><p>{d}</p></div>" for i,t,d in [("tent","Camping","A campout or activity every month: cabins, backpacking, camporees and summer camp."),("hands","Service","Scouting for Food, conservation projects, and helping our Example Community neighbors."),("badge","Advancement","Rank advancement from Scout to Eagle, plus 40 merit badges at summer camp alone."),("canoe","High Adventure","Kayaking, Example Mountains hikes, and a trip to Iceland planned for 2028–29.")])+"</div>"
PHOTOS=os.path.join(D,"photos")
def captions():
    out=[]
    try:
        for ln in open(os.path.join(PHOTOS,"captions.txt"),encoding="utf-8"):
            p=[x.strip() for x in ln.split("|")]
            if len(p)==4 and os.path.isfile(os.path.join(PHOTOS,"thumbs",p[0])): out.append(p)
    except OSError: pass
    return out
def gallery():
    cs=captions()
    if not cs: return '<h2>Photo Gallery</h2><div class=gallery>'+"".join(f'<div class=ph>{ICONS["camera"]}</div>' for _ in range(4))+'</div><p><i>Photos from our adventures are coming soon.</i></p>'
    groups={}
    for f,ev,dt,de in cs: groups.setdefault((ev,dt),[]).append((f,de))
    h='<h2>Photo Gallery</h2>'
    for (ev,dt),items in groups.items():
        h+=f'<h3 class=evt>{html.escape(ev)} <small>{html.escape(dt)}</small></h3><div class=gallery>'
        for f,de in items:
            q=urllib.parse.quote(f); c=html.escape(f"{de} ({ev}, {dt})",quote=True)
            h+=f'<a class=lb href="{BASE}/photos/web/{q}" data-cap="{c}"><img loading=lazy src="{BASE}/photos/thumbs/{q}" alt="{html.escape(de,quote=True)}"><span>{html.escape(de)}</span></a>'
        h+='</div>'
    return h+LIGHTBOX
LIGHTBOX="""<div id=lbx onclick="this.hidden=true" hidden><img alt=""><p></p></div><script>
document.querySelectorAll('a.lb').forEach(a=>a.onclick=e=>{e.preventDefault();const b=document.getElementById('lbx');b.querySelector('img').src=a.href;b.querySelector('img').alt=a.dataset.cap;b.querySelector('p').textContent=a.dataset.cap;b.hidden=false});
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.getElementById('lbx').hidden=true});</script>"""
HEROPHOTO="bashore-2026-02.jpg"
def herohtml():
    if os.path.isfile(os.path.join(PHOTOS,"web",HEROPHOTO)):
        return f'<div class=herogrid>{HERO}<figure class=herophoto><img src="{BASE}/photos/web/{HEROPHOTO}" alt="Troop 456 Scouts gathered on the field at summer camp"><figcaption>Troop 456 at Bashore Scout Reservation summer camp, July 2026</figcaption></figure></div>'
    return HERO
def teaser():
    cs=captions()
    if not cs: return gallery()
    pick=[c for c in cs if c[0]!=HEROPHOTO][::3][:6]
    g="".join(f'<a class=lb href="{BASE}/photos/web/{urllib.parse.quote(f)}" data-cap="{html.escape(f"{de} ({ev}, {dt})",quote=True)}"><img loading=lazy src="{BASE}/photos/thumbs/{urllib.parse.quote(f)}" alt="{html.escape(de,quote=True)}"><span>{html.escape(de)}</span></a>' for f,ev,dt,de in pick)
    return f'<h2>Photo Gallery</h2><div class="gallery teaser">{g}</div><p class=more><a class=btn href="{BASE}/photos">{ICONS["camera"]}See all {len(cs)} photos</a></p>'+LIGHTBOX
# ---- Scribe's Corner: add one entry per monthly issue (newest first). html = article body; pdf = file in public/scribe/
SCRIBE_ISSUES=[
 {"slug":"2026-10","month":"October 2026","title":"Troop 456 - October Article","byline":"Scout W., Troop 456 Scribe","pdf":"T456_Scribe_Newsletter_2026-10.pdf","community_news":True,
  "html":"""<h3>Facts and Events</h3><p>Troop 456 is the community's local Scout troop. We have almost 30 Scouts and meet weekly on Tuesdays at the Community Hall.</p><p>Troop 456 does many service projects in our community. Recently, Scouts spread mulch at the preschool. We also did a mulch service project at the Example State Outdoor Center during one of our campouts. Other service projects we do include food drives, helping at community events, planting flags for Memorial Day at the local veterans cemetery, and helping community food pantries.</p><p>The troop also relies on fundraising. Scouts raise money by selling lemonade, popcorn, and other products. Fundraising helps each Scout pay their way for camps and other Scouting adventures. It also helps the troop pay for and maintain equipment that everyone uses, such as our trailer and troop tents.</p>
<h3>Recent Summer Camp Trip</h3><p>Almost 20 Scouts attended summer camp at Bashore Scout Reserve. Most Scouts worked on about three to four merit badges, along with other camp activities and adventures.</p>
<h3>Interesting Facts</h3><p>This most recent summer camp was one of the best the troop has had because we had the largest number of Scouts attend that we have had in a while.</p><p>The best part of the troop is the leadership experience and getting to experience each level of leadership. You get to make new friends, have fun, and learn.</p>
<h3>What We Get to Learn and Do</h3><ul><li><b>We learn how to be good citizens and leaders.</b> We do merit badges, which help you move up through certain ranks - or, if you're Gen Z, help you "level up." There are different ranks and leadership positions that give Scouts opportunities to learn how to lead.</li><li><b>We do community service.</b> We participate in food drives, help at community events, plant flags for Memorial Day at the local veterans cemetery, and help community food pantries.</li><li><b>We go on campouts.</b> We learn outdoor survival skills, the Outdoor Code, how to respect wildlife, and the essential items and skills we need for outdoor activities.</li></ul>
<h3>The Details</h3><p>To go further into how the troop works and runs, the troop works with different levels of leadership. There are different patrols that create smaller groups within the bigger troop so each group can work together.</p><p>For example, one patrol can work on a specific merit badge while another patrol can work on something different. The Senior Patrol Leader and other youth leaders help run the meetings, while the Troop Guide can provide advice to Scouts and patrols as they learn to work independently.</p>"""},
]
SCRIBE_CSS="""<style>.art{background:rgba(255,255,255,.6);-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);border:1px solid rgba(255,255,255,.7);border-radius:14px;padding:16px 18px;box-shadow:0 4px 16px rgba(0,0,0,.18);line-height:1.55}.art h3{color:#c8102e;margin:16px 0 6px}.art .by{text-align:right;font-style:italic;margin-top:14px}.kick{font-size:.85em;font-weight:bold;letter-spacing:.06em;text-transform:uppercase;color:#7a0000;margin:0}.gz{background:rgba(255,210,0,.35);border-left:5px solid #ffd200;border-radius:8px;padding:8px 12px;margin:10px 0}.arch{list-style:none;padding:0;margin:8px 0}.arch li{padding:8px 0;border-bottom:1px solid rgba(0,0,0,.12)}.arch li:last-child{border:0}.bback a{font-weight:bold;color:#c8102e}.lcard{display:flex;flex-direction:column}.lcard p{flex:1}.lcard .bdl a{flex:1 1 100px;padding:10px}.ext{font-size:.8em;opacity:.8}</style>"""
def _scr_items(cat):
    try:
        import leaders as _L; return _L.scr_public().get(cat,[])
    except Exception: return []
def _scr_lis(cat):
    out=""
    for r in _scr_items(cat):
        import datetime
        try: d=datetime.date.fromisoformat(r["date"]).strftime("%B %-d, %Y")
        except Exception: d=r["date"]
        ext=os.path.splitext(r["filename"])[1].lower().strip(".").upper(); ext="Word" if ext=="DOCX" else ext
        ds=f' <span style="opacity:.8">({html.escape(r["descr"])})</span>' if r["descr"] else ""
        out+=f'<li><a href="{BASE}/scribe/files/{r["id"]}/{urllib.parse.quote(r["filename"])}" target=_blank rel=noopener><b>{html.escape(d)}</b></a>: {html.escape(r["title"])} ({ext}){ds}</li>'
    return out
def _scr_card(cat):
    li=_scr_lis(cat)
    return f'<div class=bcard><h3>{html.escape(cat)}</h3><ul class=arch>{li}</ul></div>' if li else ""
def scribe_page(slug=None):
    iss=next((i for i in SCRIBE_ISSUES if i["slug"]==slug),None) if slug else SCRIBE_ISSUES[0]
    if not iss: return None
    gz='<p class=gz>This article also appears in the <b>Community Newsletter</b>, the Example Community community magazine.</p>' if iss.get("community_news") else ""
    arch="".join(f'<li><a href="{BASE}/scribe/{i["slug"]}"><b>{html.escape(i["month"])}</b></a>: {html.escape(i["title"])}'+(' <i>(showing)</i>' if i is iss else "")+'</li>' for i in SCRIBE_ISSUES)
    return BINDER_CSS+SCRIBE_CSS+f'<p class=bback><a href="{BASE}/library">&larr; Library</a></p><h2>Scribe\'s Corner</h2><p>Every month the Troop 456 Scribe writes about what the troop has been up to.</p><p class=kick>{html.escape(iss["month"])} newsletter</p><article class=art><h2 style="margin-top:4px">{html.escape(iss["title"])}</h2>{iss["html"]}<p class=by>{html.escape(iss["byline"])}</p></article>{gz}<div class=bdl><a href="{BASE}/scribe/{iss["pdf"]}" download>Download PDF</a></div>{_scr_card("PLC Notes")}<div class=bcard><h3>Newsletter archive</h3><ul class=arch>{arch}{_scr_lis("Newsletter")}</ul></div>{_scr_card("Other")}'
def scribe_banner():
    i=SCRIBE_ISSUES[0]
    return f'<a class=sbanner href="{BASE}/scribe"><span>&#128240; New from our Scribe:</span> <b>{html.escape(i["month"])} Newsletter</b>, <u>read it</u> &rarr;</a>'
LIB_EXT=[("Scouts BSA Handbook","The official Scouts BSA Handbook, 14th Edition, and other youth publications from Scouting America.","https://www.scouting.org/programs/scouts-bsa/resources/publications/","scouting.org"),
 ("Guide to Safe Scouting","Scouting America's health and safety policies for every troop activity.","https://www.scouting.org/health-and-safety/gss/","scouting.org"),
 ("Annual Health &amp; Medical Record","The medical form (Parts A, B and C) every Scout needs for campouts and summer camp.","https://www.scouting.org/health-and-safety/ahmr/","scouting.org"),
 ("Outdoor Code &amp; Leave No Trace","How Scouts care for the outdoors: the Outdoor Code and Leave No Trace.","https://www.scouting.org/outdoor-programs/outdoor-ethics/","scouting.org"),
 ("Leave No Trace: 7 Principles","The seven Leave No Trace principles, from the Leave No Trace Center.","https://lnt.org/why/7-principles/","lnt.org"),
 ("Troop 456 on BeAScout","Our official troop listing. Request info or apply online.","https://beascout.scouting.org/units/b5d8c9b0-15dd-4724-a8da-99c24bb479bc","beascout.scouting.org")]

EAGLE_MB=["Camping","Citizenship in Society","Citizenship in the Community","Citizenship in the Nation","Citizenship in the World","Communication","Cooking","Environmental Science","Sustainability","Family Life","First Aid","Personal Fitness","Personal Management","Emergency Preparedness","Lifesaving","Swimming","Hiking","Cycling"]
def troop_counselors():
    """Troop MBC list for the public page. Driven by mbc_counselors.csv (merged into members.db) so it cannot drift from /scouts and /leaders."""
    out=[]
    try:
        import app as A
        with A.db() as c:
            rows=c.execute("SELECT l.name, m.badge FROM mbc m JOIN mleaders l ON l.id=m.leader_id").fetchall()
        by={}
        for name,badge in rows:
            by.setdefault(name,[]).append(badge)
        out=[{"name":n,"badges":sorted(set(bs), key=str.lower)} for n,bs in by.items()]
    except Exception:
        out=[]
    if not out:
        # fallback: the same seed CSV the daily rebuild and leader merge use
        import csv as _csv
        seed=os.path.join(D,"data","seed","mbc_counselors.csv")
        if os.path.isfile(seed):
            for r in _csv.DictReader(open(seed,encoding="utf-8-sig")):
                if (r.get("t456_adult") or "").strip().lower() not in ("yes","y","true","1"): continue
                out.append({"name":r["counselor"],"badges":sorted((b.strip() for b in (r.get("badges") or "").split(";") if b.strip()), key=str.lower)})
    out.sort(key=lambda c: (c["name"].split()[-1].lower(), c["name"].lower()))
    return out
def counselors_asof():
    try:
        import app as A, re, datetime
        with A.db() as c:
            r=c.execute("SELECT fname FROM sbdata WHERE kind='mbcarea'").fetchone()
        m=re.search(r"(20\d{6})",r[0] or "") if r else None
        if m:
            d=datetime.datetime.strptime(m.group(1),"%Y%m%d")
            return f"{d.strftime('%b')} {d.day}, {d.year}"
    except Exception: pass
    return "Nov 16, 2026"
def counselors_page():
    tc=troop_counselors()
    lname=lambda n:(n.split()[-1].lower(), n.lower())
    byb={}
    for c in tc:
        for b in c["badges"]:
            byb.setdefault(b,[]).append(c["name"])
    def names(b): return ", ".join(sorted(byb.get(b,[]), key=lname))
    lis="".join(f"<li><b>{html.escape(b)}</b> — {html.escape(names(b))}</li>" for b in sorted(byb, key=str.lower))
    eg=[b for b in EAGLE_MB if b in byb]
    elis="".join(f"<li><b>{html.escape(b)}</b> — {html.escape(names(b))}</li>" for b in eg)
    byp="".join(f"<li><b>{html.escape(c['name'])}</b> — {html.escape(', '.join(c['badges']))}</li>" for c in tc)
    return f"""<h2>Merit Badge Counselors</h2>
<p>Troop 456 adults registered as merit badge counselors. Talk to the Scoutmaster for a signed blue card, then contact the counselor through the troop. Contact details are not listed here.</p>
<div class=box>
<h3>By badge</h3>
<ul>{lis or "<li>No troop counselors recorded yet.</li>"}</ul>
</div>
<div class=box>
<h3>Eagle-required badges with a troop counselor ({len(eg)})</h3>
<ul>{elis or "<li>None listed yet.</li>"}</ul>
</div>
<div class=box>
<h3>By counselor ({len(tc)})</h3>
<ul>{byp or "<li>No troop counselors recorded yet.</li>"}</ul>
</div>
<p style="font-size:.92em">This list is kept in sync with the Scout Portal and the leader portal, from the troop counselor roster (including Scoutbook counselor search as of {html.escape(counselors_asof())}). Need a badge that is not listed? The Scoutmaster can help find a district counselor.</p>"""
def library_page():
    B=BASE
    def card(t,d,links): return f'<div class="bcard lcard"><h3>{t}</h3><p>{d}</p><div class=bdl>{links}</div></div>'
    i=SCRIBE_ISSUES[0]
    def pdf(fn,v=""): return f'<a href="{B}/library/{fn}{v}" download>PDF</a>'
    qmd='''<div class="bcard lcard qmd"><h3>Quartermaster duties</h3><p>The patrol Quartermaster keeps the patrol's gear ready for the next outing. After every campout:</p><ul>
<li><b>Dry the tents.</b> Set them up or hang them to dry at home within a day or two. Never store a tent wet.</li>
<li><b>Clean the coolers and water jugs.</b> Wash, rinse and leave them open to air-dry.</li>
<li><b>Dry and fold the tarps,</b> and shake out ground cloths.</li>
<li><b>Count the patrol box</b> with the Quartermaster Inventory form before it's closed, and add LOW or OUT staples to the shopping list.</li>
<li><b>Return borrowed items.</b> Log anything going home on the Gear Sign-Out Sheet, and bring it back by the due date.</li>
<li><b>Report damage</b> or missing gear to the troop Quartermaster or a leader right away, so it can be fixed before the next trip.</li></ul>
<p>The physical binder lives in the patrol box in the trailer, or with the Quartermaster.</p></div>'''
    qm=qmd
    qm+=card("Grubmaster &amp; QM Patrol Binder","The complete 17-page patrol box binder: roles, checklists, inventory, staples, shopping, meal planning and duty roster. Blank template plus Buffalo, Fox, Moose and Raccoon versions.",f'<a href="{B}/binder">Open</a><a class=alt href="{B}/binder/T456_Patrol_Template_Grubmaster_QM_Binder.pdf?v=2" download>Template PDF</a>')
    qm+=card("Gear Sign-Out Sheet","1 page: a blank log for troop gear going home after a campout (item, taken by, reason, date out, due back, returned, condition, initials). Gear tracking is on paper.",pdf("T456_Gear_Sign_Out_Sheet.pdf"))
    qm+=card("Quartermaster Inventory Form","1 page: <b>Quartermaster Inventory</b>, the end-of-campout patrol box count (count, clean, broken or missing, restock) with sign-off lines.",pdf("T456_Quartermaster_Inventory_Form.pdf","?v=2"))
    qm+=card("Equipment Checklist","2 pages: patrol box equipment by category (cooking, cleanup, camp &amp; safety) with target quantity and check out / check in columns.",pdf("T456_Equipment_Checklist.pdf"))
    qm+=card("Staples List","1 page: shelf-stable food and kitchen supplies, marked OK, Low or Out after each campout. Perishables go on the shopping list.",pdf("T456_Staples_List.pdf"))
    qm+=card("Meal Planning &amp; Menu Worksheet","2 pages. Page 1: <b>Meal Planning Worksheet</b> (menu, ingredients and cooking method for each meal). Page 2: <b>Menu Planner</b> (the final Friday-to-Sunday menu to post at the patrol kitchen).",pdf("T456_Meal_Planning_and_Menu_Worksheet.pdf","?v=2"))
    news=card("Scribe's Corner","The troop newsletter by our Scribe. Latest: "+html.escape(i["month"])+".",f'<a href="{B}/scribe">Read</a><a class=alt href="{B}/scribe/{i["pdf"]}" download>PDF</a>')
    news+=card("Scribe's Notes","Notes from Patrol Leaders' Council and troop meetings, posted by our Scribe.",f'<a href="{B}/notes">Read</a>')
    news+=card("Troop Calendar","Meetings, campouts and service projects. Subscribe in your phone's calendar. RSVP in the Stack App.",f'<a href="{B}/calendar">Open</a><a class=alt href="{B}/calendar.ics">Subscribe (.ics)</a>')
    news+=card("Merit Badge Counselors","Troop 456 adults who counsel merit badges, listed by badge and by person. Contact counselors through the Scoutmaster.",f'<a href="{B}/counselors">Open</a>')
    ext="".join(card(t,d,f'<a href="{u}" target=_blank rel=noopener>Visit <span class=ext>({h}) &#8599;</span></a>') for t,d,u,h in LIB_EXT)
    return BINDER_CSS+SCRIBE_CSS+'<style>.qmd ul{margin:6px 0 8px;padding-left:20px}.qmd li{margin:3px 0}.qmd{grid-column:1/-1}</style>'+f'<h2>Troop Library</h2><p>Forms, guides and links for Scouts and families. Troop forms are blank and printable.</p><h3 style="color:#7a0000">Quartermaster</h3><div class=bgrid>{qm}</div><h3 style="color:#7a0000">Newsletter, notes &amp; calendar</h3><div class=bgrid>{news}</div><h3 style="color:#7a0000">Official Scouting resources</h3><div class=bgrid>{ext}</div>'
def home(): return PUB["/"][1].replace("@@HERO@@",herohtml()+scribe_banner()).replace("@@CARDS@@",CARDS)+'<section id=photos>'+gallery()+'</section>'
def rows(f):
    with open(os.path.join(D,"data",f),newline="") as fh: return [{k.strip():v for k,v in r.items()} for r in csv.DictReader(fh)]
def private_body(owner="",flt="PLC",msg=""): return ""  # members roster/directory removed 2026-10-20
def sign(v): return v+"."+hmac.new(KEY,v.encode(),hashlib.sha256).hexdigest()
def valid(c):
    try: v,_=c.rsplit(".",1); return hmac.compare_digest(sign(v),c) and int(v)>time.time()
    except Exception: return False
LOGIN='<h2>Members Sign-In</h2><form method=post action={b}/login><input type=password name=pw placeholder=Password autofocus> <button>Sign in</button></form>{m}'

# ---------------- Scribe's Notes (members only) ----------------
import json, re as _re, threading as _th
from email.parser import BytesParser
from email.policy import HTTP as _HTTP
NOTES_DIR=os.path.join(D,"data","notes"); NOTES_IDX=os.path.join(NOTES_DIR,"index.json"); _NLOCK=_th.Lock()
NOTE_TYPES=["PLC","Troop Meeting","Committee","Other"]
NOTE_EXT={".pdf":"application/pdf",".docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document",".txt":"text/plain; charset=utf-8",".md":"text/plain; charset=utf-8",".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png"}
INLINE_OK={".pdf",".txt",".md",".jpg",".jpeg",".png"}
MAX_UP=10*1024*1024
SCRIBE_PW=os.environ.get("SCRIBE_PASSWORD",""); ADMIN_PW=os.environ.get("ADMIN_PASSWORD","")
SECURE="" if HOST in ("127.0.0.1","localhost","::1") else " Secure;"
def _load():
    try: return json.load(open(NOTES_IDX))
    except (OSError,ValueError): return []
def _save(n):
    os.makedirs(NOTES_DIR,mode=0o700,exist_ok=True); tmp=NOTES_IDX+".tmp"
    with open(tmp,"w") as f: json.dump(n,f,indent=1)
    os.chmod(tmp,0o600); os.replace(tmp,NOTES_IDX)
def safe_name(n):
    n=os.path.basename(n.replace("\\","/")); n=_re.sub(r"[^A-Za-z0-9._ -]","_",n).strip(" .")[:100]
    return n or "file"
def csrf_for(owner): return hmac.new(KEY,b"csrf:"+owner.encode(),hashlib.sha256).hexdigest()[:32]
def parse_multipart(headers,body):
    msg=BytesParser(policy=_HTTP).parsebytes(b"Content-Type: "+headers.get("Content-Type","").encode()+b"\r\nMIME-Version: 1.0\r\n\r\n"+body)
    fields,files={},{}
    if not msg.is_multipart(): return fields,files
    for part in msg.iter_parts():
        name=part.get_param("name",header="content-disposition"); fn=part.get_filename()
        data=part.get_payload(decode=True) or b""
        if not name: continue
        if fn is not None: files[name]=(fn,data)
        else: fields[name]=data.decode("utf-8","replace")
    return fields,files
def notes_html(owner,flt,msg="",admin=False):
    ns=sorted(_load(),key=lambda n:(n["date"],n["created"]),reverse=True)
    tabs="".join(f'<a class="tab{" on" if (flt or "All")==t else ""}" href="{BASE}/leaders/notes?type={urllib.parse.quote(t)}">{t}</a>' for t in ["PLC","All"]+NOTE_TYPES[1:])
    if flt and flt!="All": ns=[n for n in ns if n["type"]==flt]
    tok=csrf_for(owner); opts="".join(f"<option>{t}</option>" for t in NOTE_TYPES)
    sp='<label>Scribe password <input type=password name=scribe_pw required></label>' if SCRIBE_PW else ""
    form=f"""<details class=upl{' open' if msg else ''}><summary>+ Add notes</summary><form method=post action="{BASE}/leaders/notes" enctype="multipart/form-data">
<input type=hidden name=csrf value="{tok}"><label>Meeting type <select name=type>{opts}</select></label>
<label>Meeting date <input type=date name=date required></label><label>Title <input name=title maxlength=120 required></label>
<label>Notes <textarea name=text rows=6 maxlength=20000 placeholder="Optional typed notes"></textarea></label>
<label>File (PDF, DOCX, TXT, MD, JPG, PNG; up to 10 MB) <input type=file name=file accept=".pdf,.docx,.txt,.md,.jpg,.jpeg,.png"></label>{sp}<button>Upload notes</button></form></details>"""
    rows=""
    for n in ns:
        f=""
        if n.get("stored"):
            ext=os.path.splitext(n["stored"])[1]
            v=f' <a href="{BASE}/leaders/notes/{n["id"]}/file?inline=1" target=_blank rel=noopener>View</a> ·' if ext in INLINE_OK else ""
            f=f'<div class=nf>📎 {html.escape(n["filename"])} ({n["size"]//1024+1} KB) ·{v} <a href="{BASE}/leaders/notes/{n["id"]}/file">Download</a></div>'
        t=f'<details><summary>Typed notes</summary><pre class=nt>{html.escape(n["text"])}</pre></details>' if n.get("text") else ""
        can=n.get("owner")==owner or ADMIN_PW or admin
        ap='<input type=password name=admin_pw placeholder="Admin password" size=12> ' if (n.get("owner")!=owner and ADMIN_PW and not admin) else ""
        d=f'<form method=post action="{BASE}/leaders/notes/{n["id"]}/delete" onsubmit="return confirm(\'Delete this note?\')" class=del><input type=hidden name=csrf value="{tok}">{ap}<button>Delete</button></form>' if can else ""
        rows+=f'<div class=note><div class=nh><span class="nb nb{NOTE_TYPES.index(n["type"])}">{html.escape(n["type"])}</span> <b>{html.escape(n["title"])}</b> <span class=nd>{html.escape(n["date"])}</span></div>{t}{f}{d}</div>'
    return f'<section id=notes><h2>Scribe\'s Notes</h2><p style="font-size:.9em">PLC, Troop Meeting and Other notes also appear on the public <a href="{BASE}/notes">Scribe\'s Notes</a> page, so use first names and last initials only. <b>Committee</b> notes stay leader-only.</p>{msg}<div class=tabs>{tabs}</div>{form}{rows or "<p><i>No notes yet.</i></p>"}</section>'
NOTES_CSS="""#notes .tabs{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.tab{padding:7px 14px;border-radius:20px;background:#fff;border:2px solid #c8102e;color:#c8102e;text-decoration:none;font-weight:bold}.tab.on{background:#c8102e;color:#ffd200}.tabs .tab:first-child{font-size:1.08em}
.upl{background:#fff;border:2px dashed #c8102e;border-radius:8px;padding:8px 12px;margin:8px 0}.upl summary{cursor:pointer;font-weight:bold;color:#c8102e}.upl label{display:block;margin:8px 0;font-weight:bold;font-size:.95em}.upl input:not([type=hidden]),.upl select,.upl textarea{display:block;width:100%;font:inherit;padding:8px;border:1px solid #bbb;border-radius:6px;margin-top:3px}
.note{background:#fff;border:1px solid #e5d27a;border-left:6px solid #c8102e;border-radius:6px;padding:8px 12px;margin:8px 0}.nd{color:#666;font-size:.9em}.nb{color:#fff;border-radius:4px;padding:2px 7px;font-size:.8em;font-weight:bold}.nb0{background:#c8102e}.nb1{background:#1d5e9e}.nb2{background:#3a7d3a}.nb3{background:#666}
.nt{white-space:pre-wrap;font-family:inherit;background:#fffbe8;padding:8px;border-radius:4px}.nf{margin-top:4px}.del{margin-top:6px}.del button{width:auto;background:#fff;color:#a0001c;border:1px solid #a0001c;padding:4px 10px;font-size:13px;margin:0}.okmsg{background:#e6f4e6;border:1px solid #3a7d3a;padding:6px 10px;border-radius:6px}.errmsg{background:#fde8e8;border:1px solid #a0001c;padding:6px 10px;border-radius:6px}"""
class H(BaseHTTPRequestHandler):
    def parse_request(s):
        ok=BaseHTTPRequestHandler.parse_request(s)
        if ok: _set_base(s.headers,BASE._d)
        return ok
    def send(s,code,body,ct="text/html; charset=utf-8",hdr=()):
        b=body.encode() if isinstance(body,str) else body; s.send_response(code); s.send_header("Content-Type",ct)
        for k,v in hdr: s.send_header(k,v)
        s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def authed(s):
        if NOAUTH: return True
        for p in (s.headers.get("Cookie") or "").split(";"):
            k,_,v=p.strip().partition("=")
            if k=="t456" and valid(v): return True
    def owner(s):
        for c in (s.headers.get("Cookie") or "").split(";"):
            k,_,v=c.strip().partition("=")
            if k=="t456o" and "." in v:
                o,_,sg=v.rpartition(".")
                if hmac.compare_digest(sign(o),v): return o,None
        o=secrets.token_hex(12); return o,("Set-Cookie",f"t456o={sign(o)}; Path={BASE or '/'}; HttpOnly;{SECURE} SameSite=Strict; Max-Age=31536000")
    def show_private(s,msg="",code=200):
        o,ck=s.owner(); q=urllib.parse.parse_qs(urllib.parse.urlparse(s.path).query); flt=q.get("type",["PLC"])[0]
        if flt not in NOTE_TYPES+["All"]: flt="PLC"
        h=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")]+([ck] if ck else [])
        return s.send(code,page("Members",private_body(o,flt,msg),True,icon="lock"),hdr=h)
    def do_GET(s):
        if APP.route(s,"GET"): return
        p=urllib.parse.urlparse(s.path).path
        if p in ("/mail","/mail/"):  # 2026-11-16 (Unit Leader): treasurer@ webmail shortcut -> Purelymail Webmail Login
            return s.send(302,"",hdr=[("Location","https://purelymail.com/user/login"),("Cache-Control","no-store")])
        if p=="/leaders/notes": return s.show_private()
        if p=="/sw.js": return s.send(200,open(os.path.join(D,"public/sw.js"),"rb").read(),"application/javascript; charset=utf-8",hdr=[("Service-Worker-Allowed",(BASE or "")+"/"),("Cache-Control","no-cache")])
        if p=="/manifest.webmanifest": return s.send(200,open(os.path.join(D,"public/manifest.webmanifest"),encoding="utf-8").read().replace("{BASE}",str(BASE)).encode(),"application/manifest+json; charset=utf-8",hdr=[("Cache-Control","no-cache")])
        if _re.fullmatch(r"/icons/[a-z0-9-]+\.png",p) and os.path.isfile(os.path.join(D,"public"+p)): return s.send(200,open(os.path.join(D,"public"+p),"rb").read(),"image/png",hdr=[("Cache-Control","public, max-age=604800")])
        if p in("/logo.png","/favicon.png","/troop-badge.png"): return s.send(200,open(os.path.join(D,"public"+p),"rb").read(),"image/png",hdr=[("Cache-Control","public, max-age=86400")])
        if p=="/logo.svg": return s.send(200,open(os.path.join(D,"public/logo.svg"),"rb").read(),"image/svg+xml")
        if p=="/": return s.send(200,page("Home",home(),icon="tent"))
        if p=="/app-start":  # 2026-11-11: iOS app start page (Caddy maps /scouts/?app=1 here)
            import simple_theme as _ST
            return s.send(200,_ST.START_HTML.encode(),"text/html; charset=utf-8",hdr=[("Cache-Control","no-store"),("X-Robots-Tag","noindex")])
        if p in ("/photos","/photos/"): return s.send(302,"",hdr=[("Location",BASE+"/#photos")])
        if p=="/library": return s.send(200,page("Library",library_page(),icon="book"))
        if p=="/counselors": return s.send(200,page("Merit Badge Counselors",counselors_page(),icon="compass"))
        m=_re.fullmatch(r"/scribe/files/(\d+)/[^/]+",p)
        if m:
            import leaders as _L
            if _L.scr_file(s,int(m.group(1))): return
            return s.send(404,page("Not found","<h2>Not found</h2><p>This document is no longer published.</p>"))
        if p=="/scribe" or _re.fullmatch(r"/scribe/\d{4}-\d{2}",p):
            b=scribe_page(p[8:] if len(p)>7 else None)
            if b: return s.send(200,page("Scribe's Corner",b,icon="book"))
        m=_re.fullmatch(r"/(library|scribe)/(T456_[A-Za-z0-9_-]+\.pdf)",p)
        if m and os.path.isfile(os.path.join(D,"public",m.group(1),m.group(2))): return s.send(200,open(os.path.join(D,"public",m.group(1),m.group(2)),"rb").read(),"application/pdf",hdr=[("Content-Disposition",'attachment; filename="'+m.group(2)+'"'),("Cache-Control","public, max-age=300"),("X-Content-Type-Options","nosniff")])
        if p in PUB: return s.send(200,page(PUB[p][0],PUB[p][1].replace("@@B@@",str(BASE)),icon=PICON[p]))
        m=_re.fullmatch(r"/binder/(T456_(?:Patrol_Template|Buffalo_Patrol|Fox_Patrol|Moose_Patrol|Raccoon_Patrol)_Grubmaster_QM_Binder\.(pdf|docx)|template-(cover|inventory)\.png)",p)
        if m:
            fp=os.path.join(D,"public/binders",m.group(1)); ext=os.path.splitext(fp)[1]
            ct={".pdf":"application/pdf",".docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document",".png":"image/png"}[ext]
            h=[("Cache-Control","public, max-age=300"),("X-Content-Type-Options","nosniff")]+([("Content-Disposition",'attachment; filename="'+m.group(1)+'"')] if ext!=".png" else [])
            return s.send(200,open(fp,"rb").read(),ct,hdr=h)
        if p.startswith("/photos/thumbs/") or p.startswith("/photos/web/"):
            sub=p.split("/")[2]; n=os.path.basename(urllib.parse.unquote(p)); fp=os.path.join(PHOTOS,sub,n)
            if n and not n.startswith(".") and n.lower().endswith((".jpg",".jpeg",".png",".webp")) and os.path.isfile(fp): return s.send(200,open(fp,"rb").read(),mimetypes.guess_type(n)[0] or "image/jpeg",hdr=[("Cache-Control","public, max-age=604800")])
        m=_re.fullmatch(r"/leaders/notes/([0-9a-f]{16})/file",p)
        if m:
            if not s.authed(): return s.send(302,"",hdr=[("Location",BASE+"/private")])
            n=next((x for x in _load() if x["id"]==m.group(1) and x.get("stored")),None)
            if not n: return s.send(404,page("Not found","<h2>Not found</h2>"))
            ext=os.path.splitext(n["stored"])[1]; inline="inline=1" in (urllib.parse.urlparse(s.path).query) and ext in INLINE_OK
            data=open(os.path.join(NOTES_DIR,n["stored"]),"rb").read()
            fn=urllib.parse.quote(n["filename"])
            return s.send(200,data,NOTE_EXT[ext] if inline else "application/octet-stream",hdr=[("Content-Disposition",("inline" if inline else "attachment")+f"; filename*=UTF-8''{fn}"),("X-Content-Type-Options","nosniff"),("Content-Security-Policy","default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"),("Cache-Control","no-store")])
        if p=="/private": return s.show_private() if s.authed() else s.send(200,page("Members",icon="lock",body=LOGIN.format(m="",b=BASE)),hdr=[("Cache-Control","no-store")])
        if p=="/logout": return s.send(302,"",hdr=[("Location",BASE+"/"),("Set-Cookie",f"t456=; Max-Age=0; Path={BASE or '/'}")])
        if p=="/robots.txt": return s.send(200,"User-agent: *\nDisallow: "+BASE+"/leaders\n","text/plain")
        s.send(404,page("Not found","<h2>Page not found</h2>"))
    def do_POST(s):
        if APP.route(s,"POST"): return
        p=urllib.parse.urlparse(s.path).path
        if p.startswith("/leaders/notes"): return s.notes_post(p)
        return s.send(404,"")
    def _old_shared_login(s):  # retired: shared password replaced by individual accounts (app.py)
        f=urllib.parse.parse_qs(s.rfile.read(min(int(s.headers.get("Content-Length",0)),4096)).decode())
        if PW and hmac.compare_digest(f.get("pw",[""])[0].encode(),PW.encode()):
            return s.send(302,"",hdr=[("Location",BASE+"/private"),("Set-Cookie",f"t456={sign(str(int(time.time())+7*86400))}; Path={BASE or '/'}; HttpOnly;{SECURE} SameSite=Lax; Max-Age=604800")])
        time.sleep(1); s.send(401,page("Members",icon="lock",body=LOGIN.format(b=BASE,m="<p style=color:#a0001c>Incorrect password.</p>")))
def _notes_post(s,p):
    if not s.authed(): return s.send(403,page("Members","<h2>Please sign in</h2>"))
    try: ln=int(s.headers.get("Content-Length",0))
    except ValueError: ln=0
    if ln<=0 or ln>MAX_UP+256*1024:
        s.close_connection=True; return s.show_private('<p class=errmsg>Upload too large (max 10 MB).</p>',413)
    body=s.rfile.read(ln); o,_=s.owner()
    ct=s.headers.get("Content-Type","")
    if ct.startswith("multipart/form-data"): fields,files=parse_multipart(s.headers,body)
    else: fields={k:v[0] for k,v in urllib.parse.parse_qs(body.decode("utf-8","replace")).items()}; files={}
    if not hmac.compare_digest(fields.get("csrf",""),csrf_for(o)): return s.show_private('<p class=errmsg>Form expired. Please reload the page and try again.</p>',403)
    m=_re.fullmatch(r"/leaders/notes/([0-9a-f]{16})/delete",p)
    if m:
        with _NLOCK:
            ns=_load(); n=next((x for x in ns if x["id"]==m.group(1)),None)
            if not n: return s.show_private('<p class=errmsg>Note not found.</p>',404)
            ok=n.get("owner")==o or getattr(s,"_is_admin",False) or (ADMIN_PW and hmac.compare_digest(fields.get("admin_pw","").encode(),ADMIN_PW.encode()))
            if not ok: time.sleep(1); return s.show_private('<p class=errmsg>Only the uploader or an admin can delete this note.</p>',403)
            if n.get("stored"):
                try: os.remove(os.path.join(NOTES_DIR,n["stored"]))
                except OSError: pass
            _save([x for x in ns if x["id"]!=n["id"]])
        return s.send(303,"",hdr=[("Location",BASE+"/leaders/notes?type=All")])
    if p!="/leaders/notes": return s.send(404,"")
    if SCRIBE_PW and not hmac.compare_digest(fields.get("scribe_pw","").encode(),SCRIBE_PW.encode()): time.sleep(1); return s.show_private('<p class=errmsg>Incorrect scribe password.</p>',403)
    typ=fields.get("type",""); date=fields.get("date",""); title=fields.get("title","").strip()[:120]; text=fields.get("text","").strip()[:20000]
    if typ not in NOTE_TYPES or not _re.fullmatch(r"\d{4}-\d{2}-\d{2}",date) or not title: return s.show_private('<p class=errmsg>Please choose a type, a date and a title.</p>',400)
    nid=secrets.token_hex(8); rec={"id":nid,"type":typ,"date":date,"title":title,"text":text,"owner":o,"created":int(time.time())}
    fn,data=files.get("file",("",b""))
    if fn and data:
        name=safe_name(fn); ext=os.path.splitext(name)[1].lower()
        if ext not in NOTE_EXT: return s.show_private('<p class=errmsg>File type not allowed. Use PDF, DOCX, TXT, MD, JPG or PNG.</p>',400)
        if len(data)>MAX_UP: return s.show_private('<p class=errmsg>File too large (max 10 MB).</p>',413)
        os.makedirs(NOTES_DIR,mode=0o700,exist_ok=True); stored=nid+ext; fp=os.path.join(NOTES_DIR,stored)
        fd=os.open(fp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as f: f.write(data)
        rec.update(stored=stored,filename=name,size=len(data))
    if not text and "stored" not in rec: return s.show_private('<p class=errmsg>Add typed notes or attach a file.</p>',400)
    with _NLOCK: ns=_load(); ns.append(rec); _save(ns)
    return s.send(303,"",hdr=[("Location",BASE+"/leaders/notes?type="+urllib.parse.quote(typ))])
H.notes_post=_notes_post
private_roster=lambda: private_body()
import app as APP
APP.install(globals())
if __name__=="__main__":
    pass
    ThreadingHTTPServer((HOST,PORT),H).serve_forever()
