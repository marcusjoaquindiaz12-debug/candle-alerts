"""5M signal rules.

run() returns closed trades; pass events=[] to also collect every order event for alerts.
Defaults are the live settings: 5M, 1H trend, NY midnight side, London 02-05 + NY 08-12 (NY time), min 1R.
"""
from datetime import datetime
from zoneinfo import ZoneInfo
Z=ZoneInfo('America/New_York')
def tag(rows):
    """Add NY-time fields to (ms, open, high, low, close) rows and drop weekend / 17:00-18:00 NY bars."""
    out=[]
    for r in rows:
        d=datetime.fromtimestamp(r[0]/1000,Z);h=d.hour;w=d.weekday()
        if h==17 or w==5 or (w==4 and h>=17) or (w==6 and h<18): continue
        out.append(tuple(r[:5])+(h,d.toordinal(),d.toordinal()+(1 if h>=18 else 0),r[0]//3600000))
    return out
class S: pass
def run(B,exit='tp',big=False,hours='lonny',bias=True,mid=True,utcday=False,minR=1.0,dispMult=1.0,log=None,rnd=2,entry='auto',maxW=20,maxRet=30,allow=(1,-1),stopBuf=.1,events=None):
    n=len(B);O=[b[1] for b in B];H=[b[2] for b in B];L=[b[3] for b in B];C=[b[4] for b in B];T=[]
    A=[None]*n;s=0
    for i in range(n):
        tr=H[i]-L[i] if i==0 else max(H[i]-L[i],abs(H[i]-C[i-1]),abs(L[i]-C[i-1]))
        if i<14:
            s+=tr
            if i==13:A[i]=s/14
        else:A[i]=(A[i-1]*13+tr)/14
    def ph(i,k):
        j=i-k
        if j<k:return None
        v=H[j]
        return v if v>=max(H[j-k:j]) and v>max(H[j+1:i+1]) else None
    def pl(i,k):
        j=i-k
        if j<k:return None
        v=L[j]
        return v if v<=min(L[j-k:j]) and v<min(L[j+1:i+1]) else None
    ssl,bsl=[],[] # [price,name,born,broken,ext,extBar]
    def add(a,p,nm,b):
        ix=[i for i,l in enumerate(a) if l[1]==nm]
        if len(ix)>=(8 if nm=='S' else 1):a.pop(ix[0])
        a.append([p,nm,b,None,None,None])
    def scan(a,d,i):
        sl=L[i] if d==1 else -H[i];sc=d*C[i];hit=None
        for k in range(len(a)-1,-1,-1):
            l=a[k];p=d*l[0]
            if sl<p:
                if l[3] is None:l[3]=i
                if l[4] is None or sl<l[4]:l[4]=sl;l[5]=i
            if l[3] is not None:
                if sc>p:
                    a.pop(k)
                    if hit is None or l[1]!='S':hit=l
                elif i-l[3]>=2:a.pop(k)
        return hit
    sess={'A':[None]*4,'L':[None]*4};was={'A':False,'L':False}
    dh=dl=None;dhb=dlb=0;ih=il=None;ihb=ilb=0
    hH,hL=[],[];cH=cL=swH=swL=None;trend=0;mo=None
    St={}
    def emit(kind,i,x,**k):
        if events is not None:events.append(dict(kind=kind,i=i,t=B[i][0],arm=x.arm,armT=B[x.arm][0],d=x.d,entry=x.e,stop=x.s,target=x.t,rr=x.rr,pic=x.pic,**k))
    for d in (1,-1):
        x=S();x.d=d;x.st=0;x.mss=x.mssb=x.near=x.far=None;St[d]=x
    dUp=dDn=False
    for i in range(n):
        h=B[i][5];prevUp,prevDn=dUp,dDn;ap=A[i-1] if i and A[i-1] is not None else A[i]
        v=ph(i,10)
        if v is not None:add(bsl,v,'S',i-10)
        v=pl(i,10)
        if v is not None:add(ssl,v,'S',i-10)
        for nm,ins in (('A',h>=20),('L',2<=h<5)):
            q=sess[nm]
            if ins and not was[nm]:q[:]=[H[i],L[i],i,i]
            elif ins:
                if H[i]>q[0]:q[0]=H[i];q[2]=i
                if L[i]<q[1]:q[1]=L[i];q[3]=i
            if was[nm] and not ins:add(bsl,q[0],nm,q[2]);add(ssl,q[1],nm,q[3])
            was[nm]=ins
        nd=i>0 and ((B[i][0]//86400000!=B[i-1][0]//86400000) if utcday else B[i][7]!=B[i-1][7])
        if nd:
            add(bsl,dh,'PD',dhb);add(ssl,dl,'PD',dlb);dh,dl=H[i],L[i];dhb=dlb=i
        else:
            if dh is None or H[i]>dh:dh=H[i];dhb=i
            if dl is None or L[i]<dl:dl=L[i];dlb=i
        v=ph(i,3)
        if v is not None:ih=v;ihb=i-3
        v=pl(i,3)
        if v is not None:il=v;ilb=i-3
        body=abs(C[i]-O[i]);bg=ap is not None and body>=dispMult*ap and body>=.6*(H[i]-L[i])
        dUp=bg and C[i]>O[i];dDn=bg and C[i]<O[i]
        gU=i>1 and prevUp and L[i]>H[i-2] and L[i]-H[i-2]>=.1*ap
        gD=i>1 and prevDn and H[i]<L[i-2] and L[i-2]-H[i]>=.1*ap
        nh=i>0 and B[i][8]!=B[i-1][8]
        if nh and cH is not None:
            hc=C[i-1]
            if swH is not None and hc>swH:trend=1
            if swL is not None and hc<swL:trend=-1
            hH.append(cH);hL.append(cL)
            if len(hH)>5:hH.pop(0);hL.pop(0)
            if len(hH)==5:
                if hH[2]==max(hH):swH=hH[2]
                if hL[2]==min(hL):swL=hL[2]
        if nh or cH is None:cH,cL=H[i],L[i]
        else:cH=max(cH,H[i]);cL=min(cL,L[i])
        if i and B[i][6]!=B[i-1][6]:mo=O[i]
        sw={1:scan(ssl,1,i),-1:scan(bsl,-1,i)}
        inH={'all':True,'ny':8<=h<12,'lonny':2<=h<5 or 8<=h<12}[hours]
        for d in (1,-1):
            x=St[d];busy=St[-d].st>=2;sl=L[i] if d==1 else -H[i];sh=H[i] if d==1 else -L[i];sc=d*C[i];opp=bsl if d==1 else ssl
            ok=(not bias or trend==d) and (not mid or mo is None or sc<d*mo) and d in allow
            def close(r,out):
                T.append((x.arm,i,d,x.e,x.s,x.t,r,x.risk/x.e,B[x.arm][0]));x.st=0;emit('win' if out=='T' else 'loss',i,x,r=r)
            if x.st==3:
                stop=x.cur
                if sl<=d*stop:close(x.got+(x.left*d*(stop-x.e)/x.risk),'S')
                elif sh>=d*x.t:close(x.got+x.left*x.rr,'T')
                elif not x.be and exit!='tp' and sh>=d*x.e+x.risk:
                    x.be=True;x.cur=x.e
                    if exit=='half':x.got=.5;x.left=.5
            elif x.st==2:
                if sl<=d*x.e:
                    x.st=3;emit('fill',i,x)
                    if sl<=d*x.s:close(-1,'S')
                elif sh>=d*x.t or i-x.arm>=maxRet:x.st=0;emit('cancel',i,x,why='ran' if sh>=d*x.t else 'late')
            w=sw[d]
            if x.st<=1 and w is not None and ok and not busy and (not big or w[1]!='S'):
                x.st=1;x.sb=i;x.lvl=(w[1],w[0],w[2]);x.ext=w[4];x.eb=w[5];x.mss=x.mssb=x.near=x.far=None
            if x.st==1:
                if sc<x.ext or i-x.sb>maxW or busy:x.st=0
                else:
                    if sl<x.ext:x.ext=sl;x.eb=i;x.mssb=x.near=x.far=None
                    sp,sbx=(ih,ihb) if d==1 else (il,ilb)
                    if sp is not None and sbx<=x.eb and x.mssb is None:x.mss=d*sp;x.mssf=sbx
                    if (gU if d==1 else gD) and i-1>=x.eb:
                        x.near=L[i] if d==1 else -H[i];x.far=H[i-2] if d==1 else -L[i-2];x.fb=i-2
                    if x.far is not None and sl<=x.far:x.near=x.far=None
                    if x.mssb is None and x.mss is not None and x.mss>x.ext and sc>x.mss:x.mssb=i
                    if x.mssb is not None and x.near is not None and inH:
                        ss=x.ext-stopBuf*A[i];fr=max(sh,x.near);t1=None
                        for l in opp:
                            p=d*l[0]
                            if l[3] is None and p>fr and (t1 is None or p<t1):t1=p
                        x.st=0
                        if t1 is not None:
                            e=min(x.near,(t1+minR*ss)/(1+minR)) if entry=='auto' else x.near
                            rr=(t1-e)/(e-ss)
                            if e>=x.far and rr>=minR-.001:
                                x.e=round(d*e,rnd);x.s=round(d*ss,rnd);x.t=d*t1;x.rr=rr;x.arm=i;x.st=2;x.risk=abs(x.e-x.s) or 1e-9;x.cur=x.s;x.be=False;x.got=0;x.left=1
                                x.pic=dict(level=x.lvl,ext=(x.eb,d*x.ext),mss=(d*x.mss,x.mssf,x.mssb),fvg=(d*x.near,d*x.far,x.fb))
                                emit('order',i,x)
                                if log is not None:log.append((i,d,x.e,x.s,x.t))
    return T
