import numpy as np
from study import execute, signals, pd
for direction in (-1,1):
    for high,low,want in [(2,-1,-1),(2,0,1.4),(1,0,.6),(0,-1,-1)]:
        path=np.array([[0,high,low,0,high,low],[0,0,0,0,0,0]],float)
        if direction<0:
            path=-path[:,[0,2,1,3,5,4]]
        assert np.isclose(execute(path,direction,1,0),want)
    path=np.zeros((7,6))
    path[0,[1,4]]=1
    path[5,[0,1,3,4]]=.2
    if direction<0:
        path=-path[:,[0,2,1,3,5,4]]
    assert np.isclose(execute(path,direction,1,0),.62)
print("10 execution cases PASS")
