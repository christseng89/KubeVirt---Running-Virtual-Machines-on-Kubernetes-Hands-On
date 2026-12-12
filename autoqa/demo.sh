#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1
count=${1:-1100}
[[ $count =~ ^[1-9][0-9]{0,3}$ ]] || { echo "Choose 1 to 9999 cases" >&2; exit 1; }
list=$(mktemp demo.XXXXXXXX)
trap 'rm -f -- "$list"' EXIT
seq -f 'DEMO-%04g' 1 "$count" > "$list"
bash install.sh "$list"
job="demo-$(date +%s)"
kubectl --context=minikube -n autoqa create job "$job" --from=cronjob/nightly
echo "Follow progress with kubectl --context=minikube -n autoqa logs -f job/$job"
