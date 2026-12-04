import pickle, numpy as np, csv, math
d=pickle.load(open('/workspace/ieee_review/recompute/bbox.pkl','rb')); p=d['prior']; names=d['names']
CELLS=[k for k in d if isinstance(k,tuple)]
def span(k):
    b=d[k]; return (b[:,2]-b[:,0].min()+2).astype(np.int64)
def H(*keys,w=None):
    w=p if w is None else w
    k=np.unique(np.column_stack(keys),axis=0,return_inverse=True)[1].ravel(); q=np.bincount(k,weights=w); q=q[q>0]; return float(-(q*np.log2(q)).sum())
def pw(S,C): return np.minimum(np.ceil(S/C)*C, S.max()).astype(np.int64)
def padme1(L):
    if L<2: return L
    E=int(math.floor(math.log2(L))); Sb=int(math.floor(math.log2(E)))+1; lb=E-Sb; m=(1<<lb)-1; return (L+m)&~m
def padme(S): return np.array([padme1(int(x)) for x in S])
