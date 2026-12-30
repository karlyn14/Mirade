# Release checklist (v0.1.0)

Before publishing, in this order:

1. `py -3.11 -m pytest -q` passes.
2. Strict key check: `git grep --cached -lE "gsk_[A-Za-z0-9]{20,}"` prints nothing. `.env.example` is empty.
3. README results match saved result files (`tests/test_results_match_readme.py`).
4. The 100-ticket result (or "not yet run") is stated honestly in the README. Do not release claims the test has not backed.
5. PyPI name `mirade` is free (https://pypi.org/project/mirade/ shows "not found"). If taken, change `name` in `pyproject.toml`.
6. Build and check in a clean folder:
   - `py -3.11 -m pip install build twine`
   - `py -3.11 -m build`
   - `py -3.11 -m twine check dist/*`
   - Install the wheel in a fresh venv and run `python -m mirade`.
7. Upload to TestPyPI first (`twine upload --repository testpypi dist/*`), install from it, run the example.
8. Upload to PyPI (`twine upload dist/*`) with an API token typed at the prompt, never saved in the repo or pasted in chat.
9. On GitHub: tag `v0.1.0`, create a release, add a 2-minute demo recording.

Known limits to state: the dashboard and live server are not in the wheel (library only); the check was tested on small
sets; a "supports" verdict does not prove an answer is right.
