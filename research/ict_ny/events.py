"""Run python events.py alongside study.py from a verified private archive directory."""
from study import prepare, load, pd, np


def inputs():
    q,b=prepare()
    g=load('GBPUSD','bid').join(load('GBPUSD','ask').add_prefix('a'),how='inner')
    assert (g.aopen>=g.open).all()
    agg=dict(open='first',high='max',low='min',close='last',volume='sum')
    swapped=g.resample('5min').agg(agg).dropna().join(
        q.resample('5min').agg(agg).dropna().add_prefix('g'),how='inner')
    return [(q,b),(g,swapped)]


def features(b):
    h,l,c,o=b.high,b.low,b.close,b.open
    ny=b.index.tz_convert('America/New_York')
    day=ny.normalize()
    minute=ny.hour*60+ny.minute
    keep=(minute>=575)&(minute<660)&(ny.weekday<5)
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    tr.iloc[13]=tr.iloc[:14].mean()
    atr=tr.iloc[13:].ewm(alpha=1/14,adjust=False).mean().reindex(c.index)
    i=pd.Series(np.arange(len(c)),index=c.index)
    frames=[]
    for s in [1,-1]:
        lo,hi,g=(l,h,b.glow) if s==1 else (-h,-l,-b.ghigh)
        close=s*c
        pivot=(lo.shift(3)<=lo.shift(4).rolling(3).min())&(lo.shift(3)<lo.rolling(3).min())
        x=lo.shift(3).where(pivot).ffill()
        y=g.shift(3).where(pivot).ffill()
        raw=(((lo<x)&(g>=y))|((lo>=x)&(g<y)))&(close>s*o)
        gap=(lo.shift(2)-hi>=.15*atr)&(close.shift()<s*o.shift())
        top=lo.shift(2).where(gap).ffill()
        bot=hi.where(gap).ffill()
        cross=(close>top)&(close.shift()<=top)&((c-o).abs()>=.45*(h-l).clip(lower=.00001))
        inv=cross & (cross.groupby(gap.cumsum()).cumsum()==1)
        bottom=bot.where(inv).ffill()
        groups=inv.cumsum()
        hit=(i-i.where(inv).ffill()).between(1,15)&(lo<=top.where(inv).ffill())&~(close<bottom).groupby(groups).cummax()
        hit=hit&(hit.groupby(groups).cumsum()==1)
        prev=lo.shift().rolling(12).min()
        sweep=((lo<prev)&(close>prev)).rolling(7).max()
        strong=(c-o).abs()/atr.shift()
        mid=(hi.shift().rolling(48).max()+lo.shift().rolling(48).min())/2
        asia=lo.where(minute<180).groupby(day).cummin().groupby(day).ffill()
        london=((minute>=180)&(minute<570)&(lo<asia)&(close>asia)).groupby(day).cummax()
        trend=(close.shift()-close.shift(13))/atr
        f=pd.DataFrame(dict(s=s,day=day,month=ny.year*100+ny.month,minute=minute,
            atr=atr,body=s*(c-o)/atr,trend=trend,A=hit,B=raw,
            C=sweep.where(inv).ffill()>0,D=strong.where(inv).ffill()>=1,
            E=trend>0,F=close<mid,G=london),index=c.index)
        frames.append(f[keep].dropna())
    return pd.concat(frames).sort_index()


def pairs(f,family):
    matches=[]
    count=0
    for month,m in f.groupby('month'):
        used=set()
        events=m[m[family]]
        events=events[~events.index.duplicated(keep=False)].drop_duplicates('day')
        count+=len(events)
        controls=m[~m.groupby(level=0)[family].transform('any')]
        for t,a in events.iterrows():
            pool=controls[(controls.s==a.s)&(controls.day!=a.day)&~controls.day.isin(used)
                &(np.sign(controls.trend)==np.sign(a.trend))&(np.sign(controls.body)==np.sign(a.body))
                &(controls.atr/a.atr).between(2/3,1.5)]
            if pool.empty:
                continue
            distance=(np.log(pool.atr/a.atr).abs()+(pool.body-a.body).abs()+
                (pool.trend-a.trend).abs()+(pool.minute-a.minute).abs()/85)
            u=distance.idxmin()
            used.add(pool.loc[u,'day'])
            matches.append(dict(a,event=t,control=u))
    return count,pd.DataFrame(matches)


def measure(q,t,s):
    a=q.reindex(t)
    b=q.reindex(t+pd.Timedelta(minutes=30))
    start=(a.open+a.aopen).to_numpy()/2
    end=(b.open+b.aopen).to_numpy()/2
    spread=((a.aopen-a.open).to_numpy()+(b.aopen-b.open).to_numpy())*5000
    gross=s*(end-start)*10000
    return gross,gross-spread


def estimate(a,flag):
    use=a[flag] if flag in 'CDEFG' else pd.Series(True,index=a.index)
    pos,other=a[use],a[~use]
    totals=pd.DataFrame(dict(n=use.astype(int),x=a.delta*use,
        m=(~use).astype(int),y=a.delta*(~use))).groupby(a.month).sum().to_numpy()
    k=len(totals)
    draws=np.random.default_rng(42).integers(k,size=(10000,k))
    n,x,m,y=totals[draws].sum(axis=1).T
    with np.errstate(invalid='ignore',divide='ignore'):
        boot=x/n
        diff=pos.delta.mean()
        if len(other):
            boot-=y/m
            diff-=other.delta.mean()
    lower=np.quantile(boot,.05/7)
    return [len(pos),len(other),pos.gross.mean(),pos.delta.mean(),diff,lower,
            pos.quote.mean()-.9,pos.quote.mean()-1.8]


def report(q,b,label):
    f=features(b)
    prior={}
    print(label,'N group, N other, mid, excess, contrast, adjusted lower, net, stress (pips)')
    for window in ('dev','validation'):
        for family in 'AB':
            n,a=pairs(f[(f.month<202001)==(window=='dev')],family)
            s=a.s.to_numpy()
            a['gross'],a['quote']=measure(q,a.event+pd.Timedelta(minutes=5),s)
            a['delta']=a.gross-measure(q,a.control+pd.Timedelta(minutes=5),s)[0]
            print(window,family,'events, matched, complete',n,len(a),len(a.dropna()))
            a=a.dropna()
            assert a.day.is_unique and a.control.dt.date.is_unique
            for flag in ('ACDEFG' if family=='A' else 'B'):
                r=estimate(a,flag)
                status=''
                if window=='dev':
                    prior[flag]=r[4]
                else:
                    passed=(prior[flag]>0 and r[0]>=50 and (flag in 'AB' or r[1]>=50)
                        and r[5]>0 and r[3]>0 and r[6]>0 and r[7]>0)
                    status='PASS' if passed else 'STOP'
                print(flag,*r[:2],*(f'{v:.3f}' for v in r[2:]),status)


if __name__=='__main__':
    for (q,b),label in zip(inputs(),['EURUSD','GBPUSD descriptive']):
        report(q,b,label)
