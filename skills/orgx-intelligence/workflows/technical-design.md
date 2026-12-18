# Workflow: technical design

1. Call `derive_technical_requirements(decision)` for the baseline list (data,
   computation, monitoring, security, governance).
2. Add integration requirements for each planned action: capability, effect, approval.
3. For each requirement state inputs, outputs, failure modes, security implications and
   tests. Keep status `proposed` until accepted by the system owner.
4. Do not describe components as built unless they exist.
