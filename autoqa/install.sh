#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1
umask 077
tmp=$(mktemp -d .autoqa.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
k() { kubectl --context=minikube -n autoqa "$@"; }

kubectl --context=minikube cluster-info
kubectl --context=minikube get nodes
kubectl --context=minikube get crd virtualmachineinstancereplicasets.kubevirt.io
kubectl --context=minikube top nodes
kubectl --context=minikube create namespace autoqa --dry-run=client -o yaml | kubectl --context=minikube apply -f -
if k get vmirs autoqa -o name --ignore-not-found | grep -q .; then
  test "$(k get vmirs autoqa -o jsonpath='{.spec.replicas}')" = 0 || exit 1
fi
if k get jobs -o jsonpath='{.items[*].status.active}' | grep -q '[1-9]'; then
  echo "Check for active jobs before reinstalling" >&2
  exit 1
fi
sed 's/\r$//' "${1:-cases.txt}" > "$tmp/cases.txt"
awk '!/^[A-Za-z0-9][A-Za-z0-9_.-]*$/ || length>128 || seen[$0]++ {exit 1}
     END {if (!NR) exit 1}' "$tmp/cases.txt" || { echo "Invalid or duplicate case ID"; exit 1; }
k apply -f jobs.yaml
k patch cronjob nightly --type=merge -p '{"spec":{"suspend":true}}'
k get service dispatch -o jsonpath='{.spec.clusterIP}' > "$tmp/host"
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj '/CN=dispatch' \
  -addext "subjectAltName=IP:$(cat "$tmp/host")" \
  -keyout "$tmp/tls.key" -out "$tmp/tls.crt"
openssl rand -hex 32 > "$tmp/token"
sed 's/\r$//' run-case.sh > "$tmp/run-case.sh"
{
  echo '#cloud-config'
  echo 'write_files:'
  for file in host token tls.crt run-case.sh worker.py; do
    src="$tmp/$file"
    if [[ "$file" == worker.py ]]; then src=worker.py; fi
    echo "  - path: /opt/autoqa/$file"
    echo "    permissions: '0600'"
    echo '    encoding: b64'
    echo "    content: $(base64 < "$src" | tr -d '\r\n')"
  done
  echo 'runcmd:'
  echo '  - [systemd-run, --unit=autoqa, --property=Restart=always, /usr/bin/python3, /opt/autoqa/worker.py]'
} > "$tmp/userdata"
k create secret generic dispatch-tls --from-file="$tmp/tls.key" --from-file="$tmp/tls.crt" \
  --from-file="$tmp/token" --dry-run=client -o yaml | k apply -f -
k create secret generic autoqa-init --from-file="$tmp/userdata" --dry-run=client -o yaml | k apply -f -
k create configmap suite --from-file=dispatch.py --from-file="$tmp/cases.txt" \
  --dry-run=client -o yaml | k apply -f -
k apply -f workers.yaml
k get vmirs,hpa,cronjobs,pvc
echo "Nightly trigger suspended. Run a manual Job first."
