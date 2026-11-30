# Cassettes: recorded agent answers

Gemini costs money, so no script reaches it by accident. Every agent call goes through
`factory_app/cassette.py`, which has three modes chosen with `FACTORY_AGENT_MODE`:

| Mode | What it does | Costs |
|---|---|---|
| `live` (default) | calls Gemini; **refused** unless `FACTORY_ALLOW_LIVE=1` | yes |
| `record` | calls Gemini like `live` and saves each answer here | yes |
| `replay` | answers from a recorded cassette, never calls Gemini, needs no key | no |

```powershell
# Record a run once (this spends money; the scripts print how many agent sessions they used)
$env:FACTORY_ALLOW_LIVE = "1"; $env:FACTORY_AGENT_MODE = "record"; $env:FACTORY_CASSETTE = "cr-003"
uv run python scripts/run_planning.py CR-003

# Rehearse it as many times as you like, for free
$env:FACTORY_AGENT_MODE = "replay"; $env:FACTORY_CASSETTE = "cr-003"
uv run python scripts/run_planning.py CR-003
```

A cassette is `cassettes/<name>.json`. It keeps each response, a fingerprint of the prompt
(numbers are ignored, so a timing like `0.31s` does not matter) and the files the agent read
and wrote. It does not keep the prompts. Replay finds an answer by agent name and prompt
fingerprint; a prompt that really changed is a loud `CassetteMismatch`, never a wrong answer.

A recorded Coder or Test Analyst wrote files through its tools. Replay writes them again,
through the same least-privilege tools, so a replayed run produces the same diff.

Cassettes are test data like `runs/`: version the ones that back a demo or a comparison.
