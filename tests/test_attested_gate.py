"""When a key is configured, an unattested claim must not be confirmed.

Without the gate, `verify_claims` confirms whatever "observed" value the caller typed in - the false success
this package exists to catch. The gate is off by default, so this file also pins that default.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import unittest

import gamai_trust

CLAIM = {"predicate": "eq_num", "expected": 4, "observed": 4}
KEY = "test-evidence-key"


def attest(claims, key=KEY, source="executor"):
    out = []
    for claim in claims:
        signed = dict(claim, source=source)
        body = json.dumps({k: v for k, v in signed.items() if k != "attestation"},
                          ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
        sig = hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()
        out.append(dict(signed, attestation={"alg": "HMAC-SHA256", "value": sig}))
    return out


class AttestedGate(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.get(k) for k in
                      ("GAMA_TRUST_EVIDENCE_KEY", "GAMA_TRUST_EVIDENCE_SOURCE")}

    def tearDown(self):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_without_a_key_the_gate_is_off(self):
        os.environ.pop("GAMA_TRUST_EVIDENCE_KEY", None)
        self.assertTrue(gamai_trust.verify_claims([dict(CLAIM)])["ok"])

    def test_a_valid_attestation_is_confirmed(self):
        os.environ["GAMA_TRUST_EVIDENCE_KEY"] = KEY
        os.environ["GAMA_TRUST_EVIDENCE_SOURCE"] = "executor"
        self.assertTrue(gamai_trust.verify_claims(attest([CLAIM]))["ok"])

    def test_a_forged_observed_value_is_refused(self):
        os.environ["GAMA_TRUST_EVIDENCE_KEY"] = KEY
        os.environ["GAMA_TRUST_EVIDENCE_SOURCE"] = "executor"
        forged = [dict(attest([CLAIM])[0], observed=999)]
        report = gamai_trust.verify_claims(forged)
        self.assertFalse(report["ok"])
        self.assertIn("attestation", report["reason"])

    def test_an_unattested_claim_is_refused(self):
        os.environ["GAMA_TRUST_EVIDENCE_KEY"] = KEY
        self.assertFalse(gamai_trust.verify_claims([dict(CLAIM, source="executor")])["ok"])

    def test_a_different_key_does_not_verify(self):
        os.environ["GAMA_TRUST_EVIDENCE_KEY"] = KEY
        self.assertFalse(gamai_trust.verify_claims(attest([CLAIM], key="other"))["ok"])

    def test_a_claim_from_another_source_is_refused(self):
        os.environ["GAMA_TRUST_EVIDENCE_KEY"] = KEY
        os.environ["GAMA_TRUST_EVIDENCE_SOURCE"] = "executor"
        self.assertFalse(gamai_trust.verify_claims(attest([CLAIM], source="sor"))["ok"])


if __name__ == "__main__":
    unittest.main()
