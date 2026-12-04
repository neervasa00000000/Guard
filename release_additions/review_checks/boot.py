from lib import *
DRAWS,SEED=1000,20261205
rules={'exact':lambda k:span(k),'padme':lambda k:padme(span(k)),'C8':lambda k:pw(span(k),8),'C32':lambda k:pw(span(k),32),'C64':lambda k:pw(span(k),64),'p95':lambda k:np.maximum(span(k),np.percentile(span(k),95,method='lower')),'four':lambda k:d[k]}
inv={r:[np.unique(np.asarray(f(c)),axis=0 if r=='four' else None,return_inverse=True)[1].ravel() for c in CELLS] for r,f in rules.items()}
def Hi(i,w):
    q=np.bincount(i,weights=w); q=q[q>0]; return float(-(q*np.log2(q)).sum())
n=p.size; pt={r:np.mean([Hi(i,p) for i in inv[r]]) for r in rules}
rng=np.random.Generator(np.random.PCG64(SEED)); dr={r:np.empty(DRAWS) for r in rules}
for b in range(DRAWS):
    w=p*np.bincount(rng.integers(0,n,n),minlength=n); w/=w.sum()
    for r in rules: dr[r][b]=np.mean([Hi(i,w) for i in inv[r]])
for r in rules:
    x=dr[r]; lo,hi=np.quantile(x,[.025,.975]); print(r,'point %.4f bias %.4f raw %.3f-%.3f corrected %.3f-%.3f sd %.4f'%(pt[r],x.mean()-pt[r],lo,hi,lo-(x.mean()-pt[r]),hi-(x.mean()-pt[r]),x.std(ddof=1)))
