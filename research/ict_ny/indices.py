"""Private input NQ.zip and ES.zip. Run with Python 3.12, pandas 2.2.3 and numpy 2.3.5."""
from hashlib import sha256
import pandas as pd
import numpy as np
from study import signals
from events import features, pairs

NY='America/New_York'
HASH={'NQ':'b98f08a0fd35255c09232d41da10ee84559587067b48e942cccdbe37b0b888c4',
      'ES':'a2342f9d64695d8ecb618a907600b4de0b1433ba65d25c1f0ac3d0566ab9a72f'}
MINUTES=1096*1440


def read(p):
    path=p+'.zip'
    with open(path,'rb') as f:
        if sha256(f.read()).hexdigest()!=HASH[p]:
            raise ValueError('Archive mismatch')
    q=pd.read_csv(path,nrows=MINUTES,index_col=0,parse_dates=[0],date_format='ISO8601')
    assert q.index.equals(pd.date_range('2022-01-01',periods=MINUTES,freq='min',tz='UTC'))
    assert q.notna().all().all() and (q.volume>=0).all()
    assert (q.high>=q[['open','close','low']].max(axis=1)).all()
    assert (q.low<=q[['open','close']].min(axis=1)).all()
    assert ((q.volume>0)==(q.is_active_quote==1)).all()
    return q[['open','high','low','close','volume']]


def eligible(q,end):
    active=q.volume.gt(0)
    ny=q.index.tz_convert(NY)
    m=ny.hour*60+ny.minute
    days=set(ny[ny.weekday<5].normalize())
    for lo,hi in [(0,180),(180,575),(575,end+1)]:
        part=active[(m>=lo)&(m<hi)]
        d=part.index.tz_convert(NY).normalize()
        runs=(~part).groupby([d,part.cumsum()]).cumsum()
        valid=(part.groupby(d).size()==hi-lo)&part.groupby(d).any()&(runs.groupby(d).max()<=10)
        days &= set(valid.index[valid])
    return days


def bars(q):
    return q[q.volume>0].resample('5min').agg(dict(open='first',high='max',
        low='min',close='last',volume='sum')).dropna()


def simulate(path,s,r):
    entry=s*path[0,0]
    stop=-r
    realized=0.
    size=1.
    for j,(o,h,l,v) in enumerate(path):
        if v>0:
            op=s*o-entry
            if j==len(path)-1:
                return realized+size*op
            low,high=(l-entry,h-entry) if s==1 else (-h-entry,-l-entry)
            if low<=stop:
                return realized+size*min(op,stop)
            if size==1 and high>=r:
                realized=.6*r
                size=.4
            if high>=2*r:
                return realized+size*2*r
        if size<1 and j%5==4:
            stop=.05*r
    raise ValueError('Missing end quote')


def bound(x,months,other=None):
    cols=[x] if other is None else [x,other]
    matrix=pd.DataFrame(np.column_stack(cols))
    grouped=matrix.groupby(np.asarray(months))
    total=grouped.sum().values
    counts=grouped.count().values
    k=len(total)
    draws=np.random.default_rng(42).integers(k,size=(10000,k))
    with np.errstate(invalid='ignore'):
        means=total[draws].sum(1)/counts[draws].sum(1)
    effect=means[:,0] if other is None else means[:,0]-means[:,1]
    return np.quantile(effect,.05/8)


def session(t):
    return t.tz_convert(NY).normalize()


def strategy(q,b,days,cost):
    data=q[['open','high','low','volume']].to_numpy()
    print('model candidates eligible N grossR netR stressR reverseNetR netLower diffLower grossPoints winRate')
    for name,risk in signals(b):
        rows=[]
        for t,r in risk.items():
            if session(t) not in days:
                continue
            start=q.index.get_loc(t)+5
            end=q.index.get_loc(session(t)+pd.Timedelta(minutes=955))
            if min(data[start,3],data[end,3])<=0:
                continue
            path=data[start:end+1]
            d=abs(r)
            pnl=simulate(path,np.sign(r),d)
            rev=simulate(path,-np.sign(r),d)
            rows.append([t.year,t.month,d,pnl,rev])
        a=pd.DataFrame(rows,columns=['year','month','risk','pnl','rev'])
        assert np.isfinite(a.values).all() and (a.risk>0).all()
        for test in (False,True):
            z=a[(a.year==2024)==test]
            candidates=risk[(risk.index.year==2024)==test]
            net=(z.pnl-cost)/z.risk
            stress=(z.pnl-2*cost)/z.risk
            reverse=(z.rev-cost)/z.risk
            m=z.year*100+z.month
            low=bound(net,m)
            gap=bound(net-reverse,m)
            result='exploratory'
            if not test:
                dev=net.mean()
                result='dev'
            elif name=='full':
                result='PASS' if dev>0 and len(z)>=50 and low>0 and gap>0 and stress.mean()>0 else 'STOP'
            stats=[(z.pnl/z.risk).mean(),net.mean(),stress.mean(),reverse.mean(),low,gap,z.pnl.mean(),(net>0).mean()]
            print(name,len(candidates),sum(session(t) in days for t in candidates.index),len(z),
                  *(round(v,5) for v in stats),result)


def events(q,b,days,cost):
    f=features(b)
    f=f[f.day.isin(days)]
    quotes=q.open.where(q.volume>0)
    prior={}
    print('flag N other grossPoints excess contrast lower netPoints stressPoints')
    for test in (False,True):
        for family in 'AB':
            n,a=pairs(f[(f.month>=202401)==test],family)
            for tag in ('event','control'):
                t=a[tag]+pd.Timedelta(minutes=5)
                a[tag+'move']=a.s*(quotes.reindex(t+pd.Timedelta(minutes=30)).values-quotes.reindex(t).values)
            print('validation' if test else 'dev',family,n,len(a),len(a.dropna()))
            a=a.dropna()
            assert a.day.is_unique and a.control.dt.date.is_unique
            excess=a.eventmove-a.controlmove
            for flag in ('ACDEFG' if family=='A' else 'B'):
                subgroup=flag not in 'AB'
                use=a[flag] if subgroup else pd.Series(True,index=a.index)
                effect=excess[use].mean()
                contrast=effect-(excess[~use].mean() if subgroup else 0)
                lower=bound(excess.where(use),a.month,excess.where(~use) if subgroup else None)
                gross=a.eventmove[use].mean()
                if not test:
                    prior[flag]=contrast
                    status='dev'
                else:
                    passed=(prior[flag]>0 and use.sum()>=50 and (not subgroup or (~use).sum()>=50)
                        and lower>0 and effect>0 and gross>2*cost)
                    status='PASS' if passed else 'STOP'
                print(flag,use.sum(),(~use).sum(),*(round(v,5) for v in
                    [gross,effect,contrast,lower,gross-cost,gross-2*cost]),status)


def run():
    nq,es=read('NQ'),read('ES')
    windows=[eligible(nq,end)&eligible(es,end) for end in (690,955)]
    for days in windows:
        print('eligible days', [sum(d.year==y for d in days) for y in (2022,2023,2024)])
    for name,q,g,cost in [('USATECH',nq,es,2.),('USA500',es,nq,.5)]:
        b=bars(q).join(bars(g).add_prefix('g'),how='inner')
        print(name,len(b))
        strategy(q,b,windows[1],cost)
        events(q,b,windows[0],cost)


if __name__=='__main__':
    run()
