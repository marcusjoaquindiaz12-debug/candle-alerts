"""Draw one signal: candles, sweep, MSS, FVG, entry, stop and target."""
import io
from datetime import datetime
from zoneinfo import ZoneInfo
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PatchCollection
from matplotlib.patches import Rectangle
PH=ZoneInfo('Asia/Manila')
BG,GRID,INK,DIM='#191919','#2b2b2b','#f2f2f2','#a8a8a8'
UP,DN,GOLD,BLUE='#0aac23','#dc3c3d','#d6a01e','#5b9dff'
def ph(ms,f='%-I:%M %p'):return datetime.fromtimestamp(ms/1000,PH).strftime(f)
NAMES={'S':'swing','A':'Asia','L':'London','PD':"yesterday's"}

def draw(B,e,name,dec,past=15,ahead=16):
    """B = tagged bars up to now, e = order event from the engine. Returns PNG bytes."""
    p,d,arm=e['pic'],e['d'],e['arm'];last=len(B)-1
    lvl,lpx,lbar=p['level'];mpx,mfrom,mbar=p['mss'];near,far,fbar=p['fvg'];xbar,xpx=p['ext']
    lo=max(0,min(max(lbar,arm-90),mfrom,xbar)-past);end=last+ahead
    f,ax=plt.subplots(figsize=(12,6.75),dpi=110,facecolor=BG);ax.set_facecolor(BG)
    for up,c in ((True,UP),(False,DN)):
        ix=[i for i in range(lo,last+1) if (B[i][4]>=B[i][1])==up]
        ax.add_collection(LineCollection([[(i,B[i][3]),(i,B[i][2])] for i in ix],colors=c,linewidths=1,zorder=3))
        ax.add_collection(PatchCollection([Rectangle((i-.33,min(B[i][1],B[i][4])),.66,abs(B[i][4]-B[i][1])) for i in ix],facecolor=c,edgecolor=c,linewidth=.6,zorder=3))
    en,st,tg=e['entry'],e['stop'],e['target']
    ys=[v for b in B[lo:last+1] for v in b[2:4]]+[st,tg,en];a,b=min(ys),max(ys);h=b-a
    ax.set_xlim(lo-1,end+13);ax.set_ylim(a-h*.14,b+h*.2)
    box=lambda x0,x1,y0,y1,c,al,z:ax.add_patch(Rectangle((x0,min(y0,y1)),x1-x0,abs(y1-y0),facecolor=c,alpha=al,edgecolor='none',zorder=z))
    box(arm,end,en,tg,UP,.14,1);box(arm,end,en,st,DN,.18,1);box(fbar,max(arm,last)+2,near,far,GOLD,.38,2)
    # Trading hours: London 02-05 and New York 08-12, New York time.
    for nm,hrs in (('LONDON',range(2,5)),('NEW YORK',range(8,12))):
        run=[]
        for i in range(lo,last+2):
            if i<=last and B[i][5] in hrs:run.append(i)
            elif run:
                ax.axvspan(run[0]-.5,run[-1]+.5,color='#ffffff',alpha=.045,lw=0,zorder=0)
                if len(run)>8:ax.text((run[0]+run[-1])/2,b+h*.185,nm,color=DIM,fontsize=9,ha='center',va='top',zorder=2)
                run=[]
    halo=dict(facecolor=BG,edgecolor='none',alpha=.8,pad=1.5)
    say=lambda x,y,t,off,ha='center',va='center',c=INK:ax.annotate(t,(x,y),xytext=off,textcoords='offset points',color=c,fontsize=11,ha=ha,va=va,zorder=6,bbox=halo)
    s0=max(lbar,lo)
    ax.plot([s0,xbar],[lpx,lpx],color=BLUE,lw=1.6,zorder=4)
    side='low' if d==1 else 'high'
    ax.plot([xbar],[xpx-d*h*.015],marker='^' if d==1 else 'v',color=BLUE,ms=9,zorder=5)
    say(xbar,xpx,f'1  Sweep of {NAMES[lvl]} {side}',(0,-d*24))
    ax.plot([mfrom,mbar],[mpx,mpx],color=INK,lw=1.6,ls='--',zorder=4)
    say(mfrom,mpx,'2  MSS',(-6,0),ha='right')
    say(fbar,far,'3  FVG',(-6,0),ha='right',c=GOLD)
    for y,t,c in ((tg,'Target',UP),(en,'Entry',INK),(st,'Stop',DN)):
        ax.plot([arm,end],[y,y],color=c,lw=2,zorder=4)
    # Price tags on the right, pushed apart when levels sit close together.
    risk=abs(en-st);pts=lambda v:f'{v:,.{dec}f} pts'
    tags=sorted([(tg,'Target',f"+{pts(abs(tg-en))}  ({e['rr']:.1f}R)"),(en,'4  Entry','limit order'),(st,'Stop',f'-{pts(risk)}  (1R)')]);pos=[];gap=h*1.34*.085
    for y,*_ in tags:pos.append(y if not pos else max(y,pos[-1]+gap))
    for (y,t,sub),q in zip(tags,pos):
        ax.annotate(f'{t}  {y:,.{dec}f}',(end,y),xytext=(end+.8,q),color=INK,fontsize=12.5,fontweight='bold',va='center',zorder=6)
        ax.annotate(sub,(end+.8,q),xytext=(0,-15),textcoords='offset points',color=DIM,fontsize=9.5,va='center',zorder=6)
    ax.yaxis.tick_left();ax.tick_params(colors=DIM,labelsize=9,length=0)
    ax.yaxis.set_major_formatter(lambda v,_:f'{v:,.{0 if h>50 else dec}f}')
    tk=[i for i in range(lo,last+1) if B[i][0]%3600000==0]
    tk=tk[::max(1,len(tk)//8+1)]
    ax.set_xticks(tk,[ph(B[i][0],'%-I %p') for i in tk])
    ax.grid(color=GRID,lw=.7);ax.set_axisbelow(True)
    for s in ax.spines.values():s.set_visible(False)
    ax.set_title(f"{name} 5M   {'BUY' if d==1 else 'SELL'} LIMIT   {e['rr']:.1f}R",loc='left',color=UP if d==1 else DN,fontsize=15,fontweight='bold',pad=12)
    ax.set_title(ph(e['armT']+300000,'%a %b %-d, %-I:%M %p')+' Philippine time',loc='right',color=DIM,fontsize=11,pad=12)
    o=io.BytesIO();f.savefig(o,format='png',facecolor=BG,bbox_inches='tight',pad_inches=.25);plt.close(f);return o.getvalue()
