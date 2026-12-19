from indices import *
from study import execute

for side in [-1,1]:
    for high,low,want in [(2,-1,-1),(2,0,1.4),(1,0,.6),(0,-1,-1)]:
        path=np.array([[0,high,low,1],[0,0,0,1]],float)
        if side<0:
            path[:,:3]=-path[:,[0,2,1]]
        assert np.isclose(simulate(path,side,1),want)
    path=np.ones((7,4))
    path[:,:3]=0
    path[0,1]=1
    path[1,:3]=[0,3,-2]
    path[1,3]=0
    path[5,:3]=[.2,.25,0]
    if side<0:
        path[:,:3]=-path[:,[0,2,1]]
    assert np.isclose(simulate(path,side,1),.62)
    path[5,0]=-side*.4
    assert np.isclose(simulate(path,side,1),.44)
    rng=np.random.default_rng(42)
    for _ in range(500):
        o=rng.normal(size=35).cumsum()
        prices=np.column_stack([o,o+rng.random(35),o-rng.random(35)])
        expected=execute(np.column_stack([prices,prices]),side,3,0)
        assert np.isclose(simulate(np.column_stack([prices,np.ones(35)]),side,3)/3,expected)
print('12 edge cases and 1000 zero-cost comparisons passed')
day=pd.Timestamp('2024-01-03',tz=NY)
q=pd.DataFrame({'volume':1},index=pd.date_range(day,periods=956,freq='min'))
q.iloc[30:40]=0
assert day in eligible(q,955)
q.iloc[40]=0
assert day not in eligible(q,955)
print('Activity boundaries passed')
nq,es=read('NQ'),read('ES')
for main,ref in [(nq,es),(es,nq)]:
    b=bars(main).join(bars(ref).add_prefix('g'),how='inner')
    cut=pd.Timestamp('2024-03-12 10:15',tz=NY)
    short=b.loc[:cut]
    for (_,x),(_,y) in zip(signals(short),signals(b)):
        pd.testing.assert_series_equal(x,y.loc[:cut])
    a=features(short)
    full=features(b).loc[:cut]
    pd.testing.assert_frame_equal(a.sort_values(['day','minute','s']),full.sort_values(['day','minute','s']))
    print('Prefix invariance passed')
