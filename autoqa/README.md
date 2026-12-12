# Run 1,100 simulated AutoQA cases on Minikube

**Verified on 2026-12-12.** Job `demo-1797069100` ran from 17:51:40 to 18:04:07 Taipei time (12 minutes 27 seconds), including startup. The pool grew from two to four VMs. The four guests completed 331, 220, 215 and 334 cases. All 1,100 IDs passed with a matching log per case. The dispatcher returned the pool to zero. This was a manual run of the CronJob template. The nightly schedule remains suspended until step 4. At zero replicas the HPA can show `ScalingDisabled` and `<unknown>` CPU because no workers are running.

Use Git Bash on Windows, with Docker Desktop running, or Linux Bash. Install minikube, kubectl, virtctl, OpenSSL 1.1.1+ and standard Unix tools. All Kubernetes commands target Minikube explicitly, even if docker-desktop is current. No real test suite, CDI, Multus or pre-existing disks are required.

## 1. Start or reuse the cluster

From the repository root, run the following once per shell.

```bash
cd autoqa
export MSYS_NO_PATHCONV=1
k() { kubectl --context=minikube -n autoqa "$@"; }
minikube status -p minikube
```

**If the cluster is running, skip to step 2.** To resume a stopped profile, use `minikube start -p minikube --keep-context`.

Only for a deliberate rebuild, `minikube delete -p minikube` destroys the profile, VM disks and saved reports. Export anything you need first. Never include deletion in routine test runs.

For a new profile on the tested 8 CPU, 16 GiB Docker host, run

```bash
minikube start -p minikube --driver=docker --container-runtime=containerd \
  --kubernetes-version=v1.35.0 --cpus=8 --memory=12288 --cni=flannel \
  --keep-context --addons=metrics-server,kubevirt
minikube -p minikube image pull docker.io/kubevirt/fedora-cloud-container-disk-demo:latest
minikube -p minikube image pull docker.io/library/python:3.12-slim
```

The Docker driver uses Docker Desktop's engine. The separate docker-desktop Kubernetes cluster is not a deployment target. Keep the host awake and Docker running overnight.

## 2. Check readiness

```bash
kubectl --context=minikube wait --for=condition=Ready node/minikube --timeout=5m
kubectl --context=minikube -n kube-system rollout status deployment/metrics-server --timeout=5m
kubectl --context=minikube wait --for=create crd/kubevirts.kubevirt.io --timeout=5m
kubectl --context=minikube -n kubevirt wait --for=create kubevirt/kubevirt --timeout=5m
kubectl --context=minikube -n kubevirt wait --for=condition=Available kubevirt/kubevirt --timeout=15m
kubectl --context=minikube -n kubevirt rollout status daemonset/virt-handler --timeout=5m
kubectl --context=minikube get pods -A
kubectl --context=minikube top nodes
kubectl --context=minikube get storageclass
virtctl --context=minikube version
```

Wait for CPU numbers, a default storage class and healthy KubeVirt components. Image pulls can take several minutes. If these checks fail, inspect `kubectl --context=minikube get events -A --sort-by=.metadata.creationTimestamp` and `minikube -p minikube ssh -- "ls -l /dev/kvm /dev/net/tun"`. The worker pool requests one CPU and 2 GiB per VM plus overhead.

On this Windows / Docker Desktop host, nested KVM took over 20 minutes without finishing Fedora startup. For this dedicated Minikube lab, apply the following once before creating workers to reproduce the software emulation run. This setting affects all newly started VMs on this profile. On hosts with fast hardware virtualization, skip it. To revert while idle, change `true` to `false` in emulation.yaml and repeat the patch.

```bash
kubectl --context=minikube -n kubevirt patch kubevirt kubevirt --type=merge --patch-file emulation.yaml
kubectl --context=minikube -n kubevirt get kubevirt kubevirt -o jsonpath='{.spec.configuration.developerConfiguration.useEmulation}'
```

## 3. Run the simulation

The installer uses the dedicated autoqa namespace. It applies jobs.yaml, generates a TLS certificate and shared worker token, creates cloud-init data and a suite ConfigMap, then applies workers.yaml. Reinstall only while idle. Installation suspends nightly starts and rotates credentials. The separate 07:00 cutoff also applies to manual runs.

