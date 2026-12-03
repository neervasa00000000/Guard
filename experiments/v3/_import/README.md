# guard_v3: experiment gap list (P1a, P1b, P2a, P2b, P2c, P3)

Everything here is aggregates only. No recovered or candidate names are written anywhere. Court PDFs and summaries derived from them are not in this tree.

## Reproduce (one command)

```
UNREDACT_DIR=/path/to/unredact NP=8 ./run_all.sh
```

Needs Python 3.12+, numpy, Pillow with RAQM (tested 13.0.0 / raqm 0.11.0), the six pinned fonts (system paths or `E1_FONT_DIR`),
and the 2010 Census file at `repo/data/census/Names_2010Census.csv` (sha256 6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708).
Steps: rebuild geometry -> stop unless identical to the shipped V1 cache -> 2010 gate -> P1a -> P2a -> P2b -> P1b.
`scripts/p1b_extra_px.py` (extra px^2 comparison) runs after P1b.

## Where it ran

* Box (8 cores) and a GCP Spot VM `c2d-highcpu-4` (europe-west1-b, project YOUR_GCP_PROJECT). The project has a global cap of 12 vCPUs
  (CPUS_ALL_REGIONS) and the L4 VM holds 8 of them, so larger c2d/n2 VMs were refused for quota (tried 32 and 16 vCPU).
* On the clean Ubuntu 24.04 VM the geometry rebuild was bit-identical to the shipped V1 cache, the gate passed,
  and P1a and P2a summaries were byte-identical to the box run.
* P3 (language-model pilot) ran on a Spot L4 (g2-standard-8, europe-west1-b).

## Files

* `out/geometry_check.json`, `out/gate_2010.json` - rebuild identity and gate (exact 6.654311, width only 5.281303: pass).
* `results/p1_summary.csv`, `p1_per_cell.csv` - P1a, 18-cell means for every defence.
* `results/p1b_grid_reconcile.csv`, `p1b_grid_per_cell.csv`, `p1b_extra_px.csv`, `p1b_matched_area.csv` - P1b.
* `results/p2a_*` - wrong-prior and font-unknown attacker.
* `results/p2b_unredact_*` - unredact as an outside width attacker.
* `e2run/` - P3 launcher, startup script and outputs.
* `gcp_cpu/` - outputs pulled back from the CPU VM.

## Metric notes

* bits = Shannon mutual information I(name; box); min_entropy = min-entropy leakage log2(V_post/V_prior).
* worst_name = largest per-name expected pointwise leak in a cell, averaged over the 18 cells; worst_name_max_cell = the max over cells.
* mass_over_10 = prior mass of names whose expected leak exceeds 10 bits; names_over_10 = count per cell (mean).
* singletons_total = names alone in their outcome, summed over cells. For uniform random padding this column is just the
  count of unique exact widths and is NOT comparable with the deterministic rows.
* area_cost = prior-weighted mean of published area / tight ink box area.
* Uniform U(0,k) top-1/top-10 under the true prior are not computed (nan); P2a gives top-10 for the uniform-prior attacker.

## Bug found and fixed during the run

The font-unknown check first gave negative bits: when two fonts give the same box for the same name, the channel had two entries
for one (name, box) pair. `v3lib.channel` now merges such pairs. P1a has no such pairs and was re-run: byte-identical.
The P2a numbers here are from the fixed code (box). The VM copies of P2a in `gcp_cpu/` predate the fix for the font-unknown table.

## P1a results (18-cell means)

