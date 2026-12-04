# Environment

Commit: `5bba1d75f1be7b0905e60ad10282032635b565a2` on `v2-experiments`, from a read-only `git rev-parse HEAD`.

Scoring VM: Spot `g2-standard-8`, NVIDIA L4, zone `europe-west1-b`. Image family `pytorch-2-9-cu129-ubuntu-2404-nvidia-580`.

The startup check required numpy 2.5.5 and Pillow 13.0.0 with RAQM, and it passed before scoring. Quantisation config: 4-bit NF4, double quant, float16 compute. Recorded result: `bitsandbytes-4bit-nf4`.

Model: `Qwen/Qwen2.5-7B-Instruct`, revision `a09a35458c702b33eeacc393d103063234e8bc28`.

Gate values recorded on the VM: exact box 6.65431120912241, width-only 5.281303013132832.
