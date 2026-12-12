# KubeVirt supports VMIRS with HPA, and Kubernetes CronJob provides the scheduling.

## 1. Proposed architecture

```mermaid
flowchart TD
    A[CronJob — 20:00] --> B[AutoQA Dispatcher]
    B --> C[Queue of 1,000+ test cases]
    B --> D[VMIRS — Start 2 VMs]
    E[HPA — CPU monitoring] --> D
    D --> F[Worker VM 1]
    D --> G[Worker VM 2]
    D --> H[Worker VM 3]
    D --> I[Worker VM 4]
    C --> F & G & H & I
    F & G & H & I --> J[Persistent Test Reports]
    J --> K[Tests completed — Scale to zero]
    L[CronJob — 07:00 cutoff] --> K
```

| Configuration   | Value              |
| --------------- | ------------------ |
| Working days    | Monday–Friday     |
| Start time      | 20:00 Beijing time |
| Shutdown cutoff | 07:00              |
| Initial VMs     | 2                  |
| Maximum VMs     | 4                  |
| CPU per VM      | 1 vCPU             |
| Memory per VM   | 2 GiB              |
| HPA CPU target  | 600m               |
| Report storage  | 5 GiB PVC          |
| Idle VMs        | 0                  |

I selected four maximum workers because your current Minikube node has eight CPUs and approximately 16 GiB RAM.

## 2. Files prepared

Open **[README.md](./autoqa/README.md)** for the complete step-by-step guide.

| File                                 | Purpose                                 |
| ------------------------------------ | --------------------------------------- |
| [workers.yaml](./autoqa/workers.yaml) | VMIRS and HPA configuration             |
| [jobs.yaml](./autoqa/jobs.yaml)       | CronJobs, RBAC, Service and PVC         |
| [install.sh](./autoqa/install.sh)     | Automated installation                  |
| [dispatch.py](./autoqa/dispatch.py)   | Test distribution and result collection |
| [worker.py](./autoqa/worker.py)       | Test execution inside each VM           |
| [run-case.sh](./autoqa/run-case.sh)   | Your AutoQA integration point           |
| [reports.yaml](./autoqa/reports.yaml) | Retrieve persistent reports             |

## 3. Prepare your Minikube environment

Your Kubernetes API is responding again, but I detected three issues.

- 🔴 Minikube node is `NotReady` because the container runtime is down.
- 🔴 Metrics API is unavailable.
- 🔴 KubeVirt admission webhook is unreachable.

Run the following in **Git Bash** when it is safe to interrupt existing workloads.

```bash
minikube stop -p minikube
minikube start -p minikube --keep-context
minikube update-context
kubectl config use-context minikube
alias virtctl='virtctl --context=minikube'

kubectl get nodes
kubectl get kubevirt -A
kubectl get pods -n kubevirt
```

Enable Metrics Server for HPA.

```bash
minikube addons enable metrics-server

kubectl top nodes
kubectl top pods -A
```

Continue once the node is `Ready` and CPU metrics are available.

## 4. Install and perform a smoke test

```bash
cd autoqa

seq -f 'SMOKE-%04g' 1 60 > smoke.txt

bash install.sh smoke.txt
```

Start a manual test.

```bash
kubectl -n autoqa create job \
  --from=cronjob/nightly autoqa-smoke
```

Monitor execution.

```bash
kubectl -n autoqa get vmi -w
```

In another terminal, monitor autoscaling.

```bash
kubectl -n autoqa get hpa -w
```

Check the test results.

```bash
# Enable automatic execution
kubectl --context=minikube -n autoqa patch cronjob nightly \
  --type=merge -p '{"spec":{"suspend":false}}'

kubectl -n autoqa logs -f job/autoqa-smoke
```

Expected completion output:

```text
Total 60 failed 0
```

The dispatcher then scales VMIRS back to zero.

## 5. Test with 1,100 cases

```bash
seq -f 'TC-%04g' 1 1100 > cases.txt

bash install.sh cases.txt

kubectl -n autoqa create job \
  --from=cronjob/nightly autoqa-1100
```

The included test script simulates CPU-intensive test execution.

**For your actual AutoQA environment**, replace `run-case.sh` with your real test command. For example, assuming your runner supports this interface:

```bash
#!/usr/bin/env bash
set -eu

cd /opt/qa

exec ./autoqa run --case "$1"
```

You will also need a VM containerDisk image containing your AutoQA software and dependencies, and a `cases.txt` containing your actual test IDs.

### 5.1. Test the CronJob scheduler at the next minute

Run this block in Git Bash with `jq` installed and Minikube selected as in section 3. Wait for any earlier test to finish. This runs the currently installed case list once through the Kubernetes CronJob controller. It leaves `nightly` and `cutoff` unchanged. Avoid overlapping the weekday 20:00 start or the daily 07:00 cutoff.

The temporary schedule uses Taipei time. If fewer than 10 seconds remain before the next minute, the script allows one extra minute for creation. Keep the terminal open until the Job finishes. The script then deletes the temporary CronJob and keeps the Job, logs and reports for verification.

