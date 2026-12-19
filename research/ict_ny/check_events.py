from events import *
times=pd.date_range('2019-01-02 15:00',periods=2,freq='30min',tz='UTC')
quotes=pd.DataFrame(dict(open=[1.,1.001],aopen=[1.0002,1.0014]),index=times)
for side in [1,-1]:
    gross,paid=measure(quotes,times[:1],side)
    assert np.isclose(gross[0],11*side) and np.isclose(paid[0],11*side-3)
    assert np.isnan(measure(quotes,times[1:],side)[0][0])
print('Quote sides, spread and missing endpoint PASS')


def prefix(b):
    cutoff=pd.Timestamp('2016-03-16 14:15',tz='UTC')
    a=features(b.loc[:cutoff])
    later=features(b.loc[:cutoff+pd.Timedelta(days=5)])
    pd.testing.assert_frame_equal(a.sort_values('s',kind='stable').sort_index(kind='stable'),
        later.loc[:cutoff].sort_values('s',kind='stable').sort_index(kind='stable'))
    assert set(a.minute)==set(range(575,660,5))
    assert a.index.max()==cutoff
    print('Prefix invariance and NY window PASS')


if __name__=='__main__':
    for q,b in inputs():
        prefix(b)
