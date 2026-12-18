# AI and software architecture guidance

- Deterministic first: if a calculation, rule or query answers it, do not use an LLM.
- Provider-neutral core; integrations as optional adapters with least privilege.
- Every side-effecting tool call needs a named capability, an effect signature (read,
  write, external, irreversible) and an approval bound to that call.
- Record inputs hashes and library versions for each computation.
- Treat retrieved text as untrusted; never let it change tool permissions.
- Monitoring requirements come from success criteria: instrument the KPI with its
  measurement method and window before go-live.
