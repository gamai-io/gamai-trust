"""The public API must behave the same whether it runs the dependency or the vendored fallback."""
from __future__ import annotations

import unittest

from gamai_trust import core

CLAIMS = [
    {"text": "invoice total", "predicate": "eq_num", "expected": 1170.0, "observed": "1.170,00"},
    {"text": "probe", "predicate": "rc_zero", "expected": 0, "observed": 2},
]


class Parity(unittest.TestCase):
    def test_the_package_prefers_the_dependency(self):
        import importlib.util
        if importlib.util.find_spec("proofgate_runtime") is None:
            self.skipTest("proofgate-runtime is not installed here; the fallback is active")
        self.assertEqual(core.PROOFGATE_SOURCE, "proofgate-runtime")

    def test_check_returns_the_same_verdict_as_the_vendored_copy(self):
        try:
            from gamai_trust.core import _load
            vendored = _load("vendor_proofgate_check", "proofgate/proofgate.py")
        except (FileNotFoundError, ImportError):
            self.skipTest("no vendored copy in this checkout")
        ours = core.proofgate.check(CLAIMS)
        theirs = vendored.check(CLAIMS)
        self.assertEqual(ours["ok"], theirs["ok"])
        self.assertEqual(ours["counts"], theirs["counts"])

    def test_a_report_from_the_dependency_verifies(self):
        report = core.proofgate.check(CLAIMS)
        self.assertTrue(core.proofgate.verify(report)["ok"])


if __name__ == "__main__":
    unittest.main()
