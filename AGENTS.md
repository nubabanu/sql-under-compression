# Working on this repository

How to set it up, run the checks and make a change. Why each tool and setting is
there: [DECISIONS.md](DECISIONS.md).

## Set up, test, lint

```bash
python -m venv .venv && . .venv/bin/activate         # Python 3.12
pip install -r requirements-dev.txt                  # only what the unit tests need
pip install pre-commit==4.7.0 && pre-commit install  # hooks run before every commit
pytest                                               # unit tests
coverage run -m pytest && coverage report            # the unit tests with coverage, as in CI
pytest imagebench/tests                              # unit tests of the image benchmark
mypy                                                 # strict static type checks
vulture                                              # dead-code check
lint-imports                                         # sqlbench module boundary contracts
pre-commit run --all-files                           # every hook, as CI runs them
```

The benchmarks themselves run in GitHub Actions (`benchmark.yml`, `image.yml`, `order.yml`); the README says how.

## Layout

- The steps of a run are scripts at the top level: `fetch_spider.py`, `compress.py` (pruna's `llama_cpp` algorithm), `evaluate.py`, `evaluate_with_pruna.py` (the second pass) and `make_table.py`. `compare_runs.py` compares two runs, `order_table.py` the two question orders of the order experiment (`.github/workflows/order.yml`).
- `sqlbench/`: prompt, SQL cleaning and execution, checksums, sampling, statistics, report, the comparison of two question orders.
- `imagebench/`: the image benchmark, with its own requirements and tests; `.github/workflows/image.yml` runs it.
- `results/` and the other `results-*/` folders: the published runs. The README says which run each one holds.
- `tests/`: the unit tests.
- `CITATION.cff`: how to cite the work. GitHub shows it as "Cite this repository", and Zenodo takes the record from it when a release is archived.

## Rules for every change

- Every number in the README comes from a file in `results/`, `results-full-dev/`, `results-q4-repeat/`, `results-order/`, `results-image/` or `results-image-first-try/`, and the README names the CI run that wrote it. `make_table.py` and `order_table.py` write the tables; never type a number by hand.
- Result files are written by the code. Never edit one by hand; run the code again.
- Commits are authored as `Zuhal Karadavut <94466074+zuhalsicim@users.noreply.github.com>`; a message says what changed and why, with no trailers.
- No dead code: no unused functions, arguments, settings or commented-out code.
- Comments say why, not what: no section banners, no emoji, no docstrings that repeat the signature, no marketing words.
- A new dependency, tool, limit or threshold gets a short entry in DECISIONS.md: why, and which alternative was rejected.