| method | r | bits | min_entropy | worst_name | worst_name_max_cell | mass_over_10 | names_over_10 | singletons_total | top10 | area_cost |
|---|---|---|---|---|---|---|---|---|---|---|
| exact box | 1 | 6.654 | 4.228 | 19.071 | 19.140 | 0.047 | 4152.611 | 1204.000 | 0.501 | 1.000 |
| square grid G=8 | 1 | 2.835 | 2.148 | 16.420 | 18.719 | 0.001 | 200.833 | 3.000 | 0.180 | 2.103 |
| square grid G=16 | 1 | 1.965 | 1.572 | 14.942 | 18.719 | 0.001 | 97.944 | 2.000 | 0.136 | 3.464 |
| square grid G=64 | 1 | 0.625 | 0.588 | 8.991 | 15.367 | 0.000 | 15.500 | 0.000 | 0.081 | 24.114 |
| Padme | 1 | 3.398 | 2.496 | 17.200 | 18.719 | 0.002 | 176.056 | 17.000 | 0.217 | 1.554 |
| width-class C=4 | 1 | 3.658 | 2.645 | 17.313 | 18.719 | 0.002 | 339.833 | 14.000 | 0.233 | 1.542 |
| width-class C=8 | 1 | 2.843 | 2.147 | 16.110 | 18.719 | 0.001 | 188.167 | 4.000 | 0.181 | 1.595 |
| width-class C=16 | 1 | 1.967 | 1.571 | 15.124 | 18.719 | 0.001 | 96.444 | 3.000 | 0.136 | 1.708 |
| width-class C=32 | 1 | 1.152 | 1.002 | 13.503 | 18.602 | 0.000 | 42.056 | 2.000 | 0.101 | 1.946 |
| width-class C=64 | 1 | 0.645 | 0.621 | 10.183 | 18.602 | 0.000 | 18.778 | 2.000 | 0.082 | 2.232 |
| width-class C=128 | 1 | 0.076 | 0.102 | 5.701 | 18.602 | 0.000 | 9.556 | 1.000 | 0.062 | 3.250 |
| fixed p95 | 1 | 0.215 | 0.500 | 18.543 | 19.123 | 0.006 | 854.111 | 51.000 | 0.070 | 2.460 |
| field box | 1 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.059 | 3.810 |
| uniform U(0,8) | 1 | 2.684 | 2.055 | 15.650 | 16.656 | 0.001 | 171.167 | 80.000 | nan | 1.611 |
| uniform U(0,8) | 2 | 3.273 | 2.463 | 16.246 | 17.888 | 0.002 | 263.556 | 80.000 | nan | 1.611 |
| uniform U(0,8) | 4 | 3.924 | 2.853 | 17.119 | 18.590 | 0.002 | 386.389 | 80.000 | nan | 1.611 |
| uniform U(0,8) | 8 | 4.549 | 3.185 | 17.919 | 18.942 | 0.004 | 553.944 | 80.000 | nan | 1.611 |
| uniform U(0,16) | 1 | 1.875 | 1.530 | 14.448 | 15.817 | 0.000 | 87.389 | 80.000 | nan | 1.723 |
| uniform U(0,16) | 2 | 2.497 | 1.991 | 15.290 | 16.494 | 0.001 | 145.944 | 80.000 | nan | 1.723 |
| uniform U(0,16) | 4 | 3.198 | 2.445 | 16.081 | 17.383 | 0.001 | 248.556 | 80.000 | nan | 1.723 |
| uniform U(0,16) | 8 | 3.911 | 2.857 | 17.057 | 18.464 | 0.002 | 381.167 | 80.000 | nan | 1.723 |
| uniform U(0,32) | 1 | 1.127 | 1.002 | 12.488 | 14.163 | 0.000 | 30.722 | 80.000 | nan | 1.946 |
| uniform U(0,32) | 2 | 1.695 | 1.462 | 13.855 | 15.241 | 0.000 | 67.778 | 80.000 | nan | 1.946 |
| uniform U(0,32) | 4 | 2.396 | 1.958 | 15.041 | 16.278 | 0.001 | 130.778 | 80.000 | nan | 1.946 |
| uniform U(0,32) | 8 | 3.158 | 2.437 | 15.994 | 17.223 | 0.001 | 235.833 | 80.000 | nan | 1.946 |
## P1b grid reconciliation

```
G,old_bits,old_median_area,bits_phase0,bits_phase_avg,mean_area_phase0,median_area_phase0,mean_area_phase_avg,median_area_phase_avg,bits_phase_min,bits_phase_max
8,3.3,1.6,2.8354402196073796,3.2929635134665878,2.103440279736857,2.1351675742506977,1.6699286054084532,1.6147777777777776,2.8052580105707747,3.939267449636395
16,2.19,2.45,1.9647324531813533,2.1854517577667707,3.4641807857277422,3.4574656977565734,2.597832418854238,2.635277777777778,1.9038396336174752,3.036836185994871
32,1.28,4.38,1.1676185705024764,1.2751702653467594,8.379226261463941,8.255992850465722,4.972907634707127,4.4645,1.012957150328966,2.2322245566370373
64,0.67,10.04,0.624633001023227,0.6668161677420166,24.114223410334723,23.280896470668196,11.800128422258156,10.373888888888889,0.26049936903070275,1.9214767568281839
```

Extra black px^2, all boxes against the tight ink box (p1b_extra_px.csv):

