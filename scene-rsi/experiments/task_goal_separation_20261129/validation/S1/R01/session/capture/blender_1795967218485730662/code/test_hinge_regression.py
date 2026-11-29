import sys, math
sys.path.insert(0,'/app/library')
import spatial
actual=spatial.hinge_positions((2,-3,4),2,[0,math.pi/2,math.pi],(0,4))
expected=[(2,-1,4),(0,-3,4),(2,-5,4)]
print('HINGE_OBSERVED',actual)
assert all(abs(a-b)<1e-6 for p,q in zip(actual,expected) for a,b in zip(p,q))
print('HINGE_REGRESSION_PASS')
