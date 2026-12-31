"""Tiny dependency-free vector PDF writer (Letter, Helvetica). Py3.9+. Charts drawn as native vectors."""
import math, zlib, datetime as _dt
def _c(rgb): return " ".join(f"{v/255:.3f}" for v in rgb)
def _esc(s):
    s=str(s).replace("\u2013","-").replace("\u2014","-").replace("\u2019","'").replace("\u2018","'").replace("\u201c",'"').replace("\u201d",'"').replace("\u2265",">=").replace("\u2264","<=").replace("\u2192","\u203a").replace("\u2022","-").replace("\u00b7","-")
    s=s.encode("cp1252","replace").decode("cp1252")
    return s.replace("\\","\\\\").replace("(","\\(").replace(")","\\)")
# Helvetica widths (approx, per 1000) for ASCII 32..126
_W=[278,278,355,556,556,889,667,191,333,333,389,584,278,333,278,278]+[556]*10+[278,278,584,584,584,556,1015,667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611,278,278,278,469,556,333,556,556,500,556,556,278,556,556,222,222,500,222,833,556,556,556,556,333,500,278,556,500,722,500,500,500,334,260,334,584]
def tw(s,size,bold=False):
    return sum(_W[ord(ch)-32] if 32<=ord(ch)<127 else 556 for ch in str(s))*size/1000*(1.06 if bold else 1)
