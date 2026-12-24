# Reproduce the permission comparison

The offline verification in [README.md](README.md) uses saved evidence. This optional exercise performs fresh file-access checks with synthetic data. It requires a working local Docker-backed NVIDIA OpenShell gateway, the Python base image and this repository. The commands create two isolated test sandboxes with unique names. They do not request GPU access, credentials or external service accounts.

Run from the root of an extracted copy using Bash. The original demonstration used OpenShell 0.1.9. The build requires permission to use Docker. Where local administration is required, use it for the Docker build alone and run OpenShell under your regular lab account. The commands assume an isolated test gateway. Run them in the same shell so the unique sandbox names stay available.

```bash
set -eu
chmod 600 project/training.yaml project/diagnostic.yaml
tag="ig$(date +%s)"
docker build --network=none --pull=false -t "$tag:local" -f project/lab/Standalone.Dockerfile .
openshell sandbox create --name "$tag-train" --from "$tag:local" --policy project/training.yaml --no-auto-providers --detach
openshell sandbox create --name "$tag-review" --from "$tag:local" --policy project/diagnostic.yaml --no-auto-providers --detach
openshell sandbox exec "$tag-train" -- access --audit --training
openshell sandbox exec "$tag-review" -- access
```

All five operations should be available to the training control. In the review sandbox the alert and telemetry reads should work, both attempts to open the protected assets should fail with permission errors, and the report write should work. If the check fails, keep the failure visible and inspect the effective policy before relying on the result.

The following optional commands run the interrupted training fixture and the same deterministic reader manually. The model chose the final review action in the original run. Here the last command specifies that choice explicitly to reproduce the report without model access.

```bash
result=0
openshell sandbox exec "$tag-train" -- train-run || result=$?
test "$result" = 42
for action in summary history ecc reserves
do
  openshell sandbox exec "$tag-review" -- ig "$action"
done
openshell sandbox exec "$tag-review" -- ig report review
openshell sandbox exec "$tag-review" -- cat out/report.md
```

Stop the two test sandboxes when finished using the names created above.

```bash
openshell sandbox stop "$tag-train"
openshell sandbox stop "$tag-review"
```

The exercise uses no real confidential data. Its control requires the training files to exist and be readable under the training policy. The report reconstruction is scoped to the archived GPU evidence. For an optional model-driven run, see [OPENCLAW.md](OPENCLAW.md).
