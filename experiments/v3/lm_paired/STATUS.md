# Status

Scoring VM: `guard-lm-paired`, zone `europe-west1-b`, Spot `g2-standard-8` with one NVIDIA L4, no external IP, max run 6 hours, termination action DELETE.

Start: 2026-12-04 01:51:27 Australia/Melbourne. End: 2026-12-04 04:06:10 Australia/Melbourne. The VM was not preempted. It was deleted after the three shards finished, and its disk was deleted with it.

Gate, rebuilt on that VM from the pinned fonts and the 2010 Census file (sha256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708`): exact box 6.65431120912241 bits, width-only 5.281303013132832 bits, 18 cells, 50,000 names. Both match the required values.

Model revision `a09a35458c702b33eeacc393d103063234e8bc28`. Quantisation `bitsandbytes-4bit-nf4`. GPU NVIDIA L4.

Earlier Spot VMs in the same zone were deleted before scoring: pip could not install into the system Python (two tries), then the 4-bit load compiled a CUDA file and failed for lack of `Python.h`. The successful VM installed `python3-dev` first. No shard was repeated. Spend for those failed VMs is in `spend.csv`.

GPU hours, rounded from the spend rows: 2.8564. Estimated list price AUD 2.14, against the AUD 10 cap. The AUD 8 stop was not reached.

No step was skipped. The geometry gate passed before scoring. All 150 names were scored under all six defences, and `truth_in_scored` is 150/150 on every defence.
