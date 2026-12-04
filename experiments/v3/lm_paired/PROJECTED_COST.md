# Projected cost, written before the VM was created

Machine: Spot `g2-standard-8` with one NVIDIA L4, no external IP, boot disk 100 GB pd-balanced, max run 6 hours, termination action DELETE.

Rate: AUD 0.74 per hour, the list-price estimate used for the previous Spot L4 run of this scorer.

Previous run: 5.1 hours. Same scoring load here (150 names, 6 defences, at most 128 scored names each).

| case | hours | AUD, rounded up to the cent |
| --- | --- | --- |
| expected, matching the previous run | 5.1 | 3.78 |
| allowance used for planning | 6.0 | 4.44 |
| stop after the current shard | 10.8 | 8.00 |
| hard cap, do not reach | 13.6 | 10.00 |

The 6 hour limit keeps a single VM under AUD 5 at this rate. A second VM is created only if Spot preempts the first. Two full 6 hour runs would be AUD 8.88, still under the AUD 10 cap, and the launcher stops after the current shard if the running estimate reaches AUD 8.
