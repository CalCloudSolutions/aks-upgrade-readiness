# AKS upgrade readiness

**Can you take a worker out of service and keep the application available?** This Kubernetes lab pairs a pre-maintenance review for Azure Kubernetes Service (AKS) with a repeatable node drain on a disposable cluster.

[![Upgrade rehearsal](https://github.com/CalCloudSolutions/aks-upgrade-readiness/actions/workflows/rehearsal.yml/badge.svg)](https://github.com/CalCloudSolutions/aks-upgrade-readiness/actions/workflows/rehearsal.yml)

![Three replicas run on four workers. During a drain two remain ready while the spare takes the replacement.](docs/drain.svg)

[Read the architecture decision](docs/decision.md) · [Use the AKS runbook](docs/runbook.md) · [Inspect the test](tests/rehearse.sh)

## Try the decision in 60 seconds

From the repository root, use Python 3.10 or newer. The review uses local JSON and the standard library. It makes no network calls and needs no credentials.

```sh
python review.py examples/rehearse.json
python review.py examples/hold.json
```

| Example | What would happen after one healthy eviction? | Decision |
| --- | --- | --- |
| [Three ready replicas](examples/rehearse.json) | Two remain. The budget permits one disruption and an eligible worker is available. | **REHEARSE** |
| [Two ready replicas](examples/hold.json) | One would remain. The budget permits zero disruptions and IP capacity is unconfirmed. | **HOLD** |

The second command intentionally exits with code 1 and lists corrective actions. Add `--json` for machine-readable output. Exit 0 permits a rehearsal only. Exit 2 indicates invalid input or arguments.

## What the lab proves

The [GitHub workflow](.github/workflows/rehearsal.yml) builds a small [Go service](demo/server.go) and creates a disposable Kubernetes cluster using [kind](https://kind.sigs.k8s.io/).

1. Apply the [AKS placement overlay](k8s/aks/placement.yaml) to four Linux workers with simulated pool and zone labels. Verify that three replicas occupy different hosts.
2. In the disposable lab, require three healthy pods and confirm that the Kubernetes eviction API refuses a dry-run eviction.
3. Restore the original [budget](k8s/base/budget.yaml) of two and drain one occupied worker. Verify that a new pod replaces the original and three ready pods occupy the other three hosts.

The workflow exercises Kubernetes eviction and scheduling. It does not perform an Azure upgrade, validate Azure quota, prove network policy enforcement or measure uninterrupted traffic. The illustration shows the expected sequence. Production acceptance also needs a request-level test.

## How I would use this in a change review

- **Service owner** - Agree the minimum service level and show that two replicas can carry peak demand. If that is unknown, stop.
- **Platform engineer** - Verify the [evidence fields](docs/runbook.md), spare capacity, surge limits and every workload on the target node.
- **Security lead** - Review the non-root container, disabled token mount, internal service and [traffic policy](k8s/base/network.yaml). Validate those controls with the actual network provider.
- **Change owner** - Record an explicit stop condition, a timed recovery exercise and who can halt the rollout.

## Scope

This fictional, stateless example covers a single Deployment on a single AKS user pool. It assumes one healthy replica on the target node and a fixed replica count. A stateful service, overlapping budgets or simultaneous drains need a separate plan.

The demo image is built locally for the test and uses `imagePullPolicy: Never`. The manifests are intentionally lab-only. No registry upload, Azure resources or customer data are involved.

Run the offline suite with `python -m unittest discover -s tests -v`. Inspect the [workflow results](https://github.com/CalCloudSolutions/aks-upgrade-readiness/actions) for the cluster test.

[Cal Pretorius](https://github.com/CalCloudSolutions) · Principal Cloud Solutions Architect · [Kubernetes approach](https://calcloudsolutions.com/Projects.html#kubernetes) · [Discuss a platform review](https://calcloudsolutions.com/Contact.html)
