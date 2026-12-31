"""Adult Leader Portal look & feel (only rendered inside /leaders, after sign-in). Original art; quotes verified against primary texts."""
import random, html
QUOTES={
 "lastmsg":("Try and leave this world a little better than you found it, and when your turn comes to die you can die happy in feeling that at any rate you have not wasted your time but have done your best.","Baden-Powell, Last Message to Scouts (found among his papers, 1941)","https://en.wikisource.org/wiki/Last_message_to_scouts"),
 "happy":("But the real way to get happiness is by giving out happiness to other people.","Baden-Powell, Last Message to Scouts (1941)","https://en.wikisource.org/wiki/Last_message_to_scouts"),
 "bright":("Look on the bright side of things instead of the gloomy one.","Baden-Powell, Last Message to Scouts (1941)","https://en.wikisource.org/wiki/Last_message_to_scouts"),
 "prepared":("BE PREPARED, which means, you are always to be in a state of readiness in mind and body to do your DUTY.","Baden-Powell, Scouting for Boys (1908)","https://www.gutenberg.org/ebooks/65993"),
 "brother":("The scoutmaster guides the boy in the spirit of an older brother.","Baden-Powell, Aids to Scoutmastership (1920)","https://thedump.scoutscan.com/a2sm.pdf"),
 "do":("The boy is not governed by DON'T, but is led on by DO.","Baden-Powell, Aids to Scoutmastership (1920)","https://thedump.scoutscan.com/a2sm.pdf"),
 "patrol":("The Patrol System is the one essential feature in which Scout training differs from that of all other organizations.","Baden-Powell, Aids to Scoutmastership (1920)","https://thedump.scoutscan.com/a2sm.pdf"),
 "game":("Scouting is not an abstruse or difficult science: rather it is a jolly game if you take it in the right light.","Baden-Powell, Aids to Scoutmastership (1920), Foreword","https://thedump.scoutscan.com/a2sm.pdf"),
 "team":("Everybody learning his part and doing it well, not for applause for himself but for the success of the whole show.","Baden-Powell, Aids to Scoutmastership (1920)","https://thedump.scoutscan.com/a2sm.pdf"),
}
PAGEQ={"woodbadge":"brother","training":"prepared","swimhealth":"prepared","mbc":"do","committee":"lastmsg","finance":"lastmsg","payments":"lastmsg","followup":"lastmsg","tasks":"team","whoswho":"patrol","smasm":"brother","templates":"game","calendar":"game","notes":"patrol","data":"bright","privacy":"brother"}
def qhtml(k,cls="bpq"):
    t,src,u=QUOTES[k]
    return f'<figure class={cls}><blockquote>&ldquo;{html.escape(t)}&rdquo;</blockquote><figcaption title="Source: {html.escape(src)}"><a href="{u}" target=_blank rel=noopener>{html.escape(src)}</a></figcaption></figure>'
def tribute():
    return f'''<div class="lcardl bp"><h3><span class=fdl>&#9884;</span> In tribute: Robert Baden-Powell (1857&ndash;1941)</h3>
<p>Founder of Scouting. In August 1907 he ran an experimental camp for about twenty boys on <b>Brownsea Island</b>, Dorset. <b>Scouting for Boys</b> followed in 1908, and the Movement spread worldwide. In 1919 the first <b>Wood Badge</b> course for Scoutmasters was held at <b>Gilwell Park</b>. He took the title Baron Baden-Powell of Gilwell in 1929. He died at Nyeri, Kenya, on 8 January 1941, leaving a <b>Last Message</b> to Scouts.</p>{qhtml("lastmsg","bpq big")}</div>'''
def footer_quotes():
    import json
    return json.dumps([[t,s,u] for t,s,u in QUOTES.values()])
