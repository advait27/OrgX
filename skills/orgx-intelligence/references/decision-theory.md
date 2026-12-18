# Decision theory essentials

- Separate the **decision** (choice under information available) from the **outcome**
  (what happened). A good decision can have a bad outcome; judge decision quality on
  framing, alternatives, information, values, reasoning and commitment.
- **Weights** express trade-offs on the normalised scale. Elicit them from the decision
  owner; if unknown, run sensitivity and report the stable ranges.
- **Min-max normalisation** depends on the option set: adding an option can reorder
  others. Say so when options are added late.
- **Sensitivity**: `weight_sensitivity` sweeps one weight at a time across [0, 1]. A
  leader that changes inside plausible weight ranges is a fragile recommendation.
- **Reversibility** matters: prefer reversible pilots when evidence is weak.
