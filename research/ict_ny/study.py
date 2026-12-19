"""Run from private directory with restored EURUSD.zip and GBPUSD.zip."""
from zipfile import ZipFile
from hashlib import sha256
import pandas as pd
import numpy as np

def load(pair,side):
    with ZipFile(pair+'.zip') as z:
        a=pd.concat([pd.read_csv(z.open(f'{pair.lower()}_m1_{side}_{y}.csv.gz'),compression='gzip',
            index_col=0,parse_dates=[0],date_format='ISO8601') for y in range(2015,2022)])
    assert a.index.is_unique and a.index.is_monotonic_increasing
    a=a[a.is_active_quote==1].drop(columns='is_active_quote')
    assert a.notna().all().all() and (a.high>=a.low).all()
    return a

def prepare():
    for pair,digest in [('EURUSD','ce7a82e08c1088e003917b1cd4908f194c9fa8245d30ef61fa5401f7571a042d'),
                        ('GBPUSD','61cd11f9ef53493579bf42f9e97eba493e2fb8e3141bbb6747021fdb25f166b5')]:
        with open(pair+'.zip','rb') as f:
            if sha256(f.read()).hexdigest()!=digest:
                raise ValueError(pair)
    q=load('EURUSD','bid').join(load('EURUSD','ask').add_prefix('a'),how='inner')
    assert (q.aopen>=q.open).all()
    gb=load('GBPUSD','bid')
    agg=dict(open='first',high='max',low='min',close='last',volume='sum')
    b=q.resample('5min').agg(agg).dropna().join(gb.resample('5min').agg(agg).dropna().add_prefix('g'),how='inner')
    return q,b

def signals(b):
    h,l,c,o=b.high,b.low,b.close,b.open
    ny=b.index.tz_convert('America/New_York')
    day=(ny.tz_localize(None)-pd.Timedelta(hours=17)).date
    vw=((h+l+c)/3*b.volume).groupby(day).cumsum()/b.volume.groupby(day).cumsum()
    hourly=b.resample('h').agg(dict(high='max',low='min',close='last')).dropna()
    prev=hourly.close.shift()
    ema=prev.ewm(span=20,adjust=False).mean()
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    tr.iloc[13]=tr.iloc[:14].mean()
    atr=tr.iloc[13:].ewm(alpha=1/14,adjust=False).mean().reindex(c.index)
    i=pd.Series(np.arange(len(c)),index=c.index)
    window=(ny.hour*60+ny.minute>=575)&(ny.hour<11)
    out={}
    for s in (1,-1):
        # Reflect shorts into long coordinates.
        lo,hi,g=(l,h,b.glow) if s==1 else (-h,-l,-b.ghigh)
        close=s*c
        bias=((s*prev>s*ema)&(s*prev>(hourly.low if s==1 else -hourly.high).rolling(3).min().shift(2)))
        bias=bias.reindex(c.index.floor('h')).set_axis(c.index)
        pivot=(lo.shift(3)<=lo.shift(4).rolling(3).min())&(lo.shift(3)<lo.rolling(3).min())
        x=lo.shift(3).where(pivot).ffill()
        y=g.shift(3).where(pivot).ffill()
        raw=(((lo<x)&(g>=y))|((lo>=x)&(g<y)))&(close>s*o)
        smt=i-i.where(raw).ffill()<=25
        gap=(lo.shift(2)-hi>=.15*atr)&(close.shift()<s*o.shift())
        top=lo.shift(2).where(gap).ffill()
        bot=hi.where(gap).ffill()
        cross=(close>top)&(close.shift()<=top)&((c-o).abs()>=.45*(h-l).clip(lower=.00001))
        inv=cross & (cross.groupby(gap.cumsum()).cumsum()==1)
        bottom=bot.where(inv).ffill()
        hit=(i-i.where(inv).ffill()).between(1,15)&(lo<=top.where(inv).ffill())&~(close<bottom).groupby(inv.cumsum()).cummax()
        swing=lo.rolling(5).min()
        for name,cond in [('full',bias&smt&hit),('noSMT',bias&hit),('noH1',smt&hit),('noIFVG',bias&smt)]:
            risk=np.maximum(.5*atr,close-(swing if name=='noIFVG' else np.minimum(swing,bottom))+.25*atr)
            out[name,s]=risk.where(cond&window&(close>=s*vw))
    for name in ('full','noSMT','noH1','noIFVG'):
        a,d=out[name,1],out[name,-1]
        r=(a.fillna(0)-d.fillna(0))[a.isna()^d.isna()]
        yield name,r.groupby(r.index.tz_convert('America/New_York').date).head(1)

