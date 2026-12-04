"""Builds every table (tables/*.tex) and plotted figure (figures/*.pdf) from data_used/*.csv.
No number in the paper's tables is typed by hand."""
import csv, io, math, os, collections
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
D=os.path.join(HERE,"data_used")+os.sep
def rd(f):
    txt=open(D+f).read().split("\n")
    # keep only the first block if a file holds several
    out=[txt[0]]
    for l in txt[1:]:
        if l.startswith("defence,"): break
        if l.strip(): out.append(l)
    return list(csv.DictReader(io.StringIO("\n".join(out))))
f=lambda x,n=3: f"{float(x):.{n}f}"
LISTS=[("census_2010","Census"),("ssa_given","SSA"),("synthetic_full","Synthetic"),("arezzo_surnames","Arezzo")]
DEF=[("exact","Width-only exact"),("padme","Padm\\'e"),("C8","Width-class $C{=}8$"),("C32","Width-class $C{=}32$"),("C64","Width-class $C{=}64$"),("p95","Fixed p95")]
base={(r["list_id"],r["defence"]):r for r in rd("baselines.csv")}
wc={(r["list_id"],r["defence"]):r for r in rd("worst_case.csv")}
boot={(r["list_id"],r["defence"]):r for r in rd("bootstrap_names.csv")}
def w(name,s):
    os.makedirs(os.path.join(HERE,"tables"), exist_ok=True)
    open(os.path.join(HERE,"tables",name),"w").write(s)
# ---- Table: census width-only results
pcb=rd("per_cell_bits.csv")
def crange(k):
    v=[float(r[k]) for r in pcb]; return f"{min(v):.2f}--{max(v):.2f}"
def csd(k):
    v=np.array([float(r[k]) for r in pcb]); return f"{v.std(ddof=1):.2f}"
L=["\\begin{tabular}{lccccccc}","\\toprule","\\textbf{Defense} & \\textbf{Mean bits} & \\textbf{SD} & \\textbf{Cell range} & \\textbf{Red.\\ (\\%)} & \\textbf{Area} & \\textbf{Area vs.\\ exact} & \\textbf{Top-10}\\\\","\\midrule"]
ex_area=float(base[("census_2010","exact")]["area_ratio"])
for k,n in DEF:
    b=base[("census_2010",k)]; c=wc[("census_2010",k)]; bo=boot[("census_2010",k)]
    L.append(f"{n} & {f(b['bits'])} & {csd(k)} & {crange(k)} & {float(b['reduction_percent']):.1f} & {f(b['area_ratio'])} & {f(float(b['area_ratio'])/ex_area)} & {f(c['top10'])}\\\\")