SVG_UNDERLAY='''<svg class=lpmap viewBox="0 0 1200 800" preserveAspectRatio="xMidYMid slice" aria-hidden=true><defs><pattern id=lpg width=60 height=60 patternUnits=userSpaceOnUse><path d="M60 0H0V60" fill=none stroke="#7fe3ff" stroke-width=".6" opacity=".35"/></pattern></defs>
<rect width=1200 height=800 fill="url(#lpg)"/><g fill=none stroke="#7fe3ff" stroke-width="1.1" class=contours>
<path d="M120 520c80-120 260-150 360-80s220 60 300-30 260-60 300 60-120 220-300 200-260 80-420 40-300-60-240-190z"/>
<path d="M190 520c70-90 210-110 290-55s190 50 260-20 200-40 230 50-100 170-240 155-210 60-340 30-240-50-200-160z"/>
<path d="M260 515c55-60 160-75 220-35s150 40 210-15 140-25 160 35-80 120-180 110-160 45-260 20-180-40-150-115z"/>
<path d="M330 512c40-35 110-45 150-20s100 25 140-10 90-15 100 20-50 70-115 65-110 25-170 10-120-25-105-65z"/>
<path d="M820 180c60-50 170-40 210 20s-10 130-90 140-180-20-170-80 20-50 50-80z"/><path d="M860 190c40-30 110-25 135 15s-10 85-60 90-115-15-105-55 10-30 30-50z"/><path d="M895 205c20-15 55-12 70 8s-5 42-30 45-58-8-52-28 4-15 12-25z"/>
<path d="M40 160c120 40 220-30 330 10s160 90 260 60"/><path d="M0 700c150-30 260 40 400 10s240-70 380-30 260 50 420 0"/></g>
<g class=rose transform="translate(1060 660)" stroke="#7fe3ff" fill="none"><circle r=70 stroke-width=1.2/><circle r=52 stroke-width=.6 stroke-dasharray="3 5"/>
<path d="M0-92L12-12 0 0-12-12zM0 92L12 12 0 0-12 12zM-92 0L-12-12 0 0-12 12zM92 0L12-12 0 0 12 12z" fill="rgba(127,227,255,.25)" stroke-width=1/><text y=-98 text-anchor=middle fill="#7fe3ff" stroke=none font-size=16 font-family=monospace>N</text></g></svg>'''
# Original, simple silhouettes (viewBox 0 0 64 40), drawn for this portal.
CRIT={
"Fox":'<path d="M6 30c4-8 14-10 22-9l8-9 3 6 5-6 2 8c4 2 6 6 5 10-6 2-12 1-16 0-5 3-14 3-19 1l-7 6c-3-1-4-4-3-7z M44 22l6-2 6 3-6 2z"/>',
"Owl":'<path d="M20 6l6 5h12l6-5v12c4 4 5 10 2 16-4 5-10 6-14 6s-10-1-14-6c-3-6-2-12 2-16z"/><circle cx=27 cy=17 r=3 fill="#0b1d33"/><circle cx=37 cy=17 r=3 fill="#0b1d33"/>',
"Beaver":'<path d="M8 28c2-8 12-13 24-12 8 1 14 5 16 11l6-2c2 2 1 5-2 6l-6 1c-6 4-20 5-30 2z M2 30c2-4 8-5 10-2-2 4-7 5-10 2z"/>',
"Eagle":'<path d="M2 18c10-6 20-6 28 0 2-3 6-3 8 0 8-6 18-6 24 0-8 0-16 3-22 8l-4 8-4-8c-6-5-16-8-30-8z"/>',
"Bobwhite":'<path d="M14 26c0-7 6-12 14-12 3-5 9-5 11 0l5 2-5 2c1 8-6 14-14 14-6 0-11-2-11-6z M22 32l-2 6M28 32l1 6"/>',
"Antelope":'<path d="M10 22c4-4 14-5 24-4l6-4-2-10 4 9 2-9 1 11 5 3-2 3-6-1-2 6v13h-2l-1-11-14 1-2 10h-2l-1-11c-4-1-6-1-8-6z"/>',
"Buffalo":'<path d="M6 20c2-8 12-12 24-11 6-4 14-3 18 2l6 2c2 4 0 9-4 10l-2 13h-3l-1-9-16 1-1 8h-3l-2-9c-6-1-12-4-16-7z M52 12l4-4-1 6z"/>',
"Bear":'<path d="M6 26c2-10 14-14 26-13 6-3 13-3 17 1l5-2 2 4c4 3 3 9-2 10l-3 12h-3l-2-8-18 1-2 7h-3l-2-8c-6-1-12-2-15-4z"/>',
}
CRIT_JS=r'''(function(){var C=window.T456C||{},root=document.getElementById("critters");if(!root)return;
var KEY="t456_critters",RM=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
var NOD=["Back to Gilwell, happy land!","Wood Badge: ticket worked?","Gilwell Park, est. 1919","Back to Gilwell, happy land! I'm going to work my ticket if I can."];
function on(){return window.T456CRIT_OPTIN?localStorage.getItem(KEY)==="on":localStorage.getItem(KEY)!=="off"}
var tip=document.createElement("div");tip.className="ctip";document.body.appendChild(tip);
function mk(n,cls){var d=document.createElement("div");d.className="critter "+cls;d.setAttribute("data-n",n);d.innerHTML='<svg viewBox="0 0 64 40" aria-hidden="true">'+C[n]+'</svg>';
 d.addEventListener("mouseenter",function(e){tip.innerHTML="<b>"+n+" Patrol</b><br>"+NOD[Math.floor(Math.random()*NOD.length)];var r=d.getBoundingClientRect();tip.style.left=Math.min(innerWidth-200,r.left)+"px";tip.style.top=Math.max(8,r.top-52)+"px";tip.classList.add("on")});
 d.addEventListener("mouseleave",function(){tip.classList.remove("on")});d.addEventListener("click",function(){d.dispatchEvent(new Event("mouseenter"))});root.appendChild(d);return d}
function R(a,b){return a+Math.random()*(b-a)}
function run(n,cls,dur,setup){if(!on()||document.hidden)return;var d=mk(n,cls);setup&&setup(d);d.style.animationDuration=dur+"s";setTimeout(function(){d.remove()},dur*1000+200)}
var acts=[
 function(){run("Eagle","glide",R(18,26),function(d){d.style.top=R(6,30)+"vh"})},
 function(){run(Math.random()<.5?"Antelope":"Buffalo","walk",R(40,60),function(d){if(Math.random()<.5)d.classList.add("rev")})},
 function(){run("Bear","walk slow",R(55,75))},
 function(){run("Beaver","cross",R(28,40),function(d){d.style.top=R(45,75)+"vh"})},
 function(){var b=R(5,60);for(var i=0;i<3;i++)(function(i){setTimeout(function(){run("Bobwhite","hop",R(22,30),function(d){d.style.left=(b+i*3)+"vw"})},i*700)})(i)},
 function(){var ps=[].slice.call(document.querySelectorAll(".lpmain .lcardl,.lpmain .box"));if(!ps.length)return;var p=ps[Math.floor(Math.random()*ps.length)],r=p.getBoundingClientRect();if(r.top<60||r.bottom>innerHeight)return;
   run("Fox","peek",9,function(d){d.style.top=(r.top+R(10,Math.max(12,r.height-40)))+"px";d.style.left=(r.right-22)+"px"})}];
var MOB=innerWidth<=700||document.body.classList.contains("lpm");if(MOB)acts=[acts[0],acts[4],acts[5]];
function loop(){if(on()&&!RM)acts[Math.floor(Math.random()*acts.length)]();setTimeout(loop,MOB?R(35000,70000):R(14000,32000))}
function owl(){var o=document.getElementById("owlperch");if(o)o.style.display=on()?"":"none"}
if(!document.getElementById("owlperch")){var h=document.querySelector(".lphead");if(h){var o=mk("Owl","perch");o.id="owlperch";h.appendChild(o)}}
owl();if(!RM)setTimeout(loop,R(4000,9000));
window.T456parade=function(){parade()};function parade(){if(!on())return;var ns=["Antelope","Bear","Beaver","Bobwhite","Buffalo","Eagle","Fox","Owl"];ns.forEach(function(n,i){setTimeout(function(){var d=mk(n,"parade"+(RM?" still":""));d.style.animationDuration="14s";setTimeout(function(){d.remove()},14500)},i*900)});
 tip.innerHTML="<b>Back to Gilwell, happy land!</b><br>All eight Wood Badge patrols on parade.";tip.style.left="20px";tip.style.top="80px";tip.classList.add("on");setTimeout(function(){tip.classList.remove("on")},5000)}
var buf="";document.addEventListener("keydown",function(e){if(e.target.closest&&e.target.closest("input,textarea,select"))return;buf=(buf+(e.key||"")).slice(-7).toLowerCase();if(buf==="gilwell")parade()});
document.querySelectorAll(".fdl").forEach(function(f){f.style.cursor="pointer";f.title="\u269C";f.addEventListener("click",parade)});
var t=document.getElementById("crittog");if(t){var upd=function(){t.textContent=on()?"Critters: on":"Critters: off";t.setAttribute("aria-pressed",on())};upd();t.addEventListener("click",function(){localStorage.setItem(KEY,on()?"off":"on");upd();owl();if(!on())root.innerHTML=""})}
var q=window.T456Q||[],fq=document.getElementById("fquote");if(q.length&&fq){var i=Math.floor(Math.random()*q.length);function show(){var x=q[i%q.length];fq.innerHTML='&ldquo;'+x[0]+'&rdquo; <a href="'+x[2]+'" target=_blank rel=noopener title="Source">'+x[1]+'</a>';i++}show();if(!RM)setInterval(function(){fq.classList.add("fade");setTimeout(function(){show();fq.classList.remove("fade")},600)},20000)}
})();'''
def crit_js():
    import json, simple_theme as ST
    return ("<script>window.T456CRIT_OPTIN=1</script>" if ST.ON else "")+"<script>window.T456C="+json.dumps(CRIT)+";window.T456Q="+footer_quotes()+";</script><script>"+CRIT_JS+"</script>"
