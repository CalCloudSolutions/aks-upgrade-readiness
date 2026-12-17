"""Offline review of one planned AKS user-pool drain. Python 3.10+, no SDK."""
import argparse
import json
import re
from pathlib import Path


def surge_nodes(count, setting):
    """AKS rounds a positive surge percentage up to a whole node."""
    if type(count) is not int or count < 1:
        raise ValueError("nodeCount must be a positive integer")
    if type(setting) is int and setting > 0:
        return min(count, setting)
    if isinstance(setting, str):
        if re.fullmatch(r"[1-9][0-9]*", setting):
            return min(count, int(setting))
        if re.fullmatch(r"(?:[1-9][0-9]?|100)%", setting):
            return (count * int(setting[:-1]) + 99) // 100
    raise ValueError("Use a positive node count or 1%-100% for maxSurge")


def review(data):
    """Bounded model for one Deployment, one PDB and one healthy pod on a target node."""
    if not isinstance(data, dict):
        raise ValueError("Expected an evidence object")
    counts = ("nodeCount", "desired", "ready", "serviceFloor", "eligibleSpareNodes",
              "expectedPods", "currentHealthy", "desiredHealthy", "disruptionsAllowed")
    checks = {
        "observationsCurrent": "Refresh the Deployment and PDB status. Check observed generations and pending changes.",
        "singleBudgetMatches": "Check selectors and confirm that one budget covers precisely this workload.",
        "oneReplicaPerHost": "Confirm one healthy replica on the target and separate hosts for the others.",
        "surgeQuotaVerified": "Check regional and VM family vCPU headroom for all planned surge nodes.",
        "addressSpaceVerified": "Validate subnet and pod address headroom for the selected network model.",
        "recoveryRehearsed": "Rehearse service recovery with the application owner and agree stop criteria.",
    }
    if set(data) != set(counts) | set(checks) | {"maxSurge"}:
        raise ValueError("Unexpected or missing fields. Compare with examples/rehearse.json")
    for key in counts:
        if type(data[key]) is not int or data[key] < 0:
            raise ValueError(f"{key} must be a non-negative integer")
    for key in checks:
        if data[key] is not None and type(data[key]) is not bool:
            raise ValueError(f"{key} must be true, false or null")
    surge = surge_nodes(data["nodeCount"], data["maxSurge"])
    if not 1 <= data["serviceFloor"] <= data["desired"] or data["ready"] > data["desired"]:
        raise ValueError("Use a steady replica target and a positive service floor within that target")
    if data["eligibleSpareNodes"] > data["nodeCount"]:
        raise ValueError("Spare nodes must be part of the current pool")
    reasons = [message for key, message in checks.items() if data[key] is not True]
    if data["expectedPods"] != data["desired"] or data["currentHealthy"] != data["ready"]:
        reasons.append("Reconcile controller and budget status before interpreting disruption allowance.")
    if data["ready"] != data["desired"]:
        reasons.append("Restore all desired replicas before starting maintenance.")
    if data["ready"] - 1 < data["serviceFloor"]:
        reasons.append("Evicting one healthy pod would breach the service floor. Restore or add capacity.")
    if data["desiredHealthy"] < data["serviceFloor"]:
        reasons.append("The budget permits fewer healthy pods than the service owner accepts.")
    room = data["currentHealthy"] - data["desiredHealthy"]
    if data["disruptionsAllowed"] < 1 or room < 1:
        reasons.append("No healthy eviction margin. Check PDB status and pending evictions before retrying.")
    if data["disruptionsAllowed"] > max(0, room):
        reasons.append("The reported allowance exceeds the observed health margin. Refresh the snapshot.")
    if data["eligibleSpareNodes"] < 1:
        reasons.append("Prove an eligible replacement host exists. Planned surge is not running capacity.")
    if data["desired"] + data["eligibleSpareNodes"] > data["nodeCount"]:
        reasons.append("This pool cannot fit the target and spare count on distinct hosts.")
    return {
        "decision": "HOLD" if reasons else "REHEARSE",
        "surgeNodes": surge,
        "healthyAfterOneEviction": max(0, data["ready"] - 1),
        "serviceFloor": data["serviceFloor"],
        "actions": reasons or ["Run a single-node rehearsal in isolation. Verify request success and replacement readiness."],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        result = review(json.loads(args.snapshot.read_text(encoding="utf-8-sig")))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"CAL CLOUD | AKS upgrade readiness | {result['decision']}")
        print(f"Planned surge: {result['surgeNodes']} node(s)")
        print(f"Healthy after one eviction: {result['healthyAfterOneEviction']} | Floor: {result['serviceFloor']}")
        for action in result["actions"]:
            print(f"- {action}")
    return 1 if result["decision"] == "HOLD" else 0


if __name__ == "__main__":
    raise SystemExit(main())
