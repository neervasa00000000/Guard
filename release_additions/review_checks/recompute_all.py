from lib import *
import json
out={}
# A. Table 6 + cross-cell
rules={'exact':lambda S:S,'padme':padme,'C8':lambda S:pw(S,8),'C32':lambda S:pw(S,32),'C64':lambda S:pw(S,64),'p95':lambda S:np.maximum(S,np.percentile(S,95,method='lower'))}
A={}
for r,f in rules.items():
    v=np.array([H(f(span(k))) for k in CELLS]); A[r]=dict(mean=v.mean(),sd=v.std(ddof=1),min=v.min(),max=v.max(),q25=np.percentile(v,25),q75=np.percentile(v,75),median=np.median(v))
    print('A',r,{k:round(x,4) for k,x in A[r].items()})
# proportional-only cross-cell (exclude mono)
for r in ('exact','C8','C64'):
    v=np.array([H(rules[r](span(k))) for k in CELLS if k[0]!='LiberationMono']); print('A-prop',r,round(v.mean(),3),round(v.std(ddof=1),3),round(v.min(),3),round(v.max(),3))
out['A']=A
# B. second release, census
B={}
k1=('DejaVuSans',12)
for first in ('exact','C8'):
    b1=span(k1) if first=='exact' else pw(span(k1),8)
    for tag,k2 in (('same_font_16',('DejaVuSans',16)),('new_font_LibSans16',('LiberationSans',16))):
        for second in ('exact','C8'):
            b2=span(k2) if second=='exact' else pw(span(k2),8)
            h1,h2,h12=H(b1),H(b2),H(b1,b2)
            B[f'{first}->{second}|{tag}']=dict(first=h1,second=h2,total=h12,added=h12-h1)
            print('B',first,'->',second,tag,'first %.4f second %.4f total %.4f added %.4f'%(h1,h2,h12,h12-h1))
out['B']=B
# C. random padding, min/max sufficient statistic
def rand_leak(S,k,r):
    # joint pmf of (min,max) of r iid U{0..k}
    a=np.arange(k+1); pm={}
    for lo in range(k+1):
        for hi in range(lo,k+1):
            # P(min>=lo,max<=hi) inclusion-exclusion
            f=lambda l,h: max(h-l+1,0)**r
            pr=(f(lo,hi)-f(lo+1,hi)-f(lo,hi-1)+f(lo+1,hi-1))/(k+1)**r
            if pr>0: pm[(lo,hi)]=pr
    keys=list(pm); probs=np.array([pm[x] for x in keys])
    Hcond=float(-(probs*np.log2(probs)).sum())
    # H(min+S, max+S)
    los=np.array([x[0] for x in keys]); his=np.array([x[1] for x in keys])
    A1=(S[:,None]+los[None,:]).ravel(); A2=(S[:,None]+his[None,:]).ravel(); W=(p[:,None]*probs[None,:]).ravel()
    k_=np.unique(np.column_stack([A1,A2]),axis=0,return_inverse=True)[1].ravel(); q=np.bincount(k_,weights=W); q=q[q>0]
    return float(-(q*np.log2(q)).sum())-Hcond
C={}
for k,r in [(8,1),(7,1),(32,1),(31,1),(8,2),(8,4),(8,8),(32,8)]:
    v=np.mean([rand_leak(span(c),k,r) for c in CELLS]); C[f'U0..{k}_r{r}']=v; print('C support 0..%d r=%d: %.4f'%(k,r,v))
out['C']=C
# D. monospace
for c in CELLS:
    if c[0]!='LiberationMono': continue
    u=np.unique(span(c)); g=np.diff(u); print('D',c,'distinct',len(u),'gaps',g.tolist(),'n_gap1',int((g==1).sum()))
# E. merge
def merge(pub,mc=4):
    u=np.unique(pub); o=pub.copy()
    if len(u)<mc: return o
    o[pub==u[0]]=u[1]; o[pub==u[-2]]=u[-1]; return o
for Cc in (8,32,64):
    pl=np.mean([H(pw(span(c),Cc)) for c in CELLS]); mg=np.mean([H(merge(pw(span(c),Cc))) for c in CELLS]); print('E C=%d plain %.5f merged %.5f gain %.5f'%(Cc,pl,mg,pl-mg)); out[f'E{Cc}']=(pl,mg)
# F. four-edge start-aligned field box = top+bottom edges only
f4=np.mean([H(d[c][:,1],d[c][:,3]) for c in CELLS]); print('F four-edge start field (top,bottom) %.5f'%f4); out['F']=f4
f4t=np.mean([H(d[c][:,0],d[c][:,1],d[c][:,2],d[c][:,3]) for c in CELLS]); print('F tight four %.6f'%f4t)
json.dump(out,open('recompute_out.json','w'),indent=1,default=float)
