# Working on Flare

## Shipping changes
- When a change is finished, tested and pushed, open a pull request into `main` and merge it straight away (squash merge). Do this every time, without asking.
- After the merge, restart the working branch from the latest `main` before starting the next change.
- One version per day, with one `CHANGELOG.md` entry per day. Run `python tools/release_version.py` before each release: the first release of a day bumps the minor number (1.2 → 1.3) and starts that day's entry; another release the same day bumps the patch number (1.3 → 1.3.1) and renames that day's entry. Add the change's items under that day's entry (merge into its existing sections, don't start a new entry). It updates `flare/__init__.py` and `pyproject.toml` too.
- Run `python -m pytest -q tests` before opening the pull request.
