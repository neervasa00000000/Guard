import csv, numpy as np, pickle, os, sys
from PIL import ImageFont
FONTS={'DejaVuSans':('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',None),
'DejaVuSerif':('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',None),
'LiberationSans':('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',None),
'LiberationSerif':('/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf',None),
'NotoSans':('/usr/share/fonts/truetype/sand-box/google/Noto Sans/NotoSans-VariableFont_wdth,wght.ttf',b'Regular'),
'LiberationMono':('/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf',None)}
rows=[r for r in csv.DictReader(open('Names_2010Census.csv')) if r['name'].isalpha()][:50000]
names=[r['name'].title() for r in rows]; c=np.array([int(r['count']) for r in rows],float); p=c/c.sum()
out={'names':names,'prior':p}
for f,(path,var) in FONTS.items():
    for s in (12,16,24):
        ft=ImageFont.truetype(path,s,layout_engine=ImageFont.Layout.RAQM)
        if var: ft.set_variation_by_name(var)
        out[(f,s)]=np.array([ft.getbbox(n,anchor='ls') for n in names],np.int32)
        print(f,s,flush=True)
pickle.dump(out,open('bbox.pkl','wb'))
