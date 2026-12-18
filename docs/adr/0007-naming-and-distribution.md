# ADR-0007: Distribution name and the "OrgX" naming risk

- Status: Accepted for now (owner decision 2026-12-18): keep OrgX; revisit before the first public release
- Context: PyPI `orgx` belongs to an unrelated project ("Python client for the OrgX v1
  API", homepage useorgx.com, import package `orgx_client`). There is therefore an
  existing product called OrgX.
- Options:
  1. Keep the OrgX name; distribute as `orgx-intelligence`; import as `orgx`. No import
     clash today; brand confusion and possible trademark exposure remain.
  2. Rename before the first public release (cheap now, expensive later).
- Recommendation: decide before 0.2.0 is published. Until then, keep option 1 so work is
  not blocked. A trademark search is outside this project's competence.
