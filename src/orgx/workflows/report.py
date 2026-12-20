"""Render a decision object as a Markdown decision record.

Every analytical statement is labelled ``[COMPUTED]`` (deterministic code ran),
``[PROPOSED]`` (specified, not run), or carries its score basis (``evidence``,
``expert_judgement``, ``assumed``) so readers can see what was actually calculated.
"""

from __future__ import annotations

from orgx.domain.decision import DecisionObject, ExecutionMode
from orgx.evidence.sufficiency import assess_sufficiency
from orgx.governance.capability import check_capabilities


def _esc(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _num(value: float | None) -> str:
    return "_not measured_" if value is None else f"{value:g}"


def render_markdown(d: DecisionObject) -> str:
    """Return a Markdown decision record for ``d``."""
    out: list[str] = []
    w = out.append
    w(f"# Decision record: {_esc(d.problem.decision_question)}")
    w("")
    w(f"- Decision id: `{d.decision_id}` (revision {d.revision}, schema {d.schema_version})")
    w(f"- Status: **{d.status.value}**")
    w(f"- Translation: {d.translation.value.replace('_', ' ')}")
    w(f"- Organisation: {_esc(d.organisation.name)}")
    w(f"- Decision owner: {_esc(d.problem.decision_owner) or '_not named_'}")
    w(f"- Risk tier: {d.risk_tier.value if d.risk_tier else '_not classified_'}")
    synthetic = any(e.synthetic for e in d.evidence)
    if synthetic:
        w("")
        w(
            "> **Synthetic data.** Some evidence is synthetic. Nothing here describes a real "
            "organisation or supports real-world conclusions."
        )
    w("")
    w("## 1. Problem")
    w(_esc(d.problem.statement))
    w("")
    w("## 2. Objectives and constraints")
    for o in d.objectives:
        if o.kpi:
            m = f" - KPI {o.kpi.name} ({o.kpi.unit}, {o.kpi.direction.value}); "
            m += f"baseline {_num(o.baseline)}, target {_num(o.target)}"
        else:
            m = " - _not measurable yet_"
        w(f"- **{o.objective_id}**: {_esc(o.statement)}{m}")
    for c in d.constraints:
        w(
            f"- Constraint **{c.constraint_id}** ({c.kind.value}, {c.category.value}): "
            f"{_esc(c.statement)}"
        )
    w("")
    w("## 3. Evidence")
    if not d.evidence:
        w("_No evidence registered._")
    for e in d.evidence:
        flags = ", ".join(
            f
            for f in (
                "synthetic" if e.synthetic else "",
                e.verification_status.value,
                f"process version {e.process_version}" if e.process_version else "",
            )
            if f
        )
        w(
            f"- `{e.evidence_id}` {_esc(e.title)} - {e.kind.value} from "
            f"{_esc(e.source.system)}:{_esc(e.source.locator)} ({flags})"
        )
    w("")
    w("### Claims")
    for cl in d.claims:
        cites = ", ".join(f"`{e}`" for e in cl.supporting_evidence_ids) or "_no evidence_"
        version = f"; process version {cl.process_version}" if cl.process_version else ""
        w(
            f"- `{cl.claim_id}` [{cl.kind.value}] {_esc(cl.statement)} "
            f"(supported by {cites}{version})"
        )
    if not d.claims:
        w("_None recorded._")
    w("")
    w("### Assumptions")
    for a in d.assumptions or ():
        conf = f" (confidence {a.confidence})" if a.confidence is not None else ""
        w(f"- `{a.assumption_id}` [{a.status.value}] {_esc(a.statement)}{conf}")
    if not d.assumptions:
        w("_None recorded._")
    w("")
    w("### Missing information")
    for g in d.information_gaps or ():
        w(f"- [{g.priority.value}] {_esc(g.description)}")
    if not d.information_gaps:
        w("_None recorded._")
    w("")
    w("### Evidence sufficiency (structural checks only)")
    report = assess_sufficiency(d)
    if report.computed_score_share is not None:
        w(
            f"- Share of option scores that are computed or evidence-based: "
            f"{report.computed_score_share:.0%}"
        )
    for f in report.findings:
        w(f"- [{f.severity.value}] `{f.subject_id}`: {_esc(f.message)}")
    if not report.findings:
        w("_No structural issues found._")
    w("")
    w("## 4. Method")
    if d.method:
        impl = "implemented in OrgX" if d.method.implemented_in_orgx else "catalogued only"
        w(f"Selected **{d.method.method_id}** ({impl}). Rationale: {_esc(d.method.rationale)}")
        if d.method.alternatives_considered:
            w(f"Alternatives considered: {', '.join(d.method.alternatives_considered)}")
    else:
        w("_No method selected._")
    w("")
    w("## 5. Options")
    crit = [c.criterion_id for c in d.criteria]
    if crit:
        w("| Option | " + " | ".join(crit) + " |")
        w("|---|" + "---|" * len(crit))
        for opt in d.options:
            cells = []
            by = {sc.criterion_id: sc for sc in opt.scores}
            for cid in crit:
                score = by.get(cid)
                cells.append(f"{score.value:g} ({score.basis.value})" if score else "_missing_")
            name = _esc(opt.title) + (" (excluded)" if opt.violates_constraint_ids else "")
            w(f"| {name} | " + " | ".join(cells) + " |")
    w("")
    w("## 6. Analyses")
    for an in d.analyses:
        tag = "[COMPUTED]" if an.mode is ExecutionMode.COMPUTED else "[PROPOSED]"
        w(f"- {tag} `{an.method_id}` - {_esc(an.summary)}")
        if an.mode is ExecutionMode.COMPUTED:
            w(f"  - implementation: {an.implementation}; inputs sha256 `{an.inputs_sha256}`")
        for lim in an.limitations:
            w(f"  - limitation: {_esc(lim)}")
    if not d.analyses:
        w("_No analyses._")
    w("")
    w("## 7. Recommendation (advice, not a decision)")
    for r in d.recommendations:
        w(
            f"- Recommend `{r.option_id}` - {_esc(r.rationale)} "
            f"(authored by {r.authored_by.kind.value} '{r.authored_by.role}')"
        )
        for cond in r.conditions:
            w(f"  - condition: {_esc(cond)}")
    if not d.recommendations:
        w("_No recommendation._")
    w("")
    w("## 8. Risks")
    for rk in d.risks:
        w(
            f"- `{rk.risk_id}` {_esc(rk.description)} (likelihood {rk.likelihood.value}, "
            f"impact {rk.impact.value}) - mitigation: {_esc(rk.mitigation) or '_none_'}"
        )
    if not d.risks:
        w("_None recorded._")
    w("")
    w("## 9. Required human approvals")
    for req in d.approval_requirements:
        got = any(
            a.requirement_id == req.requirement_id for a in d.granted_approvals_for(req.subject_id)
        )
        w(
            f"- [{'x' if got else ' '}] **{req.required_role}** for `{req.subject_id}` - "
            f"{_esc(req.reason)}"
        )
    if not d.approval_requirements:
        w("_Not derived yet._")
    w("")
    w("## 10. Technical implementation requirements (proposed)")
    for tr in d.technical_requirements:
        w(f"- `{tr.requirement_id}` [{tr.category.value}] {_esc(tr.statement)}")
    if not d.technical_requirements:
        w("_None derived._")
    w("")
    w("## 11. Success criteria")
    for sc in d.success_criteria:
        w(
            f"- `{sc.criterion_id}` {_esc(sc.metric)}: baseline {_num(sc.baseline)}, target "
            f"{sc.target:g} ({sc.direction.value}); measured by {_esc(sc.measurement_method)}"
            + (f" over {_esc(sc.window)}" if sc.window else "")
        )
    if not d.success_criteria:
        w("_None defined._")
    if d.executions:
        w("")
        w("## 12. Executions")
        for ex in d.executions:
            holder = (
                f"; capability held by '{ex.capability_state.principal.actor_id}'"
                if ex.capability_state
                else ""
            )
            w(
                f"- `{ex.execution_id}` {_esc(ex.action)} ({ex.effect.value}, {ex.status.value}) "
                f"via `{ex.capability}`{holder}"
            )
        for cf in check_capabilities(d):
            w(f"- [{cf.severity.value}] `{cf.subject_id}`: {_esc(cf.message)}")
    w("")
    return "\n".join(out)
