# ADR-0001: Provider-neutral deterministic core

- Status: Accepted for prototype
- Decision: Keep domain models and deterministic services free of mandatory LLM and orchestration dependencies.
- Context: OrgX must support business analysts, management scientists, developers and multiple agent environments.
- Consequences: Integrations are optional adapters. Initial development is slower than adopting one agent framework end-to-end, but the core remains portable and testable.