```bash
bash demo.sh 1100
job=$(k get jobs --sort-by=.metadata.creationTimestamp -o name | grep '^job.batch/demo-' | tail -1)
k logs -f "$job" --pod-running-timeout=3m
k wait --for=condition=complete "$job" --timeout=3m
k get jobs,vmirs,vmi,hpa
```

For a shorter smoke test use `bash demo.sh 60` instead. The installer generates unique case IDs. The guest runs run-case.sh for each ID, consuming CPU for roughly half a second. A successful full run prints `Total 1100 failed 0`. The Job should complete and the VM count return to zero. A short run may finish before HPA collects metrics.

In another terminal, observe scale-up while cases are running.

```bash
kubectl --context=minikube -n autoqa get hpa autoqa -w
# After Ctrl+C
kubectl --context=minikube -n autoqa get vmirs,vmi,pods
kubectl --context=minikube -n autoqa describe hpa autoqa
kubectl --context=minikube -n autoqa top pods -l app=autoqa-worker
kubectl --context=minikube -n autoqa get events --sort-by=.metadata.creationTimestamp
kubectl --context=minikube -n autoqa logs -l app=autoqa-worker -c guest-console-log --prefix --tail=5
```

On this host the initial HPA target showed `<unknown>` for over two minutes while Metrics Server collected samples. The first scale-up happened during Fedora boot. A Running VMI can still be starting Linux. Check the dispatcher for completed case IDs before concluding that guest execution works. Boot CPU alone can trigger the HPA.

For a boot diagnostic, substitute a running VMI name in `virtctl --context=minikube -n autoqa console VMI_NAME`. Disconnect with Ctrl+]. No guest login password is configured. The VM needs outbound access to the dispatch ClusterIP on TCP 8443. Reinstall while idle if the Service IP changes or before the one-year certificate expires.

Never launch overlapping manual Jobs. The dispatcher leases one case per VM. Lost leases expire after 17 minutes and permit up to three attempts. Tests must tolerate reruns. A test exceeding 15 minutes gets code 124. Three lost leases give 125. Nonzero results fail the Job after remaining cases finish. If increasing the case timeout in worker.py, increase the lease in dispatch.py too.

## 4. Enable the schedule

```bash
k patch cronjob nightly --type=merge -p '{"spec":{"suspend":false}}'
k get cronjobs
```

The [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) starts Monday through Friday at 20:00 Asia/Taipei. Enabling within ten minutes of a missed start can trigger a run. The dispatcher sets two replicas. The [VMIRS HPA](https://kubevirt.io/user-guide/user_workloads/replicaset/) can grow to four based on average launcher Pod CPU above 600m. Scale-down is disabled during work to protect running cases. Completion or the 10.5-hour dispatcher timeout requests zero, which [pauses CPU autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/#implicit-maintenance-mode-deactivation). A separate daily 07:00 Job requests zero as backup. Cluster outages can prevent cleanup.

Budget for boot, retries and slow tests. For 1,100 cases averaging two minutes, four continuously busy workers need about 9 hours 10 minutes. Two need 18 hours 20 minutes. CPU scaling can stay at two for browser or network waits. If four are essential and fit, change both minReplicas and the initial scale(2) to four or configure a queue metric through a metrics adapter.

## 5. Retrieve reports after a run

After the manual Job finishes, check all case IDs, exit codes and log files on the PVC. Use the Job variable from step 3 or pass the Job name directly. The verifier creates a temporary read-only reader Pod and removes it on exit.

```bash
bash verify.sh "$job"
```

To download the reports as well, run

```bash
k apply -f reports.yaml
k wait --for=condition=Ready pod/reports-reader --timeout=2m
k exec reports-reader -- ls -lt /reports
k cp reports-reader:/reports "./results-$(date +%s)"
k delete pod reports-reader
```

Each dispatcher Pod has a directory with cases.txt, results.jsonl and the last 32 KiB of output per case. Compare the listed IDs against completed IDs after interruptions. Queue state lives in memory. A crashed dispatcher needs a new run with missing IDs. Archive and prune reports before the 5 GiB disk fills.

## 6. Pause or stop

```bash
k patch cronjob nightly --type=merge -p '{"spec":{"suspend":true}}'
k get jobs
# Only for an intentional abort, set job to the active Job name first.
k delete "$job" --wait=true
k scale vmirs autoqa --replicas=0
k get vmirs,vmi
```

Suspension alone allows current work to finish. An abort can leave partial results. Keep the reports PVC for recovery.
