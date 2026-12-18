# Organisational intelligence: core concepts

- **Decision Object**: the single record shared by business-to-technology and
  technology-to-business work. Schema: `schemas/decision-object-0.2.0.schema.json`.
- **Objective** is measurable only with KPI + baseline + target. Unmeasurable objectives
  are recorded as information gaps, not silently accepted.
- **Constraint**: hard constraints exclude options before ranking; soft constraints enter
  as criteria.
- **Status quo option**: always compare against doing nothing (added automatically by
  `frame` unless disabled).
- **Information gap**: something unknown that would change the analysis; each has a
  priority and suggested source.
- **Lifecycle**: draft -> framed -> analysed -> recommended -> approved -> executing ->
  executed -> evaluated (or rejected / withdrawn). Guards in `orgx.decision.lifecycle`.
