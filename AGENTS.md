# AGENTS.md

How to work on this repository, for people and coding agents alike. Why each tool
and setting is there: [DECISIONS.md](DECISIONS.md).

## Set up, test, lint

```bash
python -m venv .venv && . .venv/bin/activate         # Python 3.12
pip install -r requirements-dev.txt                  # only what the unit tests need
pip install pre-commit==4.7.0 && pre-commit install  # hooks run before every commit
pytest                                               # unit tests
coverage run -m pytest && coverage report            # the unit tests with coverage, as in CI
pytest imagebench/tests                              # unit tests of the image benchmark
pre-commit run --all-files                           # every hook, as CI runs them
```

The benchmarks themselves run in GitHub Actions (`benchmark.yml`, `image.yml`); the README says how.

## Rules for every change

- Every number in the README comes from a file in `results/`, `results-full-dev/`, `results-q4-repeat/`, `results-image/` or `results-image-first-try/`, and the README names the CI run that wrote it. `make_table.py` writes the tables; never type a number by hand.
- Result files are written by the code. Never edit one by hand; run the code again.
- No dead code: no unused functions, arguments, settings or commented-out code.
- Write like a person: comments say why, not what. No section banners, no emoji, no docstrings that repeat the signature, no "robust", "seamless" or "leverage".
- A new dependency, tool, limit or threshold gets a short entry in DECISIONS.md: why, and which alternative was rejected.
- Commits are authored as `Zuhal Karadavut <94466074+zuhalsicim@users.noreply.github.com>`, with no co-author and no "generated with" lines.
