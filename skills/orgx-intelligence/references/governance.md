# Governance

`orgx.governance.classify_risk_tier(RiskFactors(...))` returns a tier with reasons:

| Factor | Tier raised to |
|---|---|
| Financial exposure >= 10k / >= 250k (defaults) | medium / high |
| Costly to reverse / irreversible | medium / high |
| External side effects | medium |
| Regulated domain, affects individuals' rights | high |
| Affects safety | critical |

Default approvals: decision owner (all tiers), + risk officer (high), + executive sponsor
(critical); each planned side effect needs the system owner. Organisations should replace
these defaults. There is no tier without human approval.

Only humans approve. An agent may draft a recommendation; it may not record an approval,
and it may not run a side-effecting action unless `authorise_execution` passes.
