# Changelog

## 0.4.2 — 2026-12-01 (documentation)

- The README's crossnode paragraph now names the artefacts (`crossnode-bench` `dataset/`, DOI 10.5281/zenodo.24679596),
  so the measured number on the page has a source. Documentation only.

## 0.4.1 — 2026-11-29

- Documentation only: the README announced `ProofGate Runtime v0.1` while the dependency is `>=0.3.1` and the
  published core is 0.3.3. The header now says v0.3. No code change.

## 0.4.0 — 2026-11-29

- **The vendored proofgate is now the fallback, not the source.** `gamai_trust` imports
  `proofgate_runtime.claims` (declared in `dependencies = ["proofgate-runtime>=0.3.1"]`); the copy in
  `_components/` is used only in a checkout without the dependency, and `core.PROOFGATE_SOURCE` says which is
  active. The two copies had already diverged by one line (`return 0` vs `return 0 if result["ok"] else 1`),
  which is the drift the audit found.
- A parity test checks that the dependency and the vendored copy return the same verdict on the same claims,
  and that a report from the dependency verifies.