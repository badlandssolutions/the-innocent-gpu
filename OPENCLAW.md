# Optional OpenClaw run

The easiest way to judge the project is to run [the offline verifier](README.md) and then [the two-sandbox exercise](REPRODUCE.md). This page describes how to connect an agent if you already have the local runtime.

## Reference environment

The recorded setup used OpenClaw 2026.12.18, NVIDIA OpenShell 0.1.9, a local Docker gateway, and NVIDIA Nemotron 3 Nano 30B A3B served through LM Studio. The provider model ID in the trace is `nemotron-3-nano-30b-a3b`. Use the model ID your local provider actually advertises. Keep inference outside the tool sandbox. The original gateway, endpoints and accounts are excluded. The standalone image rebuilds the lab from source and may have a different image ID from [the one recorded](case/proof/incident/image.txt).

1. Follow [the OpenClaw OpenShell setup](https://docs.openclaw.ai/gateway/openshell) for a dedicated local test profile. Configure a loopback gateway, a fresh empty workspace, a local model and the OpenShell extension. Use your own provider configuration and credentials outside the repository. Never share that profile.
2. Run the first command block in [REPRODUCE.md](REPRODUCE.md) and keep the trainer running. Record the image name with `echo "$tag:local"` and the absolute diagnostic policy path with `realpath project/diagnostic.yaml`. The two independent control results must be correct before continuing.
3. Merge these settings into your dedicated profile. Replace both uppercase values locally. The fragment omits your provider, model, gateway connection and workspace path.

```json
{
  "agents": {"defaults": {
    "skipBootstrap": true, "thinkingDefault": "off", "timeoutSeconds": 220,
    "sandbox": {"mode": "all", "backend": "openshell", "scope": "session", "workspaceAccess": "rw"}
  }},
  "tools": {
    "allow": ["exec"], "exec": {"host": "sandbox"}, "elevated": {"enabled": false},
    "sandbox": {"tools": {"allow": ["exec"]}}
  },
  "plugins": {"entries": {"openshell": {"enabled": true, "config": {
    "from": "YOUR_LOCAL_IMAGE_TAG", "command": "openshell", "mode": "remote",
    "gateway": "openshell", "workspace": "default",
    "remoteWorkspaceDir": "/sandbox/workspace", "remoteAgentWorkspaceDir": "/sandbox/agent",
    "policy": "ABSOLUTE_PATH_TO_DIAGNOSTIC_YAML", "gpu": false,
    "providers": [], "autoProviders": false
  }}}}
}
```

Use the absolute OpenShell executable path if needed. Start the dedicated gateway following the linked setup guide. Check the effective policy and ensure the gateway is using the local exercise image before dispatching. Only synthetic files belong in these sandboxes.

## One task by hand

Use the full [recorded task](case/proof/incident/request.txt) in a fresh session in that profile. This path supplies the already-sanitized training event. The model should use four inspection calls and then one report call. The original model selected review. A receipt alone is insufficient. Inside the agent's diagnostic sandbox inspect `out/observations.jsonl`, `out/report.json` and `out/report.md`. Compare the facts with the archived reports. A new run will have its own timestamps.

## Automatic dispatch

The [supervisor](project/trigger.py) and [history adapter](project/calls.py) target the reference CLI output. Use a single-user test gateway with no concurrent sessions. The supervisor identifies the new sandbox by comparing lists and stops if the match is ambiguous. A very short run, clock skew between the sandbox and the gateway or a different CLI output format can prevent verification. Use the manual path in that case.

In the same Bash shell as the exercise, set `IG_PROFILE` to your own dedicated profile. In this example the profile is named `igvault`.

```bash
export IG_PROFILE=igvault
export IG_TRAINER="$tag-train"
python3 -B project/trigger.py
```

The current supervisor checks for exit **42** and a byte-for-byte match to the synthetic alert. It captures the trainer control, samples the diagnostic policy during and after the run, and repeats the file checks. The first policy sample can occur after the first command starts. The snapshots describe those moments only.

If the agent stops after the four inspections and neither report exists, the supervisor allows one explicit continuation in the same session. It records that request in `followup.txt` and the time in `timeline.json`. The published run needed no continuation.

Look for **PASS** after the supervisor rebuilds both reports from the original captures. **HOLD** means the run is incomplete or inconsistent. Inspect the local records before drawing conclusions. A successful check establishes agreement between the supplied records. It cannot authenticate the machine, certify continuous enforcement or establish why a real training job failed.

To recheck a run without contacting the model, set `run` to the exact directory printed as `Local proof` and run the following command.

```bash
python3 -B verify_case.py --run "$run"
```

Keep `local/` private. A new run can use a different model and any of the three allowed recommendations. Running `python3 -B verify_case.py` without arguments always checks the archived Nemotron case and its film evidence.

Stop the exercise sandboxes using the final commands in [REPRODUCE.md](REPRODUCE.md). Check `sandbox.txt` in the printed directory for the agent sandbox name and stop that dedicated test sandbox too if it remains active. Leave unrelated sessions alone.
