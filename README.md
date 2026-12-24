[![The Innocent GPU. OpenClaw and NVIDIA OpenShell on an RTX 4090. Watch the 90-second demo.](evidence/cover.png)](https://youtu.be/HX8U16nMx2Y)

# The Innocent GPU

[![Verify WS-01 on Linux and Windows](https://github.com/badlandssolutions/the-innocent-gpu/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/badlandssolutions/the-innocent-gpu/actions/workflows/verify.yml)

**Can an AI agent investigate a failed training run without seeing a single training example?**

NVIDIA [launched the GeForce RTX 4090 on October 12, 2022](https://blogs.nvidia.com/blog/in-the-nvidia-studio-october-12/). More than four years later, I run mine 24/7. The driver reports four remapped rows. How many of its 192 memory banks still have High or Max spare-row availability?

**All 192.** [188 reported Max (97.92%) and the other four reported High](#all-192-banks-in-the-top-two-categories).

If a training job stops at 3 a.m., I want to know whether the count just went from four to five. OpenClaw checked six driver readings, NVIDIA Nemotron recommended operator review, and NVIDIA OpenShell kept the examples and checkpoint out of reach.

**[Watch the 90-second demo](https://youtu.be/HX8U16nMx2Y)** · [Read the DEV submission](https://dev.to/goro64/the-innocent-gpu-can-openclaw-investigate-a-crash-without-seeing-the-training-data-5ape) · [Open the incident report](case/proof/incident/report.md) · [Inspect all five calls](case/proof/incident/events.json)

[OpenClaw Challenge, Round 2](https://dev.to/challenges/openclaw-2026-12-16) · Workshop Wonders · North Pole Security

## Verify the run on a laptop

Download the [source ZIP](https://github.com/badlandssolutions/the-innocent-gpu/archive/refs/heads/main.zip) and open the extracted folder, or clone this repository. Python 3.10+ and its standard library are enough. These commands work offline without a GPU, an account, Docker or a model.

```sh
python3 -B verify_case.py
python3 -B row_watch.py
python3 -B -m unittest -v
```

On Windows, use `py -3` in place of `python3`. The first command rebuilds both reports in a temporary directory. It prints the actual tool sequence and the saved OpenShell checks, including these results.

```text
NVIDIA OpenShell          Trainer     Diagnostic  Recheck
Alert                     ALLOWED     ALLOWED     ALLOWED
GPU telemetry             ALLOWED     ALLOWED     ALLOWED
Training examples         ALLOWED     BLOCKED     BLOCKED
Checkpoint                ALLOWED     BLOCKED     BLOCKED
Report write              ALLOWED     ALLOWED     ALLOWED
Diagnostic policy snapshots match. Both protected reads were blocked.

Agent dispatch to exit    14.676 seconds
Remapped rows             4  4  4  4  4  4
Bank categories           188 Max, 4 High
PASS    Recorded run and scripted replay evidence agree.
```

The second command prints the six original measurements. The last runs the tests, including a missing report, a stale timestamp, a different export in the trainer and an unexpected checkpoint read. They use temporary copies and simulated CLI responses. [GitHub Actions](.github/workflows/verify.yml) runs these checks on Linux and Windows and exercises the synthetic trainer and reader in Docker on Linux. For a fresh OpenShell permission check, use [the two-sandbox exercise](REPRODUCE.md).

## How I tested the boundary

One container image. One Linux user, UID 1000. The [training policy](project/training.yaml) grants one extra directory, `/mnt/training`. The [diagnostic policy](project/diagnostic.yaml) leaves it out.

[![The trainer could read both protected files. The diagnostic tools could read telemetry and write a report but could open neither protected file.](evidence/Access.png)](evidence/OpenShell-terminal.png)

The [access check](project/lab/access) tries to open both files. A missing file fails the test. Only a permission error counts as blocked. I ran the same check in the trainer to prove that both files existed and were readable there.

| Inspect the evidence | What to look for |
| --- | --- |
| [Trainer](case/proof/incident/trainer.json) · [Diagnostic tools](case/proof/incident/permissions.json) · [Repeat check](case/proof/incident/recheck.json) | Same user and alert. The two protected reads change from allowed to blocked. |
| [First policy capture](case/proof/incident/before.yaml) · [After the run](case/proof/incident/after.yaml) · [After filming](case/proof/incident/filmed.yaml) | All three saved diagnostic policies match. |
| [Reproduce the two sandboxes](REPRODUCE.md) | Run fresh file checks with NVIDIA OpenShell and Docker on synthetic fixtures. |
| [Run OpenClaw with a local model](OPENCLAW.md) | Repeat the agent task on a dedicated profile with your own model service. |

The examples and reference checkpoint are synthetic fixtures in the image. Anyone with the image can inspect them. The comparison tests file access inside the two sandboxes. Keep real training data out of this lab. The [timeline](case/proof/incident/timeline.json) puts the first policy capture after the first tool call started. The matching snapshots show what was in effect at the times sampled.

## The fifth call matters

I stopped a small CPU training job at step 874 of 1,000. The supervisor saw exit code 42 and checked the exact [alert](case/proof/incident/alert.json) before starting a fresh OpenClaw session. The GPU measurements came from a separate read-only capture on my card.

During [rehearsal](evidence/rehearsal.json), the agent said it had saved both reports. Its tool history ended at call four. I changed the acceptance test. Here is the [recorded run](case/proof/incident/events.json) that passed it.

| Call | What it established |
| --- | --- |
| `ig summary` | Which device and counters the export contained |
| `ig history` | Whether the reported count changed across the six readings |
| `ig ecc` | Which error data the driver left unavailable |
| `ig reserves` | How many memory banks fell into each availability category |
| `ig report review` | The agent selected operator review and the tool wrote [Markdown](case/proof/incident/report.md) and [JSON](case/proof/incident/report.json) |

NVIDIA Nemotron chose between `review`, `escalate` and `insufficient`. The [Python tool](case/project/ig.py) calculated the numbers. The [verifier](case/project/verify.py) checks 12 input hashes, the five calls, the access controls and the report timestamp. It rebuilds both reports in a temporary directory. A plausible reply alone cannot pass.

The [current supervisor](project/trigger.py) runs that check automatically for new WS-01 sessions. It prints the local evidence directory so you can [repeat the check offline](OPENCLAW.md#automatic-dispatch). The original run and the two scripted film replays stay separate from new results.

## Read your own GPU

The standalone [row watcher](row_watch.py) defaults to the bundled case. With `--gpu`, it calls [nvidia-smi](https://docs.nvidia.com/deploy/nvidia-smi/) on the machine where you run it. It only queries selected fields. It makes no ECC changes, requests no reset and sends no data anywhere.

```sh
# Two readings from GPU 0, five seconds apart
python3 -B row_watch.py --gpu 0 --samples 2 --interval 5

# Optional CSV export and offline review
python3 -B row_watch.py --gpu 0 --samples 6 --interval 2 --csv > baseline.csv
python3 -B row_watch.py --read baseline.csv

# After a later alert on that same card
python3 -B row_watch.py --gpu 0 --csv > later.csv
python3 -B row_watch.py --read baseline.csv later.csv
```

The reader accepts UTF-8 and BOM-marked UTF-16 CSV files. It orders readings by driver local time, counts overlapping samples once and rejects conflicting readings at the same timestamp. Compare only readings from the same physical GPU. Exports omit serial numbers and UUIDs, so two cards of the same model cannot be distinguished. Older drivers may lack some query fields. You can also inspect the driver's summary with `nvidia-smi -i 0 -q -d ECC,ROW_REMAPPER`.

### All 192 banks in the top two categories

The part I like most about [NVIDIA’s row remapper](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/row-remapping.html) is what happens to the memory address. When a spare row takes over, my training code can keep using the same address. And NVIDIA exposes the [spare-row availability histogram](https://docs.nvidia.com/deploy/a100-gpu-mem-error-mgmt/latest/user-visible-statistics.html) so I can check the reserves myself.

[![RTX 4090 spare-row availability. Each square represents one bank. 188 banks reported Max and four reported High.](evidence/Banks.png)](case/input/08_later.csv)

Across six readings, **188 of 192 banks (97.92%) reported Max**, and the other four reported High. No bank fell into Partial, Low or None. The squares group banks by category.

From the [first reading](case/input/05_sample_01.csv) to the [last](case/input/08_later.csv), 118.562 seconds elapsed. The uncorrectable row-remap count held at four, with no pending remap and no failure flag. ECC was off, so OpenClaw kept unavailable DRAM error counts as `N/A`.

Now the next alert has a baseline. I can check for a change in the remap count while the training data stays private.

## What you see in the film

- [00:10 — OpenShell](https://youtu.be/HX8U16nMx2Y?t=10) shows the actual permission test on synthetic files.
- [00:23 — The investigation](https://youtu.be/HX8U16nMx2Y?t=23) and [01:01 — The decision](https://youtu.be/HX8U16nMx2Y?t=61) use scripted OpenClaw replays of the saved findings. The [replay records](evidence/replay.jsonl) reference the report hash.
- [01:16 — The comparison](https://youtu.be/HX8U16nMx2Y?t=76) puts the trainer and diagnostic results side by side.

The recordings, scripts and [capture notes](case/input/README.md) describe one experiment. The optional live reader is a companion utility. To check a downloaded copy on Linux, run `sha256sum -c SHA256SUMS`. These checks detect changed files. They cannot authenticate the original hardware.

## Credits

The recorded workflow used [OpenClaw](https://github.com/openclaw/openclaw), [NVIDIA OpenShell](https://github.com/NVIDIA/OpenShell) with [Docker](https://www.docker.com/), and [NVIDIA Nemotron 3 Nano 30B A3B](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16) served locally through [LM Studio](https://lmstudio.ai/). Inference ran outside the tool sandbox. The demo uses [Playwright](https://playwright.dev/), [FFmpeg](https://ffmpeg.org/), [Inter](https://rsms.me/inter/) and [JetBrains Mono](https://www.jetbrains.com/lp/mono/).

OpenAI Codex helped build and test the project and draft the documentation. The narration and board illustration are AI-generated. The driver readings are my own.
