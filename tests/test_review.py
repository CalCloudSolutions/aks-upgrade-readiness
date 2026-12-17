import json
import unittest
from pathlib import Path

from review import review, surge_nodes

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "examples" / f"{name}.json").read_text())


class ReviewTests(unittest.TestCase):
    def test_positive_case(self):
        result = review(read("rehearse"))
        self.assertEqual(result["decision"], "REHEARSE")
        self.assertEqual(result["healthyAfterOneEviction"], 2)

    def test_degraded(self):
        result = review(read("hold"))
        self.assertEqual(result["decision"], "HOLD")
        self.assertEqual(result["healthyAfterOneEviction"], 1)
        self.assertEqual(len(result["actions"]), 4)

    def test_round_up(self):
        for n, setting, expected in [(4, "33%", 2), (4, "25%", 1), (7, "1%", 1),
                                     (2, "100%", 2), (4, 1, 1), (4, "2", 2)]:
            self.assertEqual(surge_nodes(n, setting), expected)

    def test_cap_at_pool_size(self):
        self.assertEqual(surge_nodes(4, 6), 4)
        self.assertEqual(surge_nodes(4, "8"), 4)

    def test_unsupported_inputs(self):
        for value in [None, 0, -2, True, "0%", "101%", "25.5%", 1.1]:
            with self.assertRaises(ValueError):
                surge_nodes(4, value)

    def test_each_control_matters(self):
        baseline = read("rehearse")
        for key, value in baseline.items():
            if value is True:
                for state in [None, False]:
                    with self.subTest(key=key, state=state):
                        self.assertEqual(review({**baseline, key: state})["decision"], "HOLD")

    def test_independent_stops(self):
        for change in [dict(serviceFloor=3), dict(currentHealthy=2), dict(expectedPods=4),
                       dict(disruptionsAllowed=0), dict(disruptionsAllowed=2),
                       dict(desiredHealthy=1), dict(desiredHealthy=3),
                       dict(eligibleSpareNodes=0), dict(nodeCount=3)]:
            with self.subTest(change=change):
                self.assertEqual(review({**read("rehearse"), **change})["decision"], "HOLD")

    def test_invalid_data_never_passes(self):
        for change in [dict(ready=True), dict(addressSpaceVerified="false"),
                       dict(desired=0), dict(ready=4), dict(ready=-1), dict(extra=3)]:
            with self.assertRaises(ValueError):
                review({**read("rehearse"), **change})
        with self.assertRaises(ValueError):
            review({})


if __name__ == "__main__":
    unittest.main()
