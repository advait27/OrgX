# Contributing to OrgX

OrgX is an open research and engineering project. Contributions should be reproducible, documented and consistent with the project charter.

## Development
```bash
pip install -e ".[dev]"
pytest
ruff check .
mypy src
```

## Pull requests
Include:
- Problem statement and intended users.
- Design and alternatives considered.
- Tests and evaluation evidence.
- Security, privacy and governance implications.
- Documentation and compatibility impact.

Do not include confidential employer, customer or personal data. Use synthetic or appropriately licensed public data in examples and benchmarks.