CSS=r'''
:root{--nv:#071422;--nv2:#0d2137;--cy:#38d6ff;--cy2:#7fe3ff;--bl:#3b82f6;--tx:#e8f1fa;--mu:#9fb3c8;--ok:#10b981;--am:#f59e0b;--bd:#ef4444;--gy:#6b7280;--mono:"JetBrains Mono","SFMono-Regular",ui-monospace,Menlo,Consolas,monospace;--sans:"Inter","Segoe UI",-apple-system,system-ui,Roboto,Helvetica,Arial,sans-serif}
body.lp main{background:transparent!important;border:0!important;box-shadow:none!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important;padding:0!important;font:15px/1.55 var(--sans);color:var(--tx);position:relative;z-index:2}
body.lp .wrap>nav{display:none}
body.lp .lpu{position:fixed;inset:0;z-index:0;pointer-events:none;opacity:.16;mix-blend-mode:screen;overflow:hidden}
body.lp .lpu svg{width:115%;height:115%;animation:lpdrift 140s ease-in-out infinite alternate}
body.lp .lpu .rose{animation:lpspin 240s linear infinite;transform-box:fill-box;transform-origin:center}
@keyframes lpdrift{from{transform:translate(0,0)}to{transform:translate(-8%,-6%)}}@keyframes lpspin{to{transform:translate(1060px,660px) rotate(360deg)}}
body.lp .frame{position:relative;z-index:1}
.lphead{position:relative;display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:10px 0 12px;padding:10px 16px;border-radius:14px;background:rgba(7,20,34,.78);border:1px solid rgba(56,214,255,.35);box-shadow:0 0 0 1px rgba(0,0,0,.3),0 0 22px rgba(56,214,255,.15);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);color:var(--tx);font:13px var(--sans)}
.lpbadge{font:700 11px/1 var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--nv);background:linear-gradient(90deg,var(--cy),var(--cy2));padding:6px 10px;border-radius:6px;box-shadow:0 0 14px rgba(56,214,255,.55)}
.lphead .who{color:var(--mu)}.lphead .who b{color:#fff}.lphead a{color:var(--cy2)}.lphead .sp{flex:1}
.fdl{font-size:20px;color:#ffd200;text-shadow:0 0 10px rgba(255,210,0,.6);user-select:none}
.lpgrid{display:grid;grid-template-columns:220px minmax(0,1fr);gap:16px;align-items:start}
.lpside{position:sticky;top:12px;background:rgba(7,20,34,.82);border:1px solid rgba(56,214,255,.28);border-radius:14px;padding:10px;-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px);box-shadow:0 8px 28px rgba(0,0,0,.45)}
.lpside h6{margin:10px 8px 4px;font:600 10px var(--mono);letter-spacing:.16em;text-transform:uppercase;color:var(--mu)}
.lpside a,.lpside button{display:flex;align-items:center;gap:8px;width:100%;box-sizing:border-box;padding:7px 10px;margin:1px 0;border-radius:8px;color:#cfe3f5;text-decoration:none;font:500 13.5px var(--sans);background:none;border:1px solid transparent;cursor:pointer;text-align:left}
.lpside a:hover{background:rgba(56,214,255,.08);border-color:rgba(56,214,255,.25)}
.lpside a.on{background:linear-gradient(90deg,rgba(56,214,255,.22),rgba(59,130,246,.12));border-color:rgba(56,214,255,.55);color:#fff;box-shadow:0 0 12px rgba(56,214,255,.25)}
.lpside button{color:var(--mu);font-size:12px;font-family:var(--mono)}
.lpmain{min-width:0}
.lpmain h2{font:600 22px var(--sans);color:#fff;margin:0 0 6px;letter-spacing:.01em;text-shadow:0 0 18px rgba(56,214,255,.35)}.lpmain h2 svg{display:none}
.lpmain h3{font:600 12px var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--cy2);margin:16px 0 8px}
.lpmain>p,.lpmain p{color:#d7e6f3}.lpmain a{color:var(--cy2)}
.lpmain .box,.lpmain .lcardl,.lpmain details.box,.lpmain .note,.lpmain .upl,.lpmain .faq details{background:rgba(9,25,42,.80)!important;color:var(--tx);border:1px solid rgba(56,214,255,.22)!important;border-radius:14px!important;box-shadow:0 8px 26px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.04);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);padding:12px 14px;margin:10px 0}
.lpmain .lcardl h3{margin-top:2px}.lpmain summary{color:var(--cy2);cursor:pointer}.lpmain .box summary b{color:var(--cy2)}
.lpmain .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.lpmain .kpi{position:relative;background:rgba(9,25,42,.82);border:1px solid rgba(255,255,255,.08);border-top:3px solid var(--k,var(--cy));border-radius:12px;padding:10px 12px 10px 14px;box-shadow:0 6px 18px rgba(0,0,0,.35);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px)}
.lpmain .kpi b{display:block;font:700 26px var(--mono);color:#fff!important}.lpmain .kpi span{font:600 10.5px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--mu)}
.lpmain .kpi::after{content:"";position:absolute;right:12px;top:12px;width:9px;height:9px;border-radius:50%;background:var(--k,var(--cy));box-shadow:0 0 10px var(--k,var(--cy))}
.lpmain .kpi[data-k=ok]{--k:var(--ok)}.lpmain .kpi[data-k=warn]{--k:var(--am)}.lpmain .kpi[data-k=bad]{--k:var(--bd)}.lpmain .kpi[data-k=mute]{--k:var(--gy)}.lpmain .kpi[data-k=info]{--k:var(--bl)}
.lpmain .kpi .ki{position:absolute;right:30px;top:8px;opacity:.55;width:18px;height:18px;stroke:var(--cy2);fill:none;stroke-width:2}
.lpmain table,.lpmain table.lt{background:transparent!important;color:var(--tx);border-collapse:separate;border-spacing:0;width:100%;font-size:13.5px}
.lpmain table th,.lpmain table.lt th{position:sticky;top:0;z-index:1;background:#0b2440!important;color:var(--cy2)!important;font:600 11px var(--mono);letter-spacing:.1em;text-transform:uppercase;border-bottom:1px solid rgba(56,214,255,.45)!important;padding:8px}
.lpmain table td,.lpmain table th{border-left:0!important;border-right:0!important;border-top:0!important}.lpmain table{border:1px solid rgba(56,214,255,.2)!important;border-radius:10px;overflow:hidden}.lpmain table td{border-bottom:1px solid rgba(159,179,200,.14)!important;padding:7px 8px;background:transparent!important}
.lpmain table tr:hover td{background:rgba(56,214,255,.05)!important}
.lpmain .tt td:first-child,.lpmain .tt th:first-child{background:#0b2440!important;z-index:2}.lpmain .tt td:first-child{background:#0a1e33!important}
.lpmain .tw,.lpmain .box[style*=overflow]{max-height:70vh;overflow:auto}
.lpmain .st{display:inline-block;min-width:64px;text-align:center;border-radius:999px;padding:2px 9px;font:700 10.5px var(--mono);letter-spacing:.04em;border:1px solid}
.lpmain .s-current{background:rgba(16,185,129,.16);color:#6ee7b7;border-color:rgba(16,185,129,.6)}.lpmain .s-expiring{background:rgba(245,158,11,.16);color:#fcd34d;border-color:rgba(245,158,11,.6)}
.lpmain .s-expired{background:rgba(239,68,68,.16);color:#fca5a5;border-color:rgba(239,68,68,.65)}.lpmain .s-missing{background:rgba(107,114,128,.2);color:#cbd5e1;border-color:rgba(148,163,184,.45)}
.lpmain .rd.ok{background:rgba(16,185,129,.2);color:#6ee7b7;border:1px solid rgba(16,185,129,.6)}.lpmain .rd.no{background:rgba(107,114,128,.18);color:#94a3b8;border:1px solid rgba(148,163,184,.3)}
.lpmain input,.lpmain select,.lpmain textarea{background:rgba(3,12,22,.75)!important;color:#fff!important;border:1px solid rgba(56,214,255,.35)!important;border-radius:8px!important;font:14px var(--sans)}
.lpmain input:focus,.lpmain select:focus,.lpmain textarea:focus{outline:none;box-shadow:0 0 0 2px rgba(56,214,255,.45)}
.lpmain button,.lpmain .f button{background:linear-gradient(180deg,#1f6fd1,#1553a3)!important;color:#fff!important;border:1px solid rgba(127,227,255,.6)!important;border-radius:8px!important;box-shadow:0 0 12px rgba(56,214,255,.25);font:600 13px var(--sans)}
.lpmain label{color:#cfe3f5}.lpmain .meta,.lpmain small,.lpmain .empty,.lpmain .asof{color:var(--mu)!important}.lpmain .asof{font:11px var(--mono)}
.lpmain .err{color:#fecaca;background:rgba(239,68,68,.15);border:1px solid rgba(239,68,68,.5);border-radius:8px;padding:6px 10px}
.lpmain .warn{background:rgba(245,158,11,.14);border:1px solid rgba(245,158,11,.6);color:#fde68a;border-radius:10px;padding:8px 12px;margin:8px 0}
.lpmain .qlinks a{background:rgba(9,25,42,.85);border:1px solid rgba(56,214,255,.35);color:#fff;box-shadow:0 0 0 rgba(0,0,0,0);transition:.2s}.lpmain .qlinks a:hover{box-shadow:0 0 16px rgba(56,214,255,.35);border-color:var(--cy)}.lpmain .qlinks a small{color:var(--mu)}
.lpmain .subt a{background:rgba(9,25,42,.8);border:1px solid rgba(56,214,255,.35);color:#cfe3f5}.lpmain .subt a.on{background:rgba(56,214,255,.25);color:#fff;border-color:var(--cy)}
.lpmain .dl li{border-bottom:1px solid rgba(159,179,200,.14)}.lpmain .dl .cat{background:rgba(59,130,246,.3);border:1px solid rgba(127,227,255,.4)}
.lpmain .bar i{background:linear-gradient(90deg,var(--bl),var(--cy));box-shadow:0 0 8px rgba(56,214,255,.5)}
.lpmain .evl{color:var(--tx)}.lpmain .cal td{background:rgba(9,25,42,.6)!important}.lpmain .cal td.o{opacity:.5}.lpmain .cal td.t{outline:1px solid var(--cy)}
.lpmain .fu li.done{opacity:.55;text-decoration:line-through}.lpmain .chk{width:22px!important;height:22px;padding:0!important;font-size:13px!important}
.lpmain .beads{width:30px;height:18px;vertical-align:middle;filter:drop-shadow(0 0 4px rgba(227,192,138,.5))}.lpmain .ac{display:inline-block;min-width:34px;text-align:center;font:700 12px var(--mono);border:1px solid rgba(59,130,246,.6);border-radius:999px;background:rgba(59,130,246,.18);text-decoration:none}
.bpq{margin:10px 0;padding:10px 14px;border-left:3px solid #ffd200;background:rgba(255,210,0,.06);border-radius:0 10px 10px 0}.bpq blockquote{margin:0;font:italic 14px/1.5 Georgia,serif;color:#f3ead0}.bpq figcaption{font:11px var(--mono);margin-top:4px}.bpq figcaption a{color:#e6c96a!important}
.bpq.big blockquote{font-size:15.5px}.lcardl.bp{border-color:rgba(255,210,0,.45)!important;box-shadow:0 0 22px rgba(255,210,0,.12),0 8px 26px rgba(0,0,0,.35)!important}.lcardl.bp h3{color:#ffd86b!important}
.lpfoot{margin:18px 0 8px;padding:10px 14px;border-radius:12px;background:rgba(7,20,34,.78);border:1px solid rgba(56,214,255,.25);font:italic 13px Georgia,serif;color:#e7dcc0;min-height:22px;position:relative}
.lpfoot a{font:normal 11px var(--mono);color:#e6c96a;margin-left:6px}#fquote{transition:opacity .6s}#fquote.fade{opacity:0}
#critters{position:fixed;inset:0;pointer-events:none;z-index:1;overflow:hidden}
.critter{position:fixed;width:56px;height:35px;opacity:.38;pointer-events:auto;cursor:help;filter:drop-shadow(0 0 4px rgba(56,214,255,.6));animation-timing-function:linear;animation-fill-mode:forwards}
.critter svg{width:100%;height:100%;fill:#bfefff;stroke:#bfefff;stroke-width:.8}
.critter:hover{opacity:.9}
.critter.glide{left:-80px;animation-name:cglide;width:70px}@keyframes cglide{0%{transform:translate(0,0)}50%{transform:translate(55vw,4vh)}100%{transform:translate(115vw,-2vh)}}
.critter.walk{bottom:62px;left:-80px;animation-name:cwalk}.critter.walk.rev{left:auto;right:-80px;animation-name:cwalkr}.critter.walk.rev svg{transform:scaleX(-1)}
@keyframes cwalk{to{transform:translateX(calc(100vw + 160px))}}@keyframes cwalkr{to{transform:translateX(calc(-100vw - 160px))}}
.critter.cross{left:-70px;animation-name:cwalk;width:46px}
.critter.hop{bottom:24px;width:26px;height:18px;animation-name:chop}@keyframes chop{0%{transform:translate(0,0)}10%{transform:translate(2vw,-10px)}20%{transform:translate(4vw,0)}30%{transform:translate(6vw,-10px)}40%{transform:translate(8vw,0)}60%{transform:translate(8vw,0)}70%{transform:translate(10vw,-10px)}80%{transform:translate(12vw,0)}100%{transform:translate(14vw,0);opacity:0}}
.critter.peek{width:40px;height:26px;animation-name:cpeek}.critter.peek svg{transform:scaleX(-1)}@keyframes cpeek{0%,100%{transform:translateX(-30px);opacity:0}20%,75%{transform:translateX(0);opacity:.45}}
.critter.perch{position:absolute;right:16px;top:-24px;width:30px;height:24px;opacity:.55;animation:cblink 9s infinite}@keyframes cblink{0%,92%,100%{transform:rotate(0)}95%{transform:rotate(-8deg)}}
.critter.parade{bottom:70px;left:-80px;opacity:.85;z-index:80;animation-name:cwalk;pointer-events:none}.critter.parade.still{animation:none;left:auto;position:fixed}
.ctip{position:fixed;z-index:200;pointer-events:none;background:rgba(7,20,34,.95);color:#e8f1fa;border:1px solid var(--cy);border-radius:8px;padding:6px 10px;font:12px var(--sans);box-shadow:0 0 14px rgba(56,214,255,.4);opacity:0;transition:opacity .2s;max-width:220px}.ctip.on{opacity:1}

/* ---------- Dedicated mobile layout (<=700px or phone UA) ---------- */
@media(max-width:700px){
body.lp .lpu{opacity:.10}body.lp .lpu svg{animation:none!important;width:100%;height:100%}body.lp .lpu .rose{animation:none!important}
.lpmain .box,.lpmain .lcardl,.lpmain details.box,.lpmain .note,.lpmain .faq details,.lpmain .kpi{-webkit-backdrop-filter:blur(4px)!important;backdrop-filter:blur(4px)!important;background:rgba(9,25,42,.9)!important}
.lpmain{font-size:15px}.lpmain h2{font-size:20px}
.lpmain .kpis{grid-template-columns:1fr 1fr;gap:8px}.lpmain .kpi{padding:10px}.lpmain .kpi b{font-size:22px}.lpmain .kpi .ki{display:none}
.lpmain .lgrid{grid-template-columns:1fr}.lpmain .qlinks{grid-template-columns:1fr 1fr}
.lpmain .qlinks a,.lpmain .subt a,.lpmain a.ac{min-height:44px;display:flex;flex-direction:column;align-items:center;justify-content:center;box-sizing:border-box}
.lpmain button,.lpmain input,.lpmain select,.lpmain summary{min-height:44px;box-sizing:border-box}.lpmain .chk{width:44px!important;height:44px!important}
.lpmain summary{display:flex;align-items:center}
.lpmain .tw,.lpmain .box[style*=overflow]{max-height:none;overflow:visible}
.lpmain table.mc,.lpmain table.mc tbody,.lpmain table.mc tr,.lpmain table.mc td{display:block;width:100%;box-sizing:border-box}
.lpmain table.mc{border:0!important;background:transparent!important}.lpmain table.mc thead,.lpmain table.mc tr:first-child:has(th){display:none}
.lpmain table.mc tr{background:rgba(9,25,42,.92);border:1px solid rgba(56,214,255,.25);border-radius:12px;margin:0 0 8px;padding:8px 10px}
.lpmain table.mc td{border:0!important;padding:3px 0!important;display:flex;gap:10px;justify-content:space-between;align-items:center;text-align:right!important;white-space:normal!important;min-height:28px}
.lpmain table.mc td::before{content:attr(data-l);font:600 10.5px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--mu);text-align:left;flex:none;max-width:45%}
.lpmain table.mc td:first-child{display:block;text-align:left!important;font-size:15.5px;border-bottom:1px solid rgba(159,179,200,.18)!important;padding-bottom:6px!important;margin-bottom:4px;position:static!important;background:transparent!important}
.lpmain table.mc td:first-child::before{display:none}
.lpmain table.mc.tt td:not(:first-child){display:inline-flex;width:auto;margin:2px 4px 2px 0;justify-content:flex-start;gap:4px}
.lpmain table.mc.tt td:nth-child(2){display:flex;width:100%;flex-wrap:wrap}
.lpmain .bar span{min-width:0;flex:1}.lpmain .bar i{max-width:150px}
.bpq blockquote{font-size:13.5px}.lpfoot{font-size:12.5px}
.critter{opacity:.28}.critter.walk.slow,.critter.cross{display:none}
}
body.lpm{}
body.lpm {}
@media (prefers-reduced-motion: reduce){body.lp .lpu svg,body.lp .lpu .rose,.critter{animation:none!important}}
@media(max-width:900px){.lpgrid{grid-template-columns:1fr}.lpside{display:none}}
@media(max-width:700px){body.lp main{padding:10px 10px calc(80px + env(safe-area-inset-bottom))!important}.lphead{display:none}
 body.lp .mtop{background:rgba(7,20,34,.92)!important;border-top:3px solid #ffd200!important;box-shadow:0 1px 0 rgba(56,214,255,.4)}
 body.lp .mtop h1::after{content:"PORTAL";margin-left:8px;font:700 9px var(--mono);letter-spacing:.14em;color:var(--nv);background:var(--cy);padding:2px 5px;border-radius:4px;vertical-align:middle}
 body.lp .mtabs{background:rgba(7,20,34,.94)!important;border-top:1px solid rgba(56,214,255,.45)!important}
 body.lp .mtabs a,body.lp .mtabs summary{color:#9fb3c8!important}body.lp .mtabs a.on,body.lp .mtabs summary.on{color:var(--cy)!important;text-shadow:0 0 8px rgba(56,214,255,.6)}
 body.lp .mmenu{background:rgba(7,20,34,.97)!important;border:1px solid rgba(56,214,255,.4)!important}body.lp .mmenu a{color:#e8f1fa!important}
 .critter.walk,.critter.parade{bottom:76px}.critter.hop{bottom:70px}}
/* ---- contrast pass (2026-10-20): opaque dark glass, status by border/dot, AA text ---- */
.lpmain .kpi,.lpmain .xt,.lpmain .box,.lpmain .lcardl,.lpmain details.box,.lpmain .note,.lpmain .faq details,.lpmain .card,.lpmain .tile,.lpmain .qlinks a{background:rgba(10,18,32,.88)!important;-webkit-backdrop-filter:blur(10px)!important;backdrop-filter:blur(10px)!important}
.lpmain .kpi span{color:#e2e8f0!important;font-size:11.5px!important}.lpmain .kpi small{color:#cfd8e3!important;font-size:12px!important}
.lpmain .meta,.lpmain small,.lpmain .empty{color:#cfd8e3!important}.lpmain .meta{font-size:max(12px,.85em)}
.lpmain .warn{background:rgba(10,18,32,.9)!important;border:1px solid rgba(255,255,255,.1)!important;border-left:6px solid #fbbf24!important;color:#fde68a!important}
.lpmain .err{background:rgba(10,18,32,.9)!important;border-left:6px solid #f87171!important;color:#fecaca!important}
.lpmain>p,.lpmain>.meta,.lpmain>h3,.lpmain>div>p.meta{width:fit-content;max-width:100%;box-sizing:border-box;background:rgba(10,18,32,.78);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);padding:5px 10px;border-radius:8px;color:#e8f1fa;text-shadow:0 1px 2px rgba(0,0,0,.8)}
.lpmain>h2{text-shadow:0 1px 3px #000,0 0 14px rgba(0,0,0,.8)!important}
.lpmain>p a,.lpmain>.meta a{color:#9be7ff}
.lpmain .subt a{background:rgba(10,18,32,.92)!important;color:#e8f1fa!important;padding:6px 12px;border-radius:18px;border:1px solid rgba(56,214,255,.45);text-decoration:none;display:inline-block;margin:0 6px 6px 0;text-shadow:none}.lpmain .subt a.on{background:#0e4a6b!important;color:#fff!important}
.lpmain .s-current{background:rgba(6,40,30,.92);color:#a7f3d0}.lpmain .s-expiring{background:rgba(48,32,4,.92);color:#fde68a}.lpmain .s-expired{background:rgba(50,10,10,.92);color:#fecaca}.lpmain .s-missing,.lpmain .s-na{background:rgba(20,26,36,.92);color:#e2e8f0}
'''
NAVG=[("Overview",[("","Home","home"),("my","My action items","my"),("reports","Reports","reports"),("digest","Digest preview","digest")]),("Planning",[("planner","Annual planner","planner"),("meeting","Meeting kit","meeting")]),("Program",[("calendar","Calendar admin","calendar"),("notes","Notes","notes")]),
 ("People",[("whoswho","Who's Who","whoswho"),("training","Training Tracker","training"),("mbc","MB Counselors","mbc"),("swim-health","Swim &amp; Health","swimhealth"),("followup","Follow-up","followup"),("woodbadge","Wood Badge","woodbadge"),("advancement","Advancement","advancement"),("recruiting","Recruiting &amp; recharter","recruiting"),("succession","Succession","succession")]),
 ("Finance",[("finance","Treasurer, budgets &amp; receipts","finance"),("payments","Payment tracker (Scoutbook)","payments"),("reports/finance","Finance report","repfinance"),("https://purelymail.com/user/login","Treasurer Webmail &#8599;","treasurerwebmail"),("treasurer-mail","Treasurer webmail setup guide","treasurermail")]),  # 2026-11-11 (Unit Leader): own top-level group; URLs unchanged
 ("Documents",[("committee","Committee docs","committee"),("smasm","SM / ASM docs","smasm"),("templates","Templates","templates"),("scribe","Scribe's Corner","scribe")]),
 ("System",[("data","Scoutbook data","data"),("privacy","Privacy FAQ","privacy"),("help","Help / FAQ","help")])]
