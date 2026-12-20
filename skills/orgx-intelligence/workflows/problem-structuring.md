# Workflow: problem structuring

1. Restate the problem without the proposed solution.
2. Objectives: for each, KPI, baseline, target. Missing pieces become gaps.
3. Constraints: hard vs soft with category.
4. Assumptions with rationale and confidence; plan how each could be tested.
5. Options: at least two plus status quo; mark any that violate a hard constraint.
6. Criteria with direction and weights from the decision owner.
7. Build a `DecisionBrief` and call `orgx.workflows.frame(brief)`; read
   `information_gaps` back to the user, highest priority first.
8. If you are starting from a leader's prose, wrap your drafting in a `BriefDrafter` and
   call `orgx.workflows.draft_brief(text, drafter)` then `frame_from_draft(draft)`. Cite a
   verbatim quote for every field you fill in, put anything not stated in `unresolved`,
   and never invent numbers: ungrounded quotes and numbers become high-priority gaps,
   and the brief stays flagged as unreviewed until a human reviewer is named.