def execute(path,s,r,k):
    slip=k*.00001
    entry=s*path[0,3 if s==1 else 0]+slip
    stop=-r
    realized=0
    size=1
    for j,row in enumerate(path):
        op,hi,lo=row[:3] if s==1 else -row[[3,5,4]]
        op,hi,lo=op-entry,hi-entry,lo-entry
        if j==len(path)-1:
            realized+=size*(op-slip)
            break
        if lo<=stop:
            realized+=size*(min(op,stop)-slip)
            break
        if size==1 and hi>=r:
            realized=.6*r
            size=.4
        if hi>=2*r:
            realized+=size*2*r
            break
        if size<1 and j%5==4:
            stop=.05*r
    return (realized-.00007*k)/r

def ci(v,mask=None):
    n=len(v)
    starts=np.random.default_rng(42).integers(n,size=(5000,(n+4)//5,1))
    idx=((starts+np.arange(5))%n).reshape(5000,-1)[:,:n]
    values=np.asarray(v)[idx].mean(axis=1)
    if mask is not None:
        values=values/np.asarray(mask)[idx].mean(axis=1)
    return np.quantile(values,[.025,.975]).round(4)

def run(q,b,strict=True):
    data=q[['open','high','low','aopen','ahigh','alow']].to_numpy()
    scores=[]
    for name,events in signals(b):
        for t,r in events.items():
            entry=t+pd.Timedelta(minutes=5)
            end=t.tz_convert('America/New_York').replace(hour=15,minute=55)
            start,finish=q.index.searchsorted([entry,end.tz_convert('UTC')])
            if finish>=len(q) or q.index[start]!=entry or q.index[finish]!=end or (strict and finish-start!=(end-entry).total_seconds()/60):
                scores.append([name,t.year,t.date(),False,None,None,None,None])
                continue
            path=data[start:finish+1]
            scores.append([name,t.year,t.date(),True,*[execute(path,np.sign(r),abs(r),k) for k in (0,1,2)],execute(path,-np.sign(r),abs(r),1)])
    f=pd.DataFrame(scores,columns='model year day ok spread net stress reverse'.split())
    for test in (False,True):
        z=f[(f.year>=2020)==test]
        print('Validation' if test else 'Development')
        print('Excluded',z[~z.ok].groupby('model').size().to_dict())
        good=z[z.ok]
        ny=b.index.tz_convert('America/New_York')
        days=pd.Index(ny[((ny.year>=2020)==test)&(ny.hour==10)].date).unique()
        days=[d for d in days if d.weekday()<5 and d not in set(z.day[~z.ok])]
        daily=good.pivot(index='day',columns='model',values='net').reindex(days).fillna(0)
        print('Sessions',len(days))
        for m,a in good.groupby('model'):
            series=a.set_index('day').net.reindex([d for d in pd.Index(ny[((ny.year>=2020)==test)&(ny.hour==10)].date).unique() if d.weekday()<5 and d not in set(z.day[(~z.ok)&(z.model==m)])])
            assert series.count()==len(a)
            print(m,len(a),a[['spread','net','stress','reverse']].mean().round(4).to_dict(),
                  'win',round((a.net>0).mean(),3),'CI',ci(series.fillna(0),series.notna()),'daily full minus model',round((daily.full-daily[m]).mean(),5),ci(daily.full-daily[m]))
            if m=='full':
                print('Paired advantage CI',ci((series-a.set_index('day').reverse).fillna(0),series.notna()))
                print(a.groupby('year').net.agg(['size','mean']).round(4))
if __name__=='__main__':
    q,b=prepare()
    run(q,b)
    print("Post hoc missing-minute sensitivity, next available quote with bar-count stop updates")
    run(q,b,False)
