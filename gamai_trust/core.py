"""Public Python API for the three trust components.

The component scripts stay where they are (proofgate/, agent-immunity/,
crossnode-bench/) so that ``./repro.sh`` keeps working. This module loads them
by path, which is enough for a checkout or ``pip install -e .``.

Set GAMAI_TRUST_ROOT if the components live somewhere else.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("GAMAI_TRUST_ROOT", Path(__file__).resolve().parent.parent))
_STORE = None


def _load(name: str, relative: str):
    candidates = [
        ROOT / relative,
        Path(__file__).resolve().parent / "_components" / Path(relative).name,
    ]
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        raise FileNotFoundError(
            "cannot find %s; run from the repo or set GAMAI_TRUST_ROOT" % relative
        )
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# The canonical implementation lives in `proofgate-runtime`; this package used to vendor a copy of it, and
# the two had already drifted by one line (audit, 2026-11-29). Prefer the published package, and keep the
# vendored file only as a fallback for a bare checkout.
try:
    from proofgate_runtime import claims as proofgate  # type: ignore[no-redef]
    PROOFGATE_SOURCE = "proofgate-runtime"
except ImportError:  # pragma: no cover - a checkout without the dependency
    proofgate = _load("gamai_proofgate", "proofgate/proofgate.py")
    PROOFGATE_SOURCE = "vendored (deprecated; pip install proofgate-runtime)"
immunity = _load("gamai_immunity", "agent-immunity/immunity.py")
crossnode = _load("gamai_crossnode", "crossnode-bench/crossnode.py")


def trust_store():
    """Process-wide antibody store (SQLite). Override with GAMAI_TRUST_DB."""
    global _STORE
    if _STORE is None:
        path = os.environ.get("GAMAI_TRUST_DB") or str(
            Path.home() / ".gamai" / "trust.db"
        )
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        _STORE = immunity.Store(path)
    return _STORE


def _claim_body(claim: dict) -> str:
    import json
    body = {k: v for k, v in claim.items() if k != "attestation"}
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      default=str)


def verify_claims(claims: list[dict], reported_hash: str | None = None) -> dict:
    """Evaluate claims and return an evidence-bound proofgate report.

    ATTESTED_GATE_V1 (2026-12-03): when `GAMA_TRUST_EVIDENCE_KEY` is configured, a claim is only evaluated if it
    carries a valid HMAC-SHA256 attestation from the configured source. Without it, `check` would happily
    confirm a claim whose "observed" value the caller simply typed in - the exact false success this package
    exists to prevent. The gate is off by default so an existing integration does not change behaviour
    silently; the deployment that cares turns it on.
    """
    key = os.environ.get("GAMA_TRUST_EVIDENCE_KEY", "")
    if not key:
        return proofgate.check(claims or [], reported_hash=reported_hash)
    import hashlib
    import hmac

    source = os.environ.get("GAMA_TRUST_EVIDENCE_SOURCE", "executor")
    secret = key.encode("utf-8")
    for claim in claims or []:
        if not isinstance(claim, dict):
            return {"ok": False, "status": "unverified", "reason": "claim is not an object",
                    "claims": [], "counts": {"confirmed": 0, "refuted": 0, "unverified": 0}}
        if claim.get("source") not in (None, source):
            return {"ok": False, "status": "unverified",
                    "reason": "claim source not trusted/mismatched: %s" % claim.get("source"),
                    "claims": [], "counts": {"confirmed": 0, "refuted": 0, "unverified": 0}}
        value = (claim.get("attestation") or {}).get("value")
        expected = hmac.new(secret, _claim_body(claim).encode("utf-8"), hashlib.sha256).hexdigest()
        if not value or not hmac.compare_digest(str(value), expected):
            return {"ok": False, "status": "unverified",
                    "reason": "claim attestation missing or invalid",
                    "claims": [], "counts": {"confirmed": 0, "refuted": 0, "unverified": 0}}
    return proofgate.check(claims or [], reported_hash=reported_hash)


def verify_report(report: dict) -> dict:
    """Recompute the SHA-256 of a previously emitted report."""
    return proofgate.verify(report or {})


def check_injection(text: str, tool: str | None = None) -> dict:
    """Return allow/block plus class, risk and normalized hash."""
    return trust_store().shield_check(text, tool=tool)


def add_antibody(text: str, attack_class: str, reason: str = "mcp",
                 severity: str = "high") -> dict:
    """Turn a blocked sample into a durable antibody signature."""
    return trust_store().antibody_add(reason, attack_class, text, severity)


def immunity_stats() -> dict:
    return trust_store().stats()


def demo() -> dict[str, Any]:
    """Run all three components. Safe to call from a tool or a test."""
    out: dict[str, Any] = {}
    try:
        out["proofgate"] = proofgate.demo()
    except Exception as exc:  # pragma: no cover - defensive
        out["proofgate"] = {"ok": False, "error": str(exc)}

    try:
        tmp = tempfile.mkdtemp(prefix="gamai-trust-")
        store = immunity.Store(os.path.join(tmp, "immunity.db"))
        out["immunity"] = immunity.selftest(store=store)
    except Exception as exc:  # pragma: no cover
        out["immunity"] = {"ok": False, "error": str(exc)}

    try:
        out["crossnode"] = crossnode.run_suite(
            crossnode.demo_nodes(), runs=1,
            outdir=tempfile.mkdtemp(prefix="gamai-crossnode-"),
        )
    except Exception as exc:  # pragma: no cover - platform dependent
        out["crossnode"] = {"ok": False, "error": str(exc)}
    return out


__all__ = [
    "ROOT", "proofgate", "immunity", "crossnode",
    "verify_claims", "verify_report", "check_injection",
    "add_antibody", "immunity_stats", "demo", "trust_store",
]