def sidebar(B,tab,admin):
    import simple_theme as ST
    out=""
    for g,items in NAVG:
        its=items+([("admin","Admin","admin"),("audit","Audit log","audit"),("access","Access matrix","access")] if admin and g=="System" else [])+([("fieldnotes","Field Notes","fieldnotes")] if g=="System" else [])
        links="".join((f'<a href="{h}" target="_blank" rel="noopener" title="Opens in a new tab">{l}</a>' if h.startswith("https://") else f'<a class="{"on" if k==tab else ""}" href="{B}/leaders{"/" if h else ""}{h}">{l}</a>') for h,l,k in its)  # 2026-11-16: external links open in a new tab
        if ST.ON:  # 2026-11-11 simplify: groups collapse; Overview + the current page's group stay open
            op=" open" if g=="Overview" or any(k==tab for _,_,k in its) else ""
            out+=f"<details{op}{' class=fin' if g=='Finance' else ''}><summary>{'$ ' if g=='Finance' else ''}{g}</summary>{links}</details>"
        else: out+=f"<h6>{g}</h6>"+links
    fun='<details><summary>Fun</summary><button type=button id=crittog aria-pressed=false>Critters: off</button></details>' if ST.ON else '<h6>Fun</h6><button type=button id=crittog aria-pressed=true>Critters: on</button>'
    return f'<aside class=lpside aria-label="Adult Leader Portal">{out}{fun}</aside>'
