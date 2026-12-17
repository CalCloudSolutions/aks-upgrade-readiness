# AKS maintenance review

**Scope** - One stateless Deployment, one matching PodDisruptionBudget (PDB), one Linux user pool and one candidate worker. The offline tool evaluates a manually prepared snapshot. No credentials are needed to run it. For a proposed real change, every other workload on the node requires its own review.

## 1. Agree the service test

Record the service owner, acceptable response time, request error threshold, maximum recovery time and the minimum healthy replica count. Agree who can halt the work. Establish a baseline using representative traffic. If the team cannot demonstrate the minimum capacity or service recovery, hold the maintenance decision.

## 2. Collect current evidence

The following optional PowerShell examples are **read-only**. Use an authorised Azure CLI session with read access to the cluster and node pool, plus an independently verified Kubernetes context with get/list access to the specified resources. Obtain target values from your approved service record. Keep identifiers and results private.

```powershell
$subscription = Read-Host 'Approved subscription ID'
$group = Read-Host 'Resource group'
$cluster = Read-Host 'AKS cluster name'
$pool = Read-Host 'User pool'
$context = Read-Host 'Approved kubectl context'
$namespace = Read-Host 'Workload namespace'
$deployment = Read-Host 'Deployment name'
$budget = Read-Host 'Disruption budget name'

az aks show --subscription $subscription --resource-group $group --name $cluster --query '{id:id,version:kubernetesVersion,api:fqdn,privateApi:privateFqdn,network:networkProfile.networkPlugin}'
az aks nodepool show --subscription $subscription --resource-group $group --cluster-name $cluster --name $pool --query '{size:count,mode:mode,version:orchestratorVersion,upgrade:upgradeSettings}'
kubectl config view --minify --context $context -o 'jsonpath={.clusters[0].cluster.server}'
```

Stop if any command fails or the API endpoint, context, identity, subscription or pool cannot be reconciled with the intended environment. Confirm the namespace, service and deployment independently. Do not change contexts to resolve a mismatch during the review.

```powershell
kubectl --context $context get nodes -l "kubernetes.azure.com/agentpool=$pool" -L topology.kubernetes.io/zone
kubectl --context $context -n $namespace get deployment $deployment -o 'custom-columns=GEN:.metadata.generation,SEEN:.status.observedGeneration,DESIRED:.spec.replicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
kubectl --context $context -n $namespace get pdb $budget -o 'custom-columns=GEN:.metadata.generation,SEEN:.status.observedGeneration,EXPECTED:.status.expectedPods,HEALTHY:.status.currentHealthy,MIN:.status.desiredHealthy,ALLOWED:.status.disruptionsAllowed'
kubectl --context $context -n $namespace get pdb -o 'custom-columns=NAME:.metadata.name,SELECTOR:.spec.selector'
kubectl --context $context -n $namespace get pods -o wide --show-labels
```

These are partial evidence queries. Also review compatibility and deprecated APIs, other namespaces, quota, subnet capacity, scheduled work, add-ons, storage and target version support through the owners of those controls. Stop on incomplete scope.

## 3. Prepare a private snapshot

Copy [the fictional template](../examples/rehearse.json) outside the checkout. Replace **every** value. Do not reuse example approvals. Set unverified Boolean fields to `null`. Missing numerical data is grounds to stop.

| Fields | Evidence |
| --- | --- |
| nodeCount, maxSurge | Stable pool count before surge, configured positive node count or whole percentage. This model assumes the full pool is upgraded. |
| desired, ready, serviceFloor | Deployment replicas and current ready count, plus the service owner's tested minimum |
| expectedPods, currentHealthy, desiredHealthy, disruptionsAllowed | Use the four values from the same PDB status. Never infer allowance from desired replicas alone. |
| eligibleSpareNodes | Existing schedulable workers with room for one copy each, excluding occupied hosts. Check affinity, taints, storage, pod slots and requests. |
| observationsCurrent | Controllers have observed the current generations. No active rollout, stale data, outstanding disruption, competing operation or autoscaling change. |
| singleBudgetMatches, oneReplicaPerHost | Verify selector coverage, distinct hosts and exactly one healthy application pod on the candidate. |
| surgeQuotaVerified, addressSpaceVerified | Confirm region and VM family quota, capacity, subnet and CNI-specific address requirements for the temporary nodes. |
| recoveryRehearsed | Service recovery and escalation have already been exercised with the service owner. |

Run `python review.py PATH_TO_PRIVATE_SNAPSHOT --json`. A failed check blocks this rehearsal. The model requires an existing spare even when AKS is configured to surge. This is a conservative service policy for the example. Other services may have different requirements.

## 4. Rehearse and make a decision

Use a separate, approved non-production environment for representative load and dependency testing. The GitHub workflow is confined to a disposable kind cluster. It must never target an existing cluster.

| Checkpoint | Stop condition | Response |
| --- | --- | --- |
| Before the first eviction | Service already degraded, budget blocks, unsupported version path or capacity unproven | Pause the change and resolve the evidence gap with its owner |
| During replacement | Failed scheduling, unavailable endpoints, request errors or latency above the agreed limit | Pause further changes, preserve events and restore the last known healthy workload configuration where appropriate |
| After replacement | Readiness, available replicas, user journeys or disruption allowance fail to recover by the agreed time | Escalate to platform and application owners. Use the tested recovery route before proceeding. |

Do not bypass the PDB or assume a Kubernetes version downgrade is available. Plan a supported forward fix or traffic cutover to a tested alternate environment. Record the observations, exception owner, go or hold decision and next review time privately.

[AKS upgrade options](https://learn.microsoft.com/en-us/azure/aks/upgrade-options) · [Surge sizing](https://learn.microsoft.com/en-us/azure/aks/upgrade-aks-node-pools-rolling) · [Kubernetes disruption budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/)