```
G,grid,grid_bits,grid_extra_px2,wc_extra_px2_same_bits,ratio
8,phase0,2.8354402196073796,936.4527018503468,593.2573557766175,1.5784931998431968
8,phase_avg,3.2929635134665878,586.7652381621725,567.7334297022942,1.0335224375810637
16,phase0,1.9647324531813533,2211.2262988734133,688.9852441875781,3.2093957273073337
16,phase_avg,2.1854517577667707,1377.3540817760845,657.5936162543767,2.094536880727995
32,phase0,1.1676185705024764,5881.9571255847395,875.9744875521749,6.714758488025484
32,phase_avg,1.2751702653467594,3342.531769003905,839.4618893671405,3.9817552307512094
64,phase0,0.624633001023227,18390.63403417943,1192.3688405714663,15.423611728536413
64,phase_avg,0.6668161677420166,8808.887143459559,1165.0259681159355,7.561107979168201
,Padme,3.397888960042309,570.2676763140274,,
,width-class C=4,3.6583043047854855,547.5716871530738,,
,width-class C=8,2.843464283511673,592.5395503594129,,
,width-class C=64,0.6450015783168469,1174.814275935316,,
,field box,1.377473396640408e-14,2649.746698252262,,
,fixed p95,0.21460274684362776,1345.8991471863424,,
```

## P2a font unknown (3 sizes, fonts marginalised)

| method | bits | min_entropy | worst_name | worst_name_max | top10 |
|---|---|---|---|---|---|
| exact box | 5.448 | 3.795 | 17.478 | 17.695 | 0.386 |
| square grid G=8 | 1.641 | 1.451 | 12.870 | 13.415 | 0.125 |
| square grid G=64 | 0.455 | 0.412 | 7.750 | 9.701 | 0.074 |
| Padme | 1.810 | 1.712 | 13.204 | 13.930 | 0.135 |
| width-class C=8 | 1.584 | 1.497 | 14.615 | 15.388 | 0.124 |
| width-class C=64 | 0.482 | 0.473 | 10.183 | 13.209 | 0.076 |
| fixed p95 | 0.170 | 0.342 | 14.893 | 15.048 | 0.067 |
| field box | 0.000 | -0.000 | 0.000 | 0.000 | 0.059 |
| uniform U(0,8) | 1.513 | 1.437 | 12.345 | 12.824 | 0.120 |
| uniform U(0,16) | 1.185 | 1.174 | 11.569 | 12.051 | 0.107 |
| uniform U(0,32) | 0.781 | 0.817 | 10.346 | 11.224 | 0.090 |

## P2a wrong prior (uniform ranking prior), top-k

| method | r | top1 | top10 |
|---|---|---|---|
| exact box | 1 | 0.009 | 0.062 |
| Padme | 1 | 0.001 | 0.005 |
| width-class C=8 | 1 | 0.000 | 0.003 |
| width-class C=64 | 1 | 0.000 | 0.000 |
| fixed p95 | 1 | 0.000 | 0.002 |
| field box | 1 | 0.000 | 0.000 |
| uniform U(0,8) | 1 | nan | 0.002 |
| uniform U(0,8) | 8 | nan | 0.010 |
| uniform U(0,16) | 1 | nan | 0.001 |
| uniform U(0,16) | 8 | nan | 0.007 |
| uniform U(0,32) | 1 | nan | 0.001 |
| uniform U(0,32) | 8 | nan | 0.004 |

## P2b unredact (github.com/Alex-Gilbert/unredact @196cc32)

| defence | tolerance | truth_in_tool_list | truth_returned_given_listed | tool_median_fraction_of_list | ours_median_fraction_of_list | tool_share_le10 |
|---|---|---|---|---|---|---|
| exact box, raw | 1.000 | 0.970 | 0.000 | 0.039 | 0.048 | 0.167 |
| exact box, raw | 2.000 | 0.970 | 0.257 | 0.097 | 0.048 | 0.064 |
| exact box, raw | 4.000 | 0.970 | 0.780 | 0.180 | 0.048 | 0.000 |
| exact box, calibrated | 0.500 | 0.970 | 0.876 | 0.045 | 0.048 | 0.011 |
| exact box, calibrated | 1.000 | 0.970 | 0.997 | 0.064 | 0.048 | 0.000 |
| exact box, calibrated | 2.000 | 0.970 | 1.000 | 0.103 | 0.048 | 0.000 |
| width-class C=8, calibrated | 5.000 | 0.970 | 1.000 | 0.217 | 0.180 | 0.000 |
| width-class C=16, calibrated | 9.000 | 0.970 | 1.000 | 0.371 | 0.335 | 0.000 |
| width-class C=32, calibrated | 17.000 | 0.970 | 1.000 | 0.650 | 0.633 | 0.000 |
| width-class C=64, calibrated | 33.000 | 0.970 | 1.000 | 0.781 | 0.782 | 0.000 |

## P3 status (language-model pilot)
Running on Spot L4 `guard-v3-e2` (europe-west1-b), 3 shards x 50 synthetic names, GPU at 100%. Started 2026-12-03 ~16:19 AEDT. The Mac launcher (/tmp/gv3_e2/launch_v3.sh) copies results to /tmp/gv3_e2/out and deletes the VM when all three shards finish. Not complete at time of writing.