LBL='<script>(function(){function lab(){var m=innerWidth<=700||document.body.classList.contains("lpm");document.querySelectorAll(".lpmain table").forEach(function(t){var hs=[].map.call(t.querySelectorAll("th"),function(h){return h.textContent.trim()});\nt.querySelectorAll("tr").forEach(function(r){[].forEach.call(r.children,function(c,i){if(c.tagName==="TD"&&hs[i]&&!c.hasAttribute("data-l"))c.setAttribute("data-l",hs[i])})});t.classList.toggle("mc",m)})}lab();addEventListener("resize",lab)})();</script>'
def wrap(B,u,tab,body,esc):
    import simple_theme as ST
    q=PAGEQ.get(tab); qh=qhtml(q) if q and not ST.ON else ""
    head=f'<div class=lphead><span class=fdl title="&#9884;">&#9884;</span><span class=lpbadge>Adult Leader Portal</span><span class=who>Troop 456 · signed in as <b>{esc(u["display"])}</b> ({esc(u["role"])})</span><span class=sp></span><a href="{B}/leaders/password">Settings</a><a href="{B}/">Public site</a><a href="{B}/leaders/logout">Sign out</a></div>'
    import eggs; body=(eggs.knot_card() if tab=="home" else "")+body if False else body
    if tab=="home":
        if ST.ON and "<!--KNOT-->" in body: body=body.replace("<!--KNOT-->",eggs.knot_card(),1)
        else: body=body.replace("<div class=lgrid>",'<div class=lgrid>'+eggs.knot_card(),1)
    if ST.ON: body=ST.remap(body)
    under="" if ST.ON else f"<div class=lpu>{SVG_UNDERLAY}</div>"
    tail=f"<style>{ST.LP_CSS}</style>" if ST.ON else ""
    return f'<style>{CSS}{eggs.CSS}</style>{under}<div id=critters></div>{head}<div class=lpgrid>{sidebar(B,tab,u["role"]=="admin")}<section class=lpmain>{body}{qh}<div class=lpfoot><span id=fquote></span></div></section></div>{LBL}{crit_js()}{eggs.JS}{tail}'
