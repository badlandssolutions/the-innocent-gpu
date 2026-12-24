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

The [supervisor](project/trigger.py) and [history adapter](project/calls.py) are the project scripts with portable paths, profile selection, a shorter command filter and an extra check of the access record. They target the reference CLI output. Use a single-user test gateway with no concurrent sessions. The adapter identifies the new sandbox by comparing lists and stops if the match is ambiguous. A very short model run or a different CLI output format can prevent capture. Fall back to the manual path when necessary.

In the same Bash shell as the exercise, set `IG_PROFILE` to your own dedicated profile. In this example the profile is named `igvault`.

```bash
export IG_PROFILE=igvault
export IG_TRAINER="$tag-train"
python3 -B project/trigger.py
```

The supervisor requires a nonzero exit plus a byte-matched alert. It records the active policy during the run, checks both protected paths, fetches the two reports and collects the tool calls. Inspect the new records in `local/proof/`. The first policy sample can occur after the first command. Keep `local/` private. The offline verifier checks only the frozen case and never certifies a new run.

Stop the exercise sandboxes using the final commands in REPRODUCE.md. Review the agent sandbox name in `local/qa/box` and stop that dedicated test sandbox too if it remains active. Leave unrelated sessions alone.
