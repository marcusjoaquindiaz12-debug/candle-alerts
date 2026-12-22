"""Draw one signal: candles, sweep, MSS, FVG, entry, stop and target."""
import io
from datetime import datetime
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PatchCollection
from matplotlib.patches import Rectangle
from engine import Z
BG,GRID,INK,DIM='#191919','#2b2b2b','#f2f2f2','#a8a8a8'
UP,DN,GOLD,BLUE='#0aac23','#dc3c3d','#d6a01e','#5b9dff'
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
    ax.set_xlim(lo-1,end+13);ax.set_ylim(a-h*.12,b+h*.12)
    box=lambda x0,x1,y0,y1,c,al,z:ax.add_patch(Rectangle((x0,min(y0,y1)),x1-x0,abs(y1-y0),facecolor=c,alpha=al,edgecolor='none',zorder=z))
    box(arm,end,en,tg,UP,.14,1);box(arm,end,en,st,DN,.18,1);box(fbar,max(arm,last)+2,near,far,GOLD,.38,2)
    halo=dict(facecolor=BG,edgecolor='none',alpha=.8,pad=1.5)
    say=lambda x,y,t,off,ha='center',va='center',c=INK:ax.annotate(t,(x,y),xytext=off,textcoords='offset points',color=c,fontsize=11,ha=ha,va=va,zorder=6,bbox=halo)
    s0=max(lbar,lo)
    ax.plot([s0,xbar],[lpx,lpx],color=BLUE,lw=1.6,zorder=4)
    side='low' if d==1 else 'high'
    ax.plot([xbar],[xpx-d*h*.015],marker='^' if d==1 else 'v',color=BLUE,ms=9,zorder=5)
    say(xbar,xpx,f'Sweep of {NAMES[lvl]} {side}',(0,-d*24))
    ax.plot([mfrom,mbar],[mpx,mpx],color=INK,lw=1.6,ls='--',zorder=4)
    say(mfrom,mpx,'MSS',(-6,0),ha='right')
    say(fbar,far,'FVG',(-6,0),ha='right',c=GOLD)
    for y,t,c in ((tg,'Target',UP),(en,'Entry',INK),(st,'Stop',DN)):
        ax.plot([arm,end],[y,y],color=c,lw=2,zorder=4)
    # Price tags on the right, pushed apart when levels sit close together.
    tags=sorted([(tg,'Target'),(en,'Entry'),(st,'Stop')]);pos=[];gap=h*1.24*.045
    for y,_ in tags:pos.append(y if not pos else max(y,pos[-1]+gap))
    for (y,t),q in zip(tags,pos):
        ax.annotate(f'{t}  {y:,.{dec}f}',(end,y),xytext=(end+.6,q),color=INK,fontsize=12,fontweight='bold',va='center',zorder=6)
    ax.yaxis.tick_left();ax.tick_params(colors=DIM,labelsize=9,length=0)
    ax.yaxis.set_major_formatter(lambda v,_:f'{v:,.{0 if h>50 else dec}f}')
    tk=[i for i in range(lo,last+1) if datetime.fromtimestamp(B[i][0]/1000,Z).minute==0]
    tk=tk[::max(1,len(tk)//8+1)]
    ax.set_xticks(tk,[datetime.fromtimestamp(B[i][0]/1000,Z).strftime('%H:%M') for i in tk])
    ax.grid(color=GRID,lw=.7);ax.set_axisbelow(True)
    for s in ax.spines.values():s.set_visible(False)
    day=datetime.fromtimestamp(e['armT']/1000,Z).strftime('%b %d')
    ax.set_title(f"{name} 5M   {'BUY' if d==1 else 'SELL'} LIMIT   {e['rr']:.1f}R",loc='left',color=INK,fontsize=15,fontweight='bold',pad=12)
    ax.set_title(f'{day}, New York time',loc='right',color=DIM,fontsize=10,pad=12)
    o=io.BytesIO();f.savefig(o,format='png',facecolor=BG,bbox_inches='tight',pad_inches=.25);plt.close(f);return o.getvalue()
