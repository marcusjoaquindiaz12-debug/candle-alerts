"""Draw one signal: candles, sweep, MSS, FVG, entry, stop and target."""
import io,os
from datetime import datetime
from daily import QUIET
from zoneinfo import ZoneInfo
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection,PatchCollection
from matplotlib.patches import Rectangle
PH=ZoneInfo('Asia/Manila')
WAIT=30*300_000 # an unfilled order is cancelled after 30 candles
BG,GRID,INK,DIM='#131722','#1f2431','#eceff5','#9aa1b1'
UP,DN,GOLD,BLUE='#26a69a','#ef5350','#f0b429','#5b9dff'
def fmt(when,f):return when.strftime(f.replace('%-','%#') if os.name=='nt' else f) # Windows writes 'no leading zero' differently
def ph(ms,f='%-I:%M %p'):return fmt(datetime.fromtimestamp(ms/1000,PH),f)
NAMES={'S':'swing','A':'Asia','L':'London','PD':"yesterday's"}

def draw(B,e,name,dec,past=15,tag=None,practice=False):
    """B = tagged bars up to now, e = order event from the engine. Returns PNG bytes.

    With tag, e is a preview: same drawing with the plan dashed and the MSS price still needed, tag goes in the title."""
    pre=tag is not None
    p,d,arm=e['pic'],e['d'],e['arm'];last=len(B)-1
    lvl,lpx,lbar=p['level'];mpx,mfrom,mbar=p['mss'];near,far,fbar=p['fvg'];xbar,xpx=p['ext']
    lo=max(0,min(max(lbar,arm-90),mfrom,xbar)-past);end=last+max(14,int((last-lo)*.34))
    f,ax=plt.subplots(figsize=(12,6.75),dpi=110,facecolor=BG);ax.set_facecolor(BG)
    for up,c in ((True,UP),(False,DN)):
        ix=[i for i in range(lo,last+1) if (B[i][4]>=B[i][1])==up]
        ax.add_collection(LineCollection([[(i,B[i][3]),(i,B[i][2])] for i in ix],colors=c,linewidths=1,zorder=3))
        ax.add_collection(PatchCollection([Rectangle((i-.33,min(B[i][1],B[i][4])),.66,abs(B[i][4]-B[i][1])) for i in ix],facecolor=c,edgecolor=c,linewidth=.6,zorder=3))
    en,st,tg=e['entry'],e['stop'],e['target']
    ys=[v for b in B[lo:last+1] for v in b[2:4]]+[st,tg,en];a,b=min(ys),max(ys);h=b-a
    ax.set_xlim(lo-1,end);ax.set_ylim(a-h*.14,b+h*.2)
    box=lambda x0,x1,y0,y1,c,al,z:ax.add_patch(Rectangle((x0,min(y0,y1)),x1-x0,abs(y1-y0),facecolor=c,alpha=al,edgecolor='none',zorder=z))
    box(arm,end,en,tg,UP,.06 if pre else .14,1);box(arm,end,en,st,DN,.07 if pre else .18,1);box(fbar,max(arm,last)+2,near,far,GOLD,.16 if pre else .38,2)
    if pre:ax.add_patch(Rectangle((fbar,min(near,far)),max(arm,last)+2-fbar,abs(near-far),facecolor='none',edgecolor=GOLD,ls='--',lw=1.4,zorder=4))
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
    say(xbar,xpx,f'1  Sweep of {NAMES[lvl]} {side}',(8,-d*24),ha='right')
    if pre:
        ax.plot([mfrom,end],[mpx,mpx],color=GOLD,lw=2,zorder=4)
        say(mfrom,mpx,'2  MSS not yet',(-6,0),ha='right',c=GOLD)
        # Label goes on the side of the line with more room from the entry, stop and target labels.
        off=h*.04;used=[v for y,o in ((tg,d),(en,d),(st,-d)) for v in (y,y+o*off)]
        side=max((d,-d),key=lambda o:min(abs(mpx+o*off-v) for v in used))
        ax.annotate(f"5M CLOSE {'ABOVE' if d==1 else 'BELOW'} THIS CONFIRMS",(end-.4,mpx),xytext=(0,side*11),textcoords='offset points',color=GOLD,fontsize=11,fontweight='bold',ha='right',va='center',zorder=6,bbox=halo)
    else:
        ax.plot([mfrom,mbar],[mpx,mpx],color=INK,lw=1.6,ls='--',zorder=4)
        say(mfrom,mpx,'2  MSS',(-6,0),ha='right')
    say(fbar,far,'3  FVG',(-6,0),ha='right',c=GOLD)
    risk=abs(en-st);pts=lambda v:f'{v:,.{dec}f} pts';mid=(arm+end)/2+.5;side='BUY' if d==1 else 'SELL'
    lines=((tg,UP,f"TARGET   +{pts(abs(tg-en))}   {e['rr']:.1f}R",d),(en,INK,f"4  {'PLANNED ' if pre else ''}{side} LIMIT",d),(st,DN,f'STOP   -{pts(risk)}   1R',-d))
    for y,c,t,o in lines:
        ax.plot([arm,end],[y,y],color=c,lw=1.8 if pre else 2,ls=(0,(5,4)) if pre else '-',zorder=4)
        ax.annotate(t,(mid,y),xytext=(0,o*11),textcoords='offset points',color=c,fontsize=11,fontweight='bold',ha='center',va='center',zorder=6)
    # Price tags on the right axis, pushed apart when levels sit close together.
    now=B[-1][4];tags=sorted([(tg,UP),(en,INK),(st,DN),(now,'#5d6578')]+([(mpx,GOLD)] if pre else []));pos=[];gap=h*1.34*.044
    for y,_ in tags:pos.append(y if not pos else max(y,pos[-1]+gap))
    ax.axhline(now,color='#5d6578',lw=1,ls=':',zorder=2)
    for (y,c),q in zip(tags,pos):
        ax.annotate(f'{y:,.{dec}f}',(1,q),xycoords=('axes fraction','data'),xytext=(6,0),textcoords='offset points',color=BG if c in(INK,UP,GOLD) else '#ffffff',
            fontsize=11,fontweight='bold',va='center',zorder=7,annotation_clip=False,bbox=dict(facecolor=c,edgecolor='none',boxstyle='square,pad=.32'))
    ax.yaxis.tick_right();ax.tick_params(colors=DIM,labelsize=9.5,length=0,pad=7)
    ax.yaxis.set_major_formatter(lambda v,_:'' if any(abs(v-q)<gap for q in pos) else f'{v:,.{0 if h>50 else dec}f}')
    tk=[i for i in range(lo,last+1) if B[i][0]%3600000==0];tk=tk[::max(1,len(tk)//8+1)]
    ax.set_xticks(tk,[ph(B[i][0],'%-I %p') for i in tk])
    ax.grid(color=GRID,lw=.7);ax.set_axisbelow(True)
    for s in ax.spines.values():s.set_visible(False)
    ax.set_title(f"{name} 5M   {side} PREVIEW   {tag}" if pre else f"{'PRACTICE, DO NOT TRADE   ' if practice else ''}{name} 5M   {side} LIMIT   {e['rr']:.1f}R",loc='left',color=GOLD if pre or practice else UP if d==1 else DN,fontsize=15,fontweight='bold',pad=12)
    ax.set_title(ph(e['armT']+300000,'%a %b %-d, %-I:%M %p')+' PH time',loc='right',color=DIM,fontsize=11,pad=12)
    ax.text(.5,-.085,'NOT A SIGNAL YET. Do not place the order until it confirms.' if pre else f"Cancel if not filled by {ph(e['armT']+300000+WAIT)} PH",transform=ax.transAxes,color=GOLD,fontsize=11.5,ha='center',va='top')
    o=io.BytesIO();f.savefig(o,format='png',facecolor=BG,bbox_inches='tight',pad_inches=.25);plt.close(f);return o.getvalue()

def draw_daily(D,e,name,dec,show=45):
    """The daily buy: D = sessions from daily.py, e = its order event. Returns PNG bytes."""
    n=e['i'];lo=max(0,n-show);last=len(D)-1;end=last+13;en,st=e['entry'],e['stop']
    f,ax=plt.subplots(figsize=(12,6.75),dpi=110,facecolor=BG);ax.set_facecolor(BG)
    for i in range(lo,last+1):
        o,h,l,c=D[i][1:5];k=UP if c>=o else DN
        ax.plot([i,i],[l,h],color=k,lw=1.3,zorder=3);ax.add_patch(Rectangle((i-.33,min(o,c)),.66,max(abs(c-o),1e-9),facecolor=k,edgecolor=k,lw=.6,zorder=3))
    ys=[v for x in D[lo:last+1] for v in x[2:4]]+[st];a,b=min(ys),max(ys);h=b-a;ax.set_xlim(lo-1,end);ax.set_ylim(a-h*.12,b+h*.1)
    ax.add_patch(Rectangle((n-.5,st),end-n+.5,en-st,facecolor=DN,alpha=.18,edgecolor='none',zorder=1))
    w=D[n-1];ax.add_patch(Rectangle((n-1.5,w[3]),1,w[2]-w[3],facecolor=GOLD,alpha=.16,edgecolor=GOLD,lw=1.4,zorder=2))
    halo=dict(facecolor=BG,edgecolor='none',alpha=.8,pad=1.5)
    ax.annotate(f'1  {QUIET} days without a buy' if e.get('quiet') else f"1  Weak close: bottom {max(1,round(e['strength']*100))}% of the day",(n-1,w[3]),xytext=(n-3,st),color=GOLD,fontsize=11,ha='right',va='center',zorder=6,bbox=halo,arrowprops=dict(arrowstyle='-',color=GOLD,lw=1.2,shrinkB=2))
    for y,c,t,o in ((en,INK,'2  BUY AT MARKET',1),(st,DN,f'STOP   -{en-st:,.{dec}f} pts   1R',-1)):
        ax.plot([n-.5,end],[y,y],color=c,lw=2,zorder=4);ax.annotate(t,((n+end)/2,y),xytext=(0,o*11),textcoords='offset points',color=c,fontsize=11,fontweight='bold',ha='center',va='center',zorder=6,bbox=halo)
    ax.yaxis.tick_right();ax.tick_params(colors=DIM,labelsize=9.5,length=0,pad=7);gap=h*.05
    for y,c in ((en,INK),(st,DN)):ax.annotate(f'{y:,.{dec}f}',(1,y),xycoords=('axes fraction','data'),xytext=(6,0),textcoords='offset points',color=BG if c==INK else '#ffffff',fontsize=11,fontweight='bold',va='center',zorder=7,annotation_clip=False,bbox=dict(facecolor=c,edgecolor='none',boxstyle='square,pad=.32'))
    ax.yaxis.set_major_formatter(lambda v,_:'' if min(abs(v-en),abs(v-st))<gap else f'{v:,.0f}')
    tk=list(range(lo,last+1))[::6];ax.set_xticks(tk,[fmt(datetime.fromordinal(D[i][5]),'%b %-d') for i in tk]);ax.grid(color=GRID,lw=.7);ax.set_axisbelow(True)
    for s in ax.spines.values():s.set_visible(False)
    ax.set_title(f"{name} {'BACKUP' if e.get('quiet') else 'DAILY'}   BUY",loc='left',color=UP,fontsize=15,fontweight='bold',pad=12)
    ax.set_title(ph(e['t']+300_000,'%a %b %-d, %-I:%M %p')+' PH time',loc='right',color=DIM,fontsize=11,pad=12)
    ax.text(.5,-.085,'No target. Hold until the SELL alert, usually 3 to 4 days.',transform=ax.transAxes,color=GOLD,fontsize=11.5,ha='center',va='top')
    o=io.BytesIO();f.savefig(o,format='png',facecolor=BG,bbox_inches='tight',pad_inches=.25);plt.close(f);return o.getvalue()