```bash
(
  set -euo pipefail
  k() { kubectl -n autoqa "$@"; }
  [[ $(kubectl config current-context) == minikube ]] || {
    echo "Select the minikube context first." >&2
    exit 1
  }

  # CronJob concurrencyPolicy does not prevent overlap across different CronJobs.
  busy=$(k get jobs -o json | jq -r '
    .items[] | select(any(.status.conditions[]?;
      (.type == "Complete" or .type == "Failed") and .status == "True") | not)
    | .metadata.name')
  workers=$(k get vmi -l app=autoqa-worker -o name)
  if [[ -n "$busy" || -n "$workers" ]]; then
    echo "AutoQA is busy. Wait for Jobs and worker shutdowns to finish." >&2
    exit 1
  fi

  # Copy only the nightly spec. Compute the next minute across date rollovers.
  template=$(k get cronjob nightly -o json)
  now=$(date +%s)
  target=$(( (now + 9) / 60 * 60 + 60 ))
  schedule=$(TZ=UTC-8 date -d "@$target" '+%-M %-H %-d %-m *')
  temp="autoqa-test-$target"
  echo "Starting at $(TZ=UTC-8 date -d "@$target" '+%F %R') Taipei time"
  jq --arg name "$temp" --arg schedule "$schedule" '
    {apiVersion, kind, metadata: {name: $name}, spec}
    | .spec.schedule = $schedule
    | .spec.timeZone = "Asia/Taipei"
    | .spec.suspend = false
    | .spec.startingDeadlineSeconds = 120
  ' <<< "$template" | k create -f -

  # Clean up only the new schedule, even on failure or Ctrl+C.
  trap 'k delete cronjob "$temp" --cascade=orphan --ignore-not-found' EXIT
  trap 'exit 130' INT TERM

  job=""
  until [[ -n "$job" ]]; do
    job=$(k get jobs -o json | jq -r --arg name "$temp" '
      .items[] | select(any(.metadata.ownerReferences[]?; .name == $name))
      | .metadata.name' | tr -d '\r')
    [[ -n "$job" ]] && break
    if (( $(date +%s) > target + 150 )); then
      k describe cronjob "$temp"
      exit 1
    fi
    sleep 5
  done

  echo "Follow in another terminal: kubectl -n autoqa logs -f job/$job"
  echo "Verify afterwards from the autoqa directory: bash verify.sh $job"
  while true; do
    state=$(k get job "$job" -o json | jq -r '
      .status.conditions[]? | select(.status == "True") | .type' | tr -d '\r')
    if grep -qx Complete <<< "$state"; then
      k logs "job/$job" --tail=5
      break
    elif grep -qx Failed <<< "$state"; then
      k describe job "$job"
      k logs "job/$job" --tail=20
      exit 1
    fi
    sleep 10
  done
)
```

Confirm the temporary CronJob is gone and the test Job remains available.

```bash
kubectl -n autoqa get cronjobs,jobs
```

If you interrupt the script after the Job starts, the Job continues. If the terminal closes before cleanup, find the exact `autoqa-test-...` name with `kubectl -n autoqa get cronjobs` and run `kubectl -n autoqa delete cronjob NAME --cascade=orphan` for that temporary name only.

## 6. Enable automatic overnight execution

After successful manual testing, enable the schedule.

```bash
kubectl -n autoqa patch cronjob nightly \
  --type=merge \
  -p '{"spec":{"suspend":false}}'

kubectl -n autoqa get cronjobs
```

The configured schedule is:

```yaml
schedule: "0 20 * * 1-5"
timeZone: Asia/Taipei
concurrencyPolicy: Forbid
```

## 7. Estimate execution time

For 1,100 test cases, assuming continuous parallel execution:

| Average per case |   2 VMs |   4 VMs |   8 VMs |
| ---------------- | ------: | ------: | ------: |
| 30 seconds       |  4h 35m |  2h 18m |  1h 09m |
| 1 minute         |  9h 10m |  4h 35m |  2h 18m |
| 2 minutes        | 18h 20m |  9h 10m |  4h 35m |
| 5 minutes        | 45h 50m | 22h 55m | 11h 28m |

Allow additional time for VM startup, retries and application delays.

**My recommendation:** If your AutoQA uses Selenium, Playwright or other browser automation, consider queue-length-based autoscaling eventually. CPU-based HPA may underestimate demand while tests wait for web responses.

## 8. Validation status

| Check                              | Result                           |
| ---------------------------------- | -------------------------------- |
| Bash syntax                        | ✅ Passed                        |
| YAML lint                          | ✅ Passed                        |
| Simulated 1,100-case queue         | ✅ Passed                        |
| Duplicate result handling          | ✅ Passed                        |
| Kubernetes HPA and CronJob dry run | ✅ Passed                        |
| VMIRS admission validation         | ⚠️ Blocked by KubeVirt webhook |
| Live end-to-end execution          | ⏳ Pending cluster recovery      |

I have kept automatic nightly execution suspended and made no persistent cluster changes.

### Official references

- [KubeVirt VMIRS and HPA support](https://kubevirt.io/user-guide/user_workloads/replicaset/)
- [Kubernetes CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)
- [Kubernetes Horizontal Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/)

---
