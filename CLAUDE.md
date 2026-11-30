# Working on Flare

## Shipping changes
- When a change is finished, tested and pushed, open a pull request into `main` and merge it straight away (squash merge). Do this every time, without asking.
- After the merge, restart the working branch from the latest `main` before starting the next change.
- Each release bumps the version in `flare/__init__.py` and `pyproject.toml` and adds an entry at the top of `CHANGELOG.md`.
- Run `python -m pytest -q tests` before opening the pull request.
