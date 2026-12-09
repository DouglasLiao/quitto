# Claude Code — Quitto

Follow [`README.md`](README.md): the hard rules and the verification commands
apply to every agent.

Claude-specific notes:

- Run Python only inside the containers (`docker compose exec backend …` or the
  test image); the host has no project environment besides `.venv` for `ruff`.
- Read targeted line ranges of large files instead of whole files.
- Do not commit or push unless asked.
