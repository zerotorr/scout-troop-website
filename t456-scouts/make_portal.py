import re
s=open('../troop789-dashboard/scout_portal.py').read()
s=s.replace('at /troop789/scouts/','at example.org/scouts/ (adapted from the 789 scout portal)')
a=s.index('A_ = "/troop789/assets/"'); b=s.index('tok = st.context.cookies')
s=s[:a]+'''def banner(page, sub):
    t = "Scout Portal" if page == "Login" else f"Scout Portal · {page}"
    st.markdown(f'<div class="hdr"><h1>⚜️ Troop 456 · {t}</h1><p>{sub}</p></div>', unsafe_allow_html=True)

'''+s[b:]
a=s.index('    st.subheader("Troop 789 in action")'); b=s.index('elif page == "What to Teach":')
s=s[:a]+'''    st.subheader("Youth leaders")
    yl = P.get("youth_leaders", []); pls = P.get("pl", {})
    st.markdown(" · ".join([f"**{r}** {n}" for r, n in yl] + [f"**{k} PL** {v}" for k, v in pls.items()]) or "Not listed in Scoutbook yet.")
'''+s[b:]
R=[('Scout Portal · Troop 789','Scout Portal · Troop 456'),('Troop 789 Scout Portal','Troop 456 Scout Portal'),
 ('t789-scouts','t456-scouts'),('"t789_scout"','"t456_scout"'),('Path=/troop789/scouts','Path=/scouts'),
 ('[← Back to public site](/troop789/)','[← Back to public site](https://example.org/)'),
 ('<a href="/troop789/">← Public site</a>','<a href="https://example.org/">← Public site</a>'),
 ('webcal://example.org/troop789/calendar.ics','webcal://example.org/calendar.ics'),('(/troop789/calendar.ics)','(https://example.org/calendar.ics)'),
 ('— synced from Scoutbook','· RSVP in the Stack Team App'),
 ('🗒 Troop 789 PLC notes','🗒 Troop 456 PLC notes'),("she's","they're"),('her current','their current'),
 ('banner(page, "For scouts and patrol leaders · data as of 27 Oct 2026")','banner(page, f"For scouts and patrol leaders · advancement data as of {load(\'sessions.json\').get(\'as_of\',\'?\')}")'),
 ('Contact counselors through your Scoutmaster.','Contact counselors through your Scoutmaster.'),
]
for x,y in R:
    assert x in s, x; s=s.replace(x,y)
s=s.replace('AREA = next((x for x in [Path("reference/mbc/mbc_example_combined.csv"), Path("data/mbc/mbc_example_combined.csv")] if x.exists()), None)','AREA = C / "data" / "mbc_area.csv"; AREA = AREA if AREA.exists() else None')
s=re.sub(r'    pdf = PUB / "assets/docs/T789.*?\n.*?\n','',s)
a=s.index('    DESC = {'); b=s.index('    with st.expander("🗒')
s=s[:a]+'    DESC = {}\n'+s[b:]
s=s.replace('            st.download_button("⬇ Download PDF", f.read_bytes(), f.name, key=f.name)\n','            st.download_button("⬇ Download PDF", f.read_bytes(), f.name, key=f.name)\n        if not fs: st.info("No Troop 456 PLC notes posted yet. Adult leaders add them for the PLC.")\n')
s=s.replace('''    txt = (PUB / "calendar.ics").read_text(errors="ignore") if (PUB / "calendar.ics").exists() else ""''','''    txt = _ics_text()''')
s=s.replace('def ics_events():','''@st.cache_data(ttl=600)
def _ics_text():
    import urllib.request
    try: return urllib.request.urlopen(os.environ.get("T456_ICS_URL", "http://t456-site:8121/calendar.ics"), timeout=5).read().decode("utf-8", "ignore")
    except Exception: return ""

def ics_events():''')
open('scout_portal.py','w').write(s)
