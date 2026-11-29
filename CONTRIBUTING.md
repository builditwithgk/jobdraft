# Contributing

Thanks for helping. Small, focused changes are easiest to accept.

## Set up

```sh
uv venv
uv pip install -e ".[dev]"
uv run pytest
uv run ruff check src tests
```

`jobdraft demo` gives you a running app with sample data and no key.

## Rules that will not change

- jobdraft never sends mail and never reads a mailbox.
- The model gets no tools; it returns JSON that is validated.
- Your facts reach the letter word for word.
- No personal data, keys or real addresses in code, tests or issues. Use the
  invented sample person and `.example` domains.
- No frontend build step and no assets from other sites.

## Where things are

| File | What |
|---|---|
| `src/jobdraft/flow.py` | Paste, score, letter |
| `src/jobdraft/letter.py`, `checks.py` | Letter assembly and checks |
| `src/jobdraft/llm/` | Providers, prompts, reply formats |
| `src/jobdraft/web/` | Pages |
| `src/jobdraft/mail.py` | The only mailbox code |

To add or update a provider, edit `llm/presets.py`.
