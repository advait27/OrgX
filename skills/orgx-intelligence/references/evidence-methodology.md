# Evidence methodology

Each piece of evidence gets: id, kind (dataset, query_result, document, system_record,
interview, expert_judgement, literature, computation), source (system, locator, version,
retrieval time), SHA-256 of content where available, observed period, process version and
observation version, derivation parents, sensitivity, synthetic flag, limitations.

Rules:
- Registration is not verification. "Verified" means a named check passed (hash match,
  recomputation). It never means the source is true.
- Claims are *fact* or *interpretation*; each lists supporting and contradicting evidence.
- A score with basis `evidence` must cite evidence; `computed` must cite an analysis.
- Evidence about a different process version does not support a claim about the current
  one (process-version-aware evidence).
- Store references and hashes, not copies of confidential data.

Run `python scripts/evidence_check.py decision.json` for the structural report.
