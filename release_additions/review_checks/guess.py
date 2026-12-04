from lib import *
ROWS=[]
# attacker ranks names in the same published class by attacker score; ties random (expectation)
rules={'exact':lambda S:S,'C8':lambda S:pw(S,8),'C64':lambda S:pw(S,64),'padme':padme}
N=len(p)
for keep in (None,10000,1000):
    score=p.copy()
    if keep: score[keep:]=0.0
    out=[]
    for r,f in rules.items():
        t10=[];G=[];LG=[]
        for c in CELLS:
            P=f(span(c)); cls=np.unique(P,return_inverse=True)[1]
            # within class, count names with score > s and == s
            order=np.lexsort((-score,cls)); 
            n_gt=np.empty(N); n_eq=np.empty(N)
            # group by (cls,score)
            key=np.unique(np.column_stack([cls,score]),axis=0,return_inverse=True)[1].ravel()
            cnt_key=np.bincount(key)
            # for each class, sort distinct scores desc and cumulative counts
            import pandas as pd
            df=pd.DataFrame({'cls':cls,'s':score,'key':key})
            g=df.groupby(['cls','s']).size().reset_index(name='n').sort_values(['cls','s'],ascending=[True,False])
            g['gt']=g.groupby('cls')['n'].cumsum()-g['n']
            m=df.merge(g,on=['cls','s'],how='left')
            ngt=m['gt'].to_numpy(); neq=m['n'].to_numpy()
            t10.append(float((p*np.clip((10-ngt)/neq,0,1)).sum()))
            er=ngt+(neq+1)/2; G.append(float((p*er).sum())); LG.append(float((p*np.log2(er)).sum()))
        print('keep',keep,r,'top10 %.4f  guesswork E[rank] %.1f  E[log2 rank] %.3f'%(np.mean(t10),np.mean(G),np.mean(LG)),flush=True)
        ROWS.append(dict(list_id="census_2010",keep=keep or 50000,defence=r,top10=np.mean(t10),expected_rank=np.mean(G),expected_log2_rank=np.mean(LG)))

import csv
w=csv.DictWriter(open("guesswork_truncated_census_2010.csv","w",newline=""),fieldnames=ROWS[0].keys()); w.writeheader(); w.writerows(ROWS)
