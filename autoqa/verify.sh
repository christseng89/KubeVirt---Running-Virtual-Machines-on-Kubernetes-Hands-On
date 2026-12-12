#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1
k() { kubectl --context=minikube -n autoqa "$@"; }
job=${1:?Pass the demo Job name}
job=${job#job.batch/}
pod=$(k get pods -l "job-name=$job" -o jsonpath='{.items[0].metadata.name}')
k create -f reports.yaml
trap 'k delete pod reports-reader --ignore-not-found' EXIT
k wait --for=condition=Ready pod/reports-reader --timeout=2m
k exec -i reports-reader -- python - "$pod" <<'PY'
import json, sys
from collections import Counter
from pathlib import Path
folder = Path("/reports") / sys.argv[1]
cases = (folder / "cases.txt").read_text().splitlines()
rows = [json.loads(line) for line in (folder / "results.jsonl").read_text().splitlines()]
ids = [r["case"] for r in rows]
failed = sum(r["code"] != 0 for r in rows)
logs = [folder / (case + ".log") for case in cases]
missing = sum(not log.is_file() for log in logs)
print(f"{folder.name} expected={len(cases)} results={len(rows)} unique={len(set(ids))} failed={failed} missing_logs={missing}")
if not cases or sorted(cases) != sorted(ids) or len(set(ids)) != len(ids) or failed or missing:
    sys.exit(1)
workers = Counter()
for case, log in zip(cases, logs):
    prefix = f"Running {case} on "
    first = log.read_text().split("\n", 1)[0]
    if first.startswith(prefix):
        workers[first[len(prefix):]] += 1
for worker, count in sorted(workers.items()):
    print(f"{worker} completed {count} cases")
PY