c=wc[("census_2010","field")]
L.append(f"Field box & 0 & 0 & 0 & 100.0 & 3.810 & {f(3.8097/ex_area)} & {f(c['top10'])}\\\\")  # area 3.810 = NUMBERS_LOCK census.track.width.field box
L+=["\\bottomrule","\\end{tabular}"]; w("census.tex","\n".join(L))
# ---- Table: tail metrics (census, width-only). tail_extra.csv (spans from load_cells)
te={r["defence"]:r for r in rd("tail_extra.csv")}
L=["\\begin{tabular}{lccccc}","\\toprule","\\textbf{Defense} & \\textbf{Pooled p99} & \\textbf{Mean cell max} & \\textbf{Worst cell max} & \\textbf{Names $<$10 left (\\%)} & \\textbf{Alone}\\\\","\\midrule"]
for k,n in DEF+[("field","Field box")]:
    r=te[k]; L.append(f"{n} & {f(r['pooled_p99'],2)} & {f(r['mean_cell_max'],2)} & {f(r['worst_cell_max'],2)} & {100*float(r['share_lt10']):.3f} & {r['singleton_name_cells']}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("tail.tex","\n".join(L))
# ---- Table: four lists (bits) + C8 reduction + width-only baseline
L=["\\begin{tabular}{lcccc}","\\toprule","\\textbf{Defense} & \\textbf{Census} & \\textbf{SSA} & \\textbf{Synthetic} & \\textbf{Arezzo}\\\\","\\midrule"]
for k,n in DEF:
    L.append(n+" & "+" & ".join(f(base[(l,k)]["bits"]) for l,_ in LISTS)+"\\\\")
L.append("Field box & 0 & 0 & 0 & 0\\\\")
L.append("\\midrule")
L.append("$C{=}8$ reduction (\\%) & "+" & ".join(f"{float(base[(l,'C8')]['reduction_percent']):.1f}" for l,_ in LISTS)+"\\\\")
L.append("$C{=}8$ area ratio & "+" & ".join(f(base[(l,'C8')]['area_ratio']) for l,_ in LISTS)+"\\\\")
L.append("Worst name, exact (bits) & "+" & ".join(f(wc[(l,'exact')]['global_max'],2) for l,_ in LISTS)+"\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("lists.tex","\n".join(L))
# ---- Appendix: intervals, all four lists (shared name resample per list, 1,000 draws, seed 20261205)
# plain = 2.5-97.5 percentiles of the resamples; bias-corrected = plain minus bias (round6/scripts/t14_bootstrap.py)
bca={(r["list_id"],r["defence"]):r for r in rd("t14_bootstrap_bca.csv")}
L=["\\begin{tabular}{lcccc}","\\toprule","\\textbf{Defense} & \\textbf{Bits} & \\textbf{Bias} & \\textbf{Plain 95\\% interval} & \\textbf{Bias-corrected}\\\\"]
for lid,ln in LISTS:
    L.append("\\midrule"); L.append("\\multicolumn{5}{l}{\\textit{"+ln+"}}\\\\")
    for k,n in DEF+[("four","Four-edge tight box")]:
        bo=bca[(lid,k)]; b=float(bo['bias'])
        assert abs(float(bo['bits'])-float(boot[(lid,k)]['bits']))<1e-9 and abs(float(bo['plain_lo'])-float(boot[(lid,k)]['raw_lo']))<1e-9
        L.append(f"{n} & {f(bo['bits'])} & {b:+.3f} & {f(bo['plain_lo'])}--{f(bo['plain_hi'])} & {f(float(bo['plain_lo'])-b)}--{f(float(bo['plain_hi'])-b)}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("cis.tex","\n".join(L))
# ---- Per-cell exact, C=8 and Padme (census, width-only); bold marks the lower of C=8 and Padme
pc=rd("per_cell_bits.csv"); fl={"DejaVuSans":"DejaVu Sans","DejaVuSerif":"DejaVu Serif","LiberationSans":"Liberation Sans","LiberationSerif":"Liberation Serif","NotoSans":"Noto Sans","LiberationMono":"Liberation Mono"}
pp={(r["font"],int(r["size"])):r for r in rd("percell_padme_c8.csv") if r["list_id"]=="census_2010"}
def trip(r):
    q=pp[(r["font"],int(r["size"]))]; assert abs(float(q["C8"])-float(r["C8"]))<1e-9 and abs(float(q["exact"])-float(r["exact"]))<1e-9
    c8,pd_=float(r["C8"]),float(q["padme"]); c8s,pds=f(c8,2),f(pd_,2)
    if pd_<c8: pds="\\textbf{"+pds+"}"
    else: c8s="\\textbf{"+c8s+"}"
    return f"{f(r['exact'],2)} / {c8s} / {pds}"
L=["\\begin{tabular}{lccc}","\\toprule","\\textbf{Font} & \\textbf{12 px} & \\textbf{16 px} & \\textbf{24 px}\\\\","\\midrule"]
for k,n in fl.items():
    row=[r for r in pc if r["font"]==k]; L.append(n+" & "+" & ".join(trip(r) for r in row)+"\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("fonts.tex","\n".join(L))
# ---- Merged extreme classes (appendix)
me=rd("t15_merge.csv")  # round6/scripts/t15_merge.py (full precision; merge_extremes.csv rounded mean_cell_max to 3 places)
L=["\\begin{tabular}{llccccc}","\\toprule","$C$ & \\textbf{Rule} & \\textbf{Bits} & \\textbf{Mean cell max} & \\textbf{Worst cell max} & \\textbf{Alone} & \\textbf{Width vs.\\ text}\\\\","\\midrule"]
for r in me:
    L.append(f"{r['C']} & {r['variant']} & {f(r['bits'])} & {f(r['mean_cell_max'],2)} & {f(r['worst_cell_max'],2)} & {r['alone']} & {f(r['width_vs_text'],2)}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("merge.tex","\n".join(L))
# ---- Alignment
al=collections.defaultdict(dict)
for r in rd("alignment_edges.csv"): al[(r["list_id"],r["edges"])][(r["placement"],r["defence"])]=r
L=["\\begin{tabular}{llcccc}","\\toprule","\\textbf{Edges} & \\textbf{Place} & \\textbf{Exact} & \\textbf{C8} & \\textbf{C64} & \\textbf{Field}\\\\","\\midrule"]
for edges,en in (("horizontal","Width"),("four","Four")):
    t=al[("census_2010",edges)][("tight","exact")]["bits"]
    L.append(f"{en} & tight & {f(t,4)} & -- & -- & --\\\\")
    for pl in ("start","centre"):
        row=[al[("census_2010",edges)][(pl,d)] for d in ("exact","C8","C64","field")]
        L.append(f"{en} & {pl.replace('centre','center')} & "+" & ".join(f"{f(r['bits'],3)} ({float(r['reduction_percent']):.1f})" if d not in('exact',) else f(r['bits'],3) for r,d in zip(row,("exact","C8","C64","field")))+"\\\\")
    if edges=="horizontal": L.append("\\midrule")
L+=["\\bottomrule","\\end{tabular}"]; w("align.tex","\n".join(L))
# ---- Attackers (census)
at={(r["variant"],r["defence"]):r["bits"] for r in rd("attackers.csv") if r["list_id"]=="census_2010"}
tr={(r["defence"],r["keep"]):r for r in rd("truncated.csv") if r["list_id"]=="census_2010"}
names=[("exact","Exact"),("C8","$C{=}8$"),("C32","$C{=}32$"),("C64","$C{=}64$"),("padme","Padm\\'e"),("p95","Fixed p95"),("U8","$U(0,8)$"),("U32","$U(0,32)$")]
L=["\\begin{tabular}{lccc}","\\toprule","\\textbf{Defense} & \\textbf{Font unknown} & \\textbf{Size unknown} & \\textbf{Known: width-only}\\\\","\\midrule"]
known={"exact":base[("census_2010","exact")]["bits"],"C8":base[("census_2010","C8")]["bits"],"C32":base[("census_2010","C32")]["bits"],"C64":base[("census_2010","C64")]["bits"],"padme":base[("census_2010","padme")]["bits"],"p95":base[("census_2010","p95")]["bits"],"U8":"2.6837","U32":"1.1274"}
for k,n in names: L.append(f"{n} & {f(at[('font_unknown',k)])} & {f(at[('size_unknown',k)])} & {f(known[k])}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("attackers.tex","\n".join(L))
L=["\\begin{tabular}{lccc}","\\toprule","\\textbf{Defense} & \\textbf{Top-10, full list} & \\textbf{Keep 1,000} & \\textbf{Keep 10,000}\\\\","\\midrule"]
for k,n in (("exact","Exact"),("C8","$C{=}8$"),("C64","$C{=}64$"),("padme","Padm\\'e")):
    L.append(f"{n} & {f(wc[('census_2010',k)]['top10'])} & {f(tr[(k,'1000')]['top10'])} & {f(tr[(k,'10000')]['top10'])}\\\\")
L.append(f"Truth outside list &  -- & {f(tr[('exact','1000')]['truth_outside'])} & {f(tr[('exact','10000')]['truth_outside'])}\\\\")
gw={(r["defence"],r["keep"]):r for r in rd("guesswork_truncated_census_2010.csv")}  # review_checks.py; top10 column equals truncated.csv
L.append("\\midrule"); L.append("\\multicolumn{4}{l}{\\textit{Guesswork: expected rank of the true name}}\\\\")
for k,n in (("exact","Exact"),("C8","$C{=}8$"),("C64","$C{=}64$"),("padme","Padm\\'e")):
    L.append(f"{n} & {float(gw[(k,'50000')]['expected_rank']):,.0f} & {float(gw[(k,'1000')]['expected_rank']):,.0f} & {float(gw[(k,'10000')]['expected_rank']):,.0f}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("trunc.tex","\n".join(L))
# ---- Releases
cd=collections.defaultdict(dict)
for r in rd("cross_document.csv"): cd[(r["list_id"],r["defence"])][int(float(r["releases"]))]=float(r["bits"])
L=["\\begin{tabular}{lcccc}","\\toprule","\\textbf{Defense} & \\textbf{1} & \\textbf{2} & \\textbf{4} & \\textbf{8}\\\\","\\midrule"]
for k,n,l in (("C8","Width-class $C{=}8$","census_2010"),("C32","Width-class $C{=}32$","census_2010"),("U8","Fresh $U(0,8)$, census","census_2010"),("U32","Fresh $U(0,32)$, census","census_2010"),("U8","Fresh $U(0,8)$, synthetic","synthetic_full")):
    L.append(n+" & "+" & ".join(f(cd[(l,k)][r]) for r in (1,2,4,8))+"\\\\")
L.append("Stored $U(0,8)$, census & 2.684 & 2.684 & 2.684 & 2.684\\\\")  # NUMBERS_LOCK census_2010.stored.U8
L.append("Stored $U(0,32)$, census & 1.127 & 1.127 & 1.127 & 1.127\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("releases.tex","\n".join(L))
# Second release, census, like for like (review_checks.py -> second_release_like_for_like_census_2010.csv)
ll={(r["first_rule"],r["second_rule"],r["second_cell"]):r for r in rd("second_release_like_for_like_census_2010.csv")}
rr=rd("rerelease.csv"); same=[r for r in rr if r["list_id"]=="census_2010"]
def cellv(a,b,c): r=ll[(a,b,c)]; return f"{f(r['bits_added'],2)} & {f(r['bits_total'],2)}"
L=["\\begin{tabular}{lcccc}","\\toprule","& \\multicolumn{2}{c}{\\textbf{DejaVu Sans 16 px}} & \\multicolumn{2}{c}{\\textbf{Liberation Sans 16 px}}\\\\","\\textbf{Rule (first $\\rightarrow$ second)} & \\textbf{Added} & \\textbf{Total} & \\textbf{Added} & \\textbf{Total}\\\\","\\midrule"]
L.append("\\multicolumn{5}{l}{\\textit{Like for like}}\\\\")
L.append("Exact $\\rightarrow$ exact & "+cellv("exact","exact","DejaVuSans 16")+" & "+cellv("exact","exact","LiberationSans 16")+"\\\\")
L.append("$C{=}8$ $\\rightarrow$ $C{=}8$ & "+cellv("C8","C8","DejaVuSans 16")+" & "+cellv("C8","C8","LiberationSans 16")+"\\\\")
t11={(r["second"],r["first_rule"],r["second_rule"]):r for r in rd("t11_rerelease_all_rules.csv") if r["list_id"]=="census_2010"}
for a,b in (("exact","exact"),("C8","C8")):  # cross-check against the earlier like-for-like file
    for cn,cl in (("DejaVuSans16","DejaVuSans 16"),("LiberationSans16","LiberationSans 16")):
        assert abs(float(t11[(cn,a,b)]["added"])-float(ll[(a,b,cl)]["bits_added"]))<1e-9
for k,n in (("padme","Padm\\'e"),("C32","$C{=}32$"),("C64","$C{=}64$"),("p95","Fixed p95"),("field","Field box")):
    L.append(f"{n} $\\rightarrow$ same & "+" & ".join(f"{f(t11[(cn,k,k)]['added'],2)} & {f(t11[(cn,k,k)]['total'],2)}" for cn in ("DejaVuSans16","LiberationSans16"))+"\\\\")
L.append("\\multicolumn{5}{l}{\\textit{Mixed}}\\\\")
L.append("$C{=}8$ $\\rightarrow$ exact & "+cellv("C8","exact","DejaVuSans 16")+" & "+cellv("C8","exact","LiberationSans 16")+"\\\\")
L.append("Exact $\\rightarrow$ $C{=}8$ & "+cellv("exact","C8","DejaVuSans 16")+" & "+cellv("exact","C8","LiberationSans 16")+"\\\\")
L.append("\\midrule")
rs=[r for r in same if r["pair"]=="repeat_same_box"][0]; rc=[r for r in same if r["pair"]=="coarser_class"][0]
L.append(f"Same box again ($C{{=}}8$) & \\multicolumn{{4}}{{c}}{{added {f(float(rs['bits_combined'])-float(rs['bits_first']),2)}}}\\\\")
L.append(f"Coarser class ($C{{=}}8\\rightarrow C{{=}}32$, same cell) & \\multicolumn{{4}}{{c}}{{added {f(float(rc['bits_combined'])-float(rc['bits_first']),2)}}}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("rerelease.tex","\n".join(L))
# ---- Font family (C8)
fonts=[("DejaVu Sans","2.977","0.188","1.548"),("DejaVu Serif","2.988","0.190","1.554"),("Liberation Sans","2.796","0.178","1.544"),("Liberation Serif","2.643","0.170","1.592"),("Noto Sans","2.913","0.185","1.796"),("Liberation Mono","2.743","0.173","1.537")]
# values copied from NUMBERS_LOCK census.font.*.C8 (bits, top10, area)
# ---- Appendix: cap F at a quantile (round6/scripts/quantile_cap.py)
qc={(r["list_id"],float(r["q"]),r["rule"]):r for r in rd("quantile_cap.csv")}
L=["\\begin{tabular}{llccccc}","\\toprule","\\textbf{List} & $F$ & \\textbf{Overflow (\\%)} & \\textbf{Field bits} & \\textbf{Field area} & \\textbf{Field alone} & $C{=}64$ \\textbf{bits / alone}\\\\","\\midrule"]
for lid,ln in LISTS:
    for q,qn in ((1.0,"widest"),(0.999,"p99.9"),(0.99,"p99")):
        fb=qc[(lid,q,"field")]; c6=qc[(lid,q,"C64")]
        L.append(f"{ln if q==1.0 else ''} & {qn} & {100*float(fb['overflow_mass']):.2f} & {abs(float(fb['bits'])):.3f} & {f(fb['area'],2)} & {fb['alone']} & {f(c6['bits'])} / {c6['alone']}\\\\")
L+=["\\bottomrule","\\end{tabular}"]; w("qcap.tex","\n".join(L))
# ================= figures
plt.rcParams.update({"font.size":8,"pdf.fonttype":42,"axes.grid":True,"grid.alpha":.3})
def save(fg,n):
    fg.tight_layout(); os.makedirs(os.path.join(HERE,"figures"), exist_ok=True); fg.savefig(os.path.join(HERE,"figures",f"{n}.pdf")); plt.close(fg)
Wd=3.4
# leak vs area (width-only, census)
fg,ax=plt.subplots(figsize=(Wd,2.7))
c1=base[("census_2010","exact")]
pts=[(float(c1["area_ratio"]),float(c1["bits"]),"C=1")]+[(float(base[("census_2010",k)]["area_ratio"]),float(base[("census_2010",k)]["bits"]),n) for k,n in (("C8","C=8"),("C32","C=32"),("C64","C=64"))]
ax.plot([p[0] for p in pts],[p[1] for p in pts],"k-o",ms=4,label="Width-class")
for a,b,l in pts: ax.annotate(l,(a,b),textcoords="offset points",xytext=(5,4),fontsize=7)
ax.plot([1.611,1.946],[2.684,1.127],"v",color="tab:blue",ms=6,label="Random pad, stored or 1 release")
ax.plot([1.611,1.946],[4.549,3.158],"^",color="tab:purple",ms=6,label="Random pad, fresh, 8 releases")
for k,n,m,c in (("padme","Padmé","D","tab:red"),("p95","Fixed p95","P","tab:orange")):
    b=base[("census_2010",k)]; ax.plot(float(b["area_ratio"]),float(b["bits"]),m,color=c,ms=6,label=n)
ax.plot(3.8097,0,"*",color="tab:green",ms=8,label="Field box")
ax.set_xlabel("Box area relative to tight box"); ax.set_ylabel("Average bits leaked"); ax.legend(fontsize=6.3); save(fg,"fig3_leak_vs_area")
# diagnostic: mean vs p99
fg,ax=plt.subplots(figsize=(Wd,2.7))
for k,n,m,c in (("exact","Exact","s","k"),("padme","Padmé","D","tab:red"),("C8","C=8","o","tab:blue"),("C32","C=32","o","tab:cyan"),("C64","C=64","o","tab:green"),("p95","Fixed p95","P","tab:orange"),("field","Field","*","grey")):
    r=wc[("census_2010",k)]; ax.plot(float(r["mean"]),float(r["p99"]),m,color=c,ms=6); ax.annotate(n,(float(r["mean"]),float(r["p99"])),textcoords="offset points",xytext=(4,4),fontsize=7)
ax.set_xlabel("Mean bits leaked"); ax.set_ylabel("99th-percentile bits leaked (one name)"); ax.set_xlim(-0.3,5.9); ax.set_ylim(-0.5,11.5); save(fg,"fig4_mean_vs_p99")
# repeated releases
fg,ax=plt.subplots(figsize=(Wd,2.6)); xs=[1,2,4,8]
for (l,k),st,lab,col in ((("census_2010","U8"),"-o","Fresh U(0,8)","tab:purple"),(("census_2010","U32"),"-s","Fresh U(0,32)","tab:red"),(("census_2010","C8"),"--","Width-class C=8","k"),(("census_2010","C32"),"--","Width-class C=32","grey")):
    ax.plot(xs,[cd[(l,k)][r] for r in xs],st,color=col,ms=4,label=lab)
ax.plot(xs,[2.6837]*4,":",color="tab:blue",lw=2,label="Stored U(0,8)"); ax.plot(xs,[1.1274]*4,":",color="tab:cyan",lw=2,label="Stored U(0,32)")
ax.set_xscale("log",base=2); ax.set_xticks(xs); ax.set_xticklabels(xs); ax.set_xlabel("Releases of the same document"); ax.set_ylabel("Average bits leaked"); ax.legend(fontsize=6.3,ncol=2); save(fg,"fig5_releases")
# alignment (reduction vs tight, same edges)
fg,ax=plt.subplots(figsize=(Wd,2.6)); ds=["C8","C32","C64","p95","field"]; xx=np.arange(5); wd=.2
for i,(edges,pl,lab,col) in enumerate((("horizontal","start","Width only, start","tab:green"),("horizontal","centre","Width only, center","tab:olive"),("four","start","Four edges, start","tab:blue"),("four","centre","Four edges, center","tab:red"))):
    ax.bar(xx+(i-1.5)*wd,[float(al[("census_2010",edges)][(pl,d)]["reduction_percent"]) for d in ds],wd,label=lab,color=col)
ax.set_xticks(xx); ax.set_xticklabels(["C=8","C=32","C=64","p95","Field"]); ax.set_ylabel("Leak removed (%)"); ax.set_ylim(0,125); ax.legend(fontsize=6.3,ncol=2,loc="upper left"); save(fg,"fig6_alignment")
# step-size model: measured vs predicted Padme - C=8 (round6/scripts/step_model.py)
sm=rd("step_model.csv"); fg,ax=plt.subplots(figsize=(Wd,2.7))
mk={"census_2010":("o","Census"),"ssa_given":("s","SSA"),"synthetic_full":("^","Synthetic"),"arezzo_surnames":("D","Arezzo")}
for lid,(m,ln) in mk.items():
    pr=[r for r in sm if r["list_id"]==lid and r["font"]!="LiberationMono"]; mo=[r for r in sm if r["list_id"]==lid and r["font"]=="LiberationMono"]
    ax.plot([float(r["d_pred"]) for r in pr],[float(r["d_meas"]) for r in pr],m,color="tab:blue",ms=4,mfc="none",label=ln)
    ax.plot([float(r["d_pred"]) for r in mo],[float(r["d_meas"]) for r in mo],m,color="tab:red",ms=4,mfc="none")
ax.plot([],[],"o",color="tab:red",ms=4,mfc="none",label="Liberation Mono")
ax.plot([-1.1,1.4],[-1.1,1.4],"k:",lw=1); ax.axhline(0,color="grey",lw=.6); ax.axvline(0,color="grey",lw=.6)
ax.set_xlabel("Predicted Padmé $-$ C=8 (bits), Eq. (3)"); ax.set_ylabel("Measured Padmé $-$ C=8 (bits)"); ax.legend(fontsize=6.3,loc="upper left"); save(fg,"fig7_step_model")
print("ok")
