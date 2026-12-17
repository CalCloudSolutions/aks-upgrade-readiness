# Decision 001 - Reserve room for a replacement before maintenance

**Status** - Proposed for the fictional catalogue service. The service owner requires two ready replicas during planned maintenance. A separate load test must establish whether those two can handle traffic.

## Why four workers?

With three replicas on three hosts, hard anti-affinity keeps a single worker failure from removing two copies. Once one worker is cordoned, the two remaining hosts already have a replica. A new pod needs a fourth eligible host to restore redundancy.

| Option | Benefit | Failure mode or cost |
| --- | --- | --- |
| Three workers, wait for AKS surge | Less idle capacity between changes | Provisioning can stall on quota, IPs, policy or regional capacity |
| Four eligible workers at rehearsal time | Demonstrable room for the replacement before maintenance | Additional compute and scheduling headroom must be funded |
| Permit replicas to share a worker | More placement flexibility | One host loss could violate the service floor |

Choose four eligible workers for this exercise. Capacity can serve other workloads outside the window if the platform team can demonstrate that the required room is available when needed. The planned AKS surge is additional. Four workers with 25% surge imply room for one more temporary node. Estimate incremental node cost using the actual VM rate and time provisioned, including soak time.

## Failure domains

The [AKS overlay](../k8s/aks/placement.yaml) selects a fictional Linux user pool named **apps**. The application requires separate hosts and prefers a balanced zone spread. The zone preference allows recovery when only one suitable host exists. It cannot guarantee zone survival. For a strict zone requirement, model eligible zones, capacity, storage topology and behaviour during a full zone failure before changing the scheduler constraint.

A [PodDisruptionBudget](../k8s/base/budget.yaml) governs voluntary evictions that use the eviction API. It does not prevent a node failure. The Deployment's rolling update settings control application releases. The AKS node pool's surge setting controls temporary VM capacity. A value of one has a different meaning in each layer.

## Azure operating model

- **Platform** - Use a separate system pool for cluster services. Validate user pool labels, taints, resource requests, maximum pods, image pull access and IP availability. This example assumes a managed pool with a positive surge setting. Assess node auto-provisioning or different upgrade modes separately.
- **Network** - Use an internal service and a policy-capable network provider. The sample accepts the designated same-namespace client label on TCP 8080 and declares no application egress. Restrict who can create or relabel pods. A label is not an authentication mechanism. Verify allowed and denied flows in the target environment.
- **Identity** - The demo has no Azure dependency and needs no API token. For an Azure dependency, design an explicit Microsoft Entra Workload ID binding to a dedicated service account, grant only the required resource permissions and retest network paths. Use managed image pull identity and an approved immutable image digest in a real cluster.
- **Operations** - Observe ready endpoints, request error rate, latency, scheduling failures, throttling and remaining disruption allowance. Establish a baseline, an escalation path and an owner for each alert before a rehearsal.
- **Persistent data** - Before using this pattern with state, prove volume attachment in the replacement zone, data consistency, restore time and loss tolerance. The stateless lab does not cover those tests.

## Revisit the decision

Reassess when scaling becomes dynamic, another workload shares the budget, a dependency becomes stateful or the service owner changes the minimum capacity. Capture the service owner's evidence in a private change record.

[AKS baseline architecture](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/containers/aks/baseline-aks) · [AKS node labels](https://learn.microsoft.com/en-us/azure/aks/use-labels) · [Workload identity](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview) · [Kubernetes disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
