#!/usr/bin/env bash
# CI only. Refuse the caller's kubeconfig and work against a fresh disposable kind cluster.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_OS:-}" == Linux ]] || exit 2
temp=$(mktemp -d)
export KUBECONFIG="$temp/kubeconfig"
cluster="calcloud-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
kind create cluster --name "$cluster" --kubeconfig "$KUBECONFIG" --config tests/kind.yaml \
  --image kindest/node:v1.35.8@sha256:07b2536e30b803ed61d1677a79df6115f798ce64c80f9e22f6ed45afd09323c0 --wait 150s
trap 'kind delete cluster --name "$cluster"' EXIT
[[ $(kubectl config current-context) == "kind-$cluster" ]]
k() { kubectl --kubeconfig "$KUBECONFIG" --context "kind-$cluster" "$@"; }
app() { k -n upgrade-lab "$@"; }

# Simulate AKS pool labels and zones on workers only. No cloud credentials.
for suffix in '' 2 3 4; do
  case "$suffix" in
    ''|4) zone=a ;;
    2) zone=b ;;
    3) zone=c ;;
  esac
  k label node "$cluster-worker$suffix" kubernetes.azure.com/agentpool=apps topology.kubernetes.io/zone=lab-$zone
done
kind load docker-image calcloud/catalogue:lab --name "$cluster"
k apply -f k8s/base/namespace.yaml
k apply --dry-run=server -k k8s/base
k apply -k k8s/aks
app rollout status deployment/catalogue --timeout=180s
app wait --for=jsonpath='{.status.disruptionsAllowed}'=1 pdb/catalogue --timeout=90s
app get pods -o wide
pod=$(app get pods -l app=catalogue -o jsonpath='{.items[0].metadata.name}')
node=$(app get pod "$pod" -o jsonpath='{.spec.nodeName}')
[[ "$node" == "$cluster-worker"* ]]
hosts=$(app get pods -l app=catalogue -o 'custom-columns=NODE:.spec.nodeName' --no-headers | sort -u | wc -l)
[[ "$hosts" -eq 3 ]]

# Negative control. Three required healthy replicas should block any healthy eviction.
app patch pdb catalogue --type=merge -p '{"spec":{"minAvailable":3}}'
app wait --for=jsonpath='{.status.desiredHealthy}'=3 pdb/catalogue --timeout=60s
app wait --for=jsonpath='{.status.disruptionsAllowed}'=0 pdb/catalogue --timeout=60s
if printf '{"apiVersion":"policy/v1","kind":"Eviction","metadata":{"name":"%s","namespace":"upgrade-lab"}}' "$pod" |
   k create --raw "/api/v1/namespaces/upgrade-lab/pods/$pod/eviction?dryRun=All" -f - >"$temp/eviction" 2>&1; then
  echo "Expected eviction refusal" >&2
  exit 1
fi
cat "$temp/eviction"
grep -qi 'disruption budget' "$temp/eviction"
app patch pdb catalogue --type=merge -p '{"spec":{"minAvailable":2}}'
app wait --for=jsonpath='{.status.disruptionsAllowed}'=1 pdb/catalogue --timeout=60s

# Positive control. Drain a worker, respecting the PDB, then check actual replacement.
k drain "$node" --ignore-daemonsets --timeout=150s
app wait --for=delete "pod/$pod" --timeout=60s
app wait --for=jsonpath='{.status.availableReplicas}'=3 deployment/catalogue --timeout=180s
app wait --for=jsonpath='{.status.disruptionsAllowed}'=1 pdb/catalogue --timeout=60s
app get pods -l app=catalogue -o json > "$temp/after.json"
python3 - "$temp/after.json" "$node" "$pod" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    pods = json.load(f)["items"]
hosts = {p["spec"]["nodeName"] for p in pods}
assert len(pods) == len(hosts) == 3 and sys.argv[2] not in hosts
assert all(p["metadata"]["name"] != sys.argv[3] for p in pods)
assert all(any(c["type"] == "Ready" and c["status"] == "True"
               for c in p["status"]["conditions"]) for p in pods)
print("PASS: 3 ready pods on 3 distinct remaining workers")
PY
app get pods -o wide
app get pdb
app get endpointslices -l kubernetes.io/service-name=catalogue
k uncordon "$node"