NAVY=(11,29,51); CYAN=(14,140,190); RED=(200,16,46); GOLD=(212,168,67); GRAY=(110,118,130); LIGHT=(236,241,247)
OK=(16,150,105); AMB=(217,139,6); BAD=(205,50,50); MUTE=(150,158,170)
class PDF:
    W,H=612,792
    def __init__(s,title="Report",subtitle="",source="",asof=""):
        s.imgs=[]; s.pages=[]; s.title=title; s.sub=subtitle; s.source=source; s.asof=asof or _dt.date.today().strftime("%B %d, %Y"); s.new_page()
    def new_page(s):
        s.cur=[]; s.pages.append(s.cur); s.y=60; s._head()
    def poly(s,pts,fill):
        s._o(f"{_c(fill)} rg "+" ".join(f"{x:.2f} {s.H-y:.2f} {'m' if i==0 else 'l'}" for i,(x,y) in enumerate(pts))+" h f")
    def compass(s,cx,cy,r,col=(255,255,255),col2=None):
        col2=col2 or col
        s._o(f"{_c(col)} RG .6 w "+" ".join(f"{cx+r*math.cos(a/36*math.pi):.2f} {s.H-cy-r*math.sin(a/36*math.pi):.2f} {'m' if a==0 else 'l'}" for a in range(73))+" S")
        for k in range(8):
            a=k*math.pi/4; L=r*(0.95 if k%2==0 else 0.55); w=r*0.12
            tip=(cx+L*math.cos(a),cy-L*math.sin(a)); l=(cx+w*math.cos(a+math.pi/2),cy-w*math.sin(a+math.pi/2)); rr=(cx+w*math.cos(a-math.pi/2),cy-w*math.sin(a-math.pi/2))
            s.poly([tip,l,(cx,cy)],col); s.poly([tip,rr,(cx,cy)],col2)
        s.text(cx,cy-r-4,"N",7,True,col,align="c")
    def fleur(s,cx,cy,h,col):
        u=h/10   # original simplified three-petal motif
        s.poly([(cx,cy-5*u),(cx+1.3*u,cy-2.5*u),(cx+1*u,cy+1*u),(cx,cy+2*u),(cx-1*u,cy+1*u),(cx-1.3*u,cy-2.5*u)],col)
        for sg in (1,-1):
            s.poly([(cx+sg*0.8*u,cy+0.6*u),(cx+sg*3.6*u,cy-2.8*u),(cx+sg*4.4*u,cy-0.4*u),(cx+sg*3*u,cy+1.6*u),(cx+sg*1*u,cy+1.6*u)],col)
        s.rect(cx-3*u,cy+2*u,6*u,1*u,col); s.poly([(cx-0.8*u,cy+3*u),(cx+0.8*u,cy+3*u),(cx+0.4*u,cy+5*u),(cx-0.4*u,cy+5*u)],col)
    def _head(s):
        if len(s.pages)==1:
            s.rect(0,0,s.W,128,NAVY); s.rect(0,128,s.W,4,GOLD); s.rect(0,132,s.W,1.5,RED)
            for i in range(6): s.line(0,20+i*18,s.W,14+i*18,(24,52,84),.5)
            s.compass(s.W-78,64,40,(70,120,170),(40,80,125)); s.fleur(52,60,40,GOLD)
            s.text(84,40,"TROOP 456  |  ANYTOWN, USA",8.5,True,(127,227,255))
            s.text(84,70,s.title,22,True,(255,255,255))
            if s.sub: s.text(84,88,s.sub[:95],9.5,False,(205,220,235))
            asof_band=s.asof if (s.asof and " · " not in s.asof and len(s.asof)<42) else "source dates below"
            s.text(84,112,"Generated "+_dt.date.today().strftime("%B %d, %Y")+"   |   Data as of "+asof_band,8,False,(180,200,220))
            pass
            s.y=150
        else:
            s.rect(0,0,s.W,30,NAVY); s.rect(0,30,s.W,2,GOLD); s.fleur(46,15,16,GOLD)
            s.text(60,19,"TROOP 456  |  "+s.title.upper(),8,True,(220,232,245));
            s.y=50
    def summary(s,items,label="Executive summary"):
        s.text(36,s.y+8,label.upper(),8,True,RED); s.line(36+tw(label.upper(),8,True)+8,s.y+5,s.W-36,s.y+5,(210,216,224),.6); s.y+=16; s.kpis(items)
    def legend(s,items):
        x=36
        for lab,col in items: s.rect(x,s.y,8,8,col); s.text(x+11,s.y+7,lab,7.5,False,GRAY); x+=tw(lab,7.5)+28
        s.y+=16
    def trend(s,labels,series,h=120,title=""):
        s.ensure(h+40); x0,x1=60,s.W-40; y0=s.y+10; mx=max([max(v) for _,v,_ in series if v]+[1])
        for i in range(5):
            yy=y0+h-h*i/4; s.line(x0,yy,x1,yy,(225,229,235),.4); s.text(x0-6,yy+3,str(round(mx*i/4)),6.5,False,GRAY,align="r")
        n=max(1,len(labels)-1)
        for j,l in enumerate(labels): s.text(x0+(x1-x0)*j/n,y0+h+12,str(l),6.5,False,GRAY,align="c")
        for name,v,col in series:
            pts=[(x0+(x1-x0)*j/n,y0+h-h*val/mx) for j,val in enumerate(v)]
            s._o(f"{_c(col)} RG 1.6 w "+" ".join(f"{x:.2f} {s.H-y:.2f} {'m' if i==0 else 'l'}" for i,(x,y) in enumerate(pts))+" S")
            for (x,y),val in zip(pts,v): s.rect(x-2,y-2,4,4,col); s.text(x,y-5,str(val),6.5,True,NAVY,align="c")
        s.y=y0+h+22
        if title: s.text(36,s.y,title,7.5,True,GRAY); s.y+=10
    def source_line(s):
        s.ensure(20); s.line(36,s.y,s.W-36,s.y,(210,216,224),.5); s.y+=10
        s.para("Data source: "+(s.source or "Troop 456 Adult Leader Portal")+".  Data as of — "+s.asof+".",7.5,GRAY)
    def foot(s):
        for i,p in enumerate(s.pages):
            s.cur=p; s.line(36,s.H-36,s.W-36,s.H-36,(210,216,224),.5); s.text(36,s.H-24,"Troop 456 Adult Leader Portal",7,False,GRAY)
            s.text(s.W-36,s.H-24,f"Page {i+1} of {len(s.pages)}",7,False,GRAY,align="r")
    def ensure(s,h):
        if s.y+h>s.H-50: s.new_page()
    def _o(s,op): s.cur.append(op)
    def text(s,x,y,t,size=10,bold=False,color=(20,20,20),align="l"):
        if align=="r": x-=tw(t,size,bold)
        elif align=="c": x-=tw(t,size,bold)/2
        s._o(f"BT /{'F2' if bold else 'F1'} {size} Tf {_c(color)} rg {x:.2f} {s.H-y:.2f} Td ({_esc(t)}) Tj ET")
    def rect(s,x,y,w,h,fill=None,stroke=None,lw=.6):
        op=f"{x:.2f} {s.H-y-h:.2f} {w:.2f} {h:.2f} re"
        if fill and stroke: s._o(f"{_c(fill)} rg {_c(stroke)} RG {lw} w {op} B")
        elif fill: s._o(f"{_c(fill)} rg {op} f")
        else: s._o(f"{_c(stroke or (0,0,0))} RG {lw} w {op} S")
    def line(s,x1,y1,x2,y2,color=GRAY,lw=.5): s._o(f"{_c(color)} RG {lw} w {x1:.2f} {s.H-y1:.2f} m {x2:.2f} {s.H-y2:.2f} l S")
    def wrap(s,t,size,width,bold=False):
        out=[]; line=""
        def split_long(w):   # hard-break a single word wider than the column
            parts=[]; cur=""
            for ch in w:
                if cur and tw(cur+ch,size,bold)>width: parts.append(cur); cur=ch
                else: cur+=ch
            if cur: parts.append(cur)
            return parts
        for w in str(t).split():
            if tw((line+" "+w).strip(),size,bold)<=width: line=(line+" "+w).strip()
            else:
                if line: out.append(line)
                if tw(w,size,bold)>width:
                    ps=split_long(w); out.extend(ps[:-1]); line=ps[-1]
                else: line=w
        if line: out.append(line)
        return out or [""]
    def h1(s,t,sub=""):
        if len(s.pages)==1 and len(s.cur)<60: return   # title is in the cover band
        s.ensure(50); s.text(36,s.y+16,t,20,True,NAVY); s.y+=24
        if sub: s.text(36,s.y+10,sub,9.5,False,GRAY); s.y+=16
        s.line(36,s.y+4,s.W-36,s.y+4,GOLD,1.2); s.y+=14
    def h2(s,t): s.ensure(40); s.y+=4; s.rect(36,s.y+2,3,12,RED); s.text(44,s.y+12,t,11,True,NAVY); s.y+=22
    def para(s,t,size=9.5,color=(40,40,40)):
        for ln in s.wrap(t,size,s.W-72): s.ensure(14); s.text(36,s.y+10,ln,size,False,color); s.y+=size+4
        s.y+=4
    def kpis(s,items):
        if not getattr(s,"_sum",False):
            s._sum=True; lab="EXECUTIVE SUMMARY"; s.text(36,s.y+8,lab,8,True,RED); s.line(36+tw(lab,8,True)+8,s.y+5,s.W-36,s.y+5,(210,216,224),.6); s.y+=16
        n=len(items); gw=(s.W-72-(n-1)*8)/n
        def fit(lab):
            for fs in (6.5,6,5.5):
                ws=s.wrap(str(lab).upper(),fs,gw-14,True)
                if len(ws)<=2 and all(tw(w,fs,True)<=gw-14 for w in ws): return fs,ws
            return 5.5,s.wrap(str(lab).upper(),5.5,gw-14,True)[:3]
        labs=[fit(l) for l,_,_ in items]; nl=max(len(w) for _,w in labs); bh=46+(nl-1)*8
        s.ensure(bh+10)
        for i,(lab,val,col) in enumerate(items):
            x=36+i*(gw+8); s.rect(x,s.y,gw,bh,LIGHT); s.rect(x,s.y,gw,3,col)
            v=str(val); vs=17
            while vs>10 and tw(v,vs,True)>gw-14: vs-=1
            s.text(x+8,s.y+26,v,vs,True,NAVY); fs,ws=labs[i]
            for li,w in enumerate(ws): s.text(x+8,s.y+40+li*8,w,fs,True,GRAY)
        s.y+=bh+10
    def _arc(s,cx,cy,r,a0,a1):
        pts=[]; n=max(2,int(abs(a1-a0)/(math.pi/8))+1)
        for i in range(n+1):
            a=a0+(a1-a0)*i/n; pts.append((cx+r*math.cos(a),cy+r*math.sin(a)))
        return pts
    def donut(s,x,y,r,data,title="",inner=.58):
        tot=sum(v for _,v,_ in data) or 0; cy=s.H-(y+r); cx=x+r; a=math.pi/2
        if tot==0:
            s._o(f"{_c(MUTE)} RG 6 w "+" ".join(("m" if i==0 else "l").join([f" {p[0]:.2f} {p[1]:.2f} "]) for i,p in enumerate(s._arc(cx,cy,r*.8,0,2*math.pi)))+" S"); s.text(cx,y+r+3,"no data",8,False,GRAY,align="c")
        for lab,v,col in data:
            if not v: continue
            b=a-2*math.pi*v/tot; o=s._arc(cx,cy,r,a,b); i_=s._arc(cx,cy,r*inner,b,a)
            path=f"{o[0][0]:.2f} {o[0][1]:.2f} m "+" ".join(f"{p[0]:.2f} {p[1]:.2f} l" for p in o[1:]+i_)+" h"
            s._o(f"{_c(col)} rg {path} f"); a=b
        if tot: s.text(cx,y+r+5,str(tot),15,True,NAVY,align="c")
        if title: s.text(cx,y+2*r+14,title,8,True,GRAY,align="c")
        ly=y+6
        for lab,v,col in data:
            s.rect(x+2*r+14,ly,8,8,col); s.text(x+2*r+26,ly+7,f"{lab}: {v}",8); ly+=13
    def hbars(s,data,maxv=None,width=None,label_w=150,unit=""):
        width=width or (s.W-72-label_w-40); maxv=maxv or max([v for _,v,_ in data]+[1])
        for lab,v,col in data:
            s.ensure(15); s.text(36,s.y+9,str(lab)[:34],8); s.rect(36+label_w,s.y+1,max(1.5,width*v/maxv) if v else 1.5,10,col)
            s.text(36+label_w+(width*v/maxv if v else 0)+5,s.y+9,f"{v}{unit}",8,True,NAVY); s.y+=14
        s.y+=6
    def vbars(s,cats,series,h=130,title=""):
        """Grouped vertical bars. series=[(name,[values],color)]; each series scaled to its own max so mixed units stay readable."""
        s.ensure(h+40)
        if title: s.text(36,s.y+9,title,8.5,True,NAVY); s.y+=14
        x0=36; w=s.W-72; top=s.y; base=top+h; n=max(1,len(cats)); gw=w/n; k=max(1,len(series)); bw=min(14,(gw-6)/k)
        s.line(x0,base,x0+w,base,(190,198,208),.6)
        for si,(nm,vals,col) in enumerate(series):
            mx=max([v for v in vals]+[0]) or 1
            for i,v in enumerate(vals):
                if not v: continue
                bh=(h-14)*v/mx; bx=x0+i*gw+(gw-k*bw)/2+si*bw; s.rect(bx,base-bh,bw-1,bh,col)
                lab=(f"{v:.0f}" if float(v).is_integer() else f"{v:.1f}"); s.text(bx+bw/2,base-bh-2,lab,5.5,False,NAVY,align="c")
        for i,cn in enumerate(cats): s.text(x0+i*gw+gw/2,base+9,str(cn),7,False,GRAY,align="c")
        lx=x0; s.y=base+16
        for nm,_,col in series: s.rect(lx,s.y,8,8,col); s.text(lx+11,s.y+7,nm,7.5); lx+=tw(nm,7.5)+26
        s.text(s.W-36,s.y+7,"each series scaled to its own maximum",6.5,False,GRAY,align="r"); s.y+=18
    def stacked(s,rows,keys,cols,label_w=150):
        width=s.W-72-label_w-10; mx=max([sum(r[1]) for r in rows]+[1])
        for lab,vals in rows:
            s.ensure(15); s.text(36,s.y+9,str(lab)[:34],8); x=36+label_w
            for v,c in zip(vals,cols):
                if v: w=width*v/mx; s.rect(x,s.y+1,w,10,c); x+=w
            s.y+=14
        lx=36+label_w
        for k,c in zip(keys,cols): s.rect(lx,s.y+2,8,8,c); s.text(lx+11,s.y+9,k,7.5); lx+=tw(k,7.5)+26
        s.y+=20
    def table(s,head,rows,widths,size=8,colors=None):
        avail=s.W-72; tot=float(sum(widths))
        if tot>avail: widths=[w*avail/tot for w in widths]
        hs=min(7.5,size)
        while hs>5.5 and any(tw(wd,hs,True)>w-8 for h,w in zip(head,widths) for wd in str(h).split()): hs-=0.5
        def hdr():
            hc=[s.wrap(str(h),hs,w-8,True) for h,w in zip(head,widths)]; hh=max(len(c) for c in hc)*(hs+2.5)+7
            s.rect(36,s.y,sum(widths),hh,NAVY); x=36
            for c,w in zip(hc,widths):
                for li,ln in enumerate(c): s.text(x+4,s.y+hs+3+li*(hs+2.5),ln,hs,True,(127,227,255))
                x+=w
            s.y+=hh
        s.ensure(40); hdr()
        for ri,r in enumerate(rows):
            cells=[s.wrap(c,size,w-8) for c,w in zip(r,widths)]; h=max(len(c) for c in cells)*(size+3)+5
            if s.y+h>s.H-50: s.new_page(); hdr()
            if ri%2: s.rect(36,s.y,sum(widths),h,(246,248,251))
            x=36
            for ci,(c,w) in enumerate(zip(cells,widths)):
                col=(colors(ri,ci) if colors else None) or (25,25,25)
                for li,ln in enumerate(c): s.text(x+4,s.y+size+2+li*(size+3),ln,size,False,col)
                x+=w
            s.y+=h
        s.y+=8
    def heat(s,rowlabs,collabs,grid,colmap,label_w=120,cell=None):
        cell=cell or min(28,(s.W-72-label_w)/max(1,len(collabs)))
        s.ensure(60); x=36+label_w
        for j,c in enumerate(collabs): s.text(x+j*cell+cell/2,s.y+8,str(c)[:6],6,True,GRAY,align="c")
        s.y+=12
        for i,r in enumerate(rowlabs):
            s.ensure(cell*.6+2); s.text(36,s.y+cell*.45,str(r)[:24],7)
            for j,v in enumerate(grid[i]): s.rect(x+j*cell+1,s.y,cell-2,cell*.6,colmap(v))
            s.y+=cell*.6+2
        s.y+=8
    def jpeg_size(s,data):
        i=2
        while i<len(data):
            if data[i]!=0xFF: i+=1; continue
            m=data[i+1]; L=data[i+2]*256+data[i+3]
            if m in (0xC0,0xC1,0xC2): return data[i+7]*256+data[i+8], data[i+5]*256+data[i+6]
            i+=2+L
        return 1,1
    def image(s,path,w,caption=""):
        data=open(path,"rb").read(); iw,ih=s.jpeg_size(data); h=w*ih/iw
        s.ensure(h+24); s.imgs.append(data); n=len(s.imgs); x=(s.W-w)/2
        s.rect(x-3,s.y-3,w+6,h+6,(225,230,238)); s._o(f"q {w:.2f} 0 0 {h:.2f} {x:.2f} {s.H-s.y-h:.2f} cm /Im{n} Do Q"); s.y+=h+6
        if caption: s.text(s.W/2,s.y+9,caption,7.5,False,GRAY,align="c"); s.y+=14
        s.y+=6
    def output(s):
        s.foot(); objs=[]
        def add(b): objs.append(b); return len(objs)
        f1=add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        f2=add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")
        imo=[]
        for d in s.imgs:
            iw,ih=s.jpeg_size(d); imo.append(add(f"<< /Type /XObject /Subtype /Image /Width {iw} /Height {ih} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(d)} >>\nstream\n".encode()+d+b"\nendstream"))
        xo=" ".join(f"/Im{i+1} {o} 0 R" for i,o in enumerate(imo))
        pages_id=len(objs)+1; objs.append(None); kids=[]
        for p in s.pages:
            data=zlib.compress("\n".join(p).encode("cp1252","replace"))
            c=add(b"<< /Length %d /Filter /FlateDecode >>\nstream\n"%len(data)+data+b"\nendstream")
            kids.append(add(f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {s.W} {s.H}] /Resources << /Font << /F1 {f1} 0 R /F2 {f2} 0 R >> /XObject << {xo} >> >> /Contents {c} 0 R >>".encode()))
        objs[pages_id-1]=f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>".encode()
        cat=add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode())
        info=add(f"<< /Title ({_esc(s.title)}) /Author (Troop 456 Adult Leader Portal) /Producer (t456 pdfgen) >>".encode())
        out=b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"; offs=[]
        for i,o in enumerate(objs): offs.append(len(out)); out+=f"{i+1} 0 obj\n".encode()+o+b"\nendobj\n"
        x=len(out); out+=f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()+b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
        out+=f"trailer\n<< /Size {len(objs)+1} /Root {cat} 0 R /Info {info} 0 R >>\nstartxref\n{x}\n%%EOF\n".encode(); return out
