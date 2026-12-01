# Decisions

Each entry: what was chosen, why, and what was rejected.

## Checks and CI

### pre-commit runs the checks

One file, `.pre-commit-config.yaml`, lists every check with a pinned version. The same hooks run locally before each commit and in CI on every push (job `pre-commit` in `.github/workflows/pre-commit.yml`), so a check cannot pass in one place and fail in the other. Rejected: a Makefile or a script, which runs only when someone remembers it, and pre-commit.ci, which needs a GitHub App with write access to the repository.

### Basic file checks (pre-commit-hooks)

`check-yaml` and `check-toml` stop config files that would not parse, `check-merge-conflict` stops leftover conflict markers, `check-added-large-files` stops a file over 500 kB from being committed by accident, and two fixers remove trailing spaces and add the final newline, so diffs show only real changes. No hook touches `results/` and the other `results-*/` folders: those files are written by code and must stay byte for byte as it wrote them.

### ruff check and ruff format

One fast tool for lint, import order and formatting. Ruff did not run here before. The settings are ruff's default rules and lines up to 120 characters, as in the other repositories; formatting changed only the layout (the syntax tree of every file is the same). Two files catch every exception on purpose, to write the error into the result file instead of stopping the run; `pyproject.toml` turns the blind-except rule off for those two files only. Rejected: flake8, isort and black, three tools for what ruff does alone.

### No type checker yet

On 29 Nov 2026 `mypy --strict` reported 194 errors in 20 of 30 files. 163 of them are missing type annotations (`no-untyped-def`, `no-untyped-call`, `type-arg`); the other 31 need reading one by one. Adding the annotations touches most functions, so it is a change of its own, reviewed on its own, not a lint fix. Until then mypy is not a hook.

### typos

Finds misspelled words in code, comments and the README. It knows a list of common misspellings and flags nothing else, so most names and units pass. It only reports: a German word or a name that looks like a misspelling would otherwise be "corrected" in place. Rejected: codespell, which does the same with a longer list of exceptions to keep.

### actionlint

Checks the workflow files before they are pushed: syntax, `${{ }}` expressions, the inputs of known actions, and every `run:` script through ShellCheck where ShellCheck is installed (as on GitHub's runners). `.github/actionlint.yaml` keeps two ShellCheck exclusions for the benchmark workflows: SC2086 (unquoted variables) in `benchmark.yml` and `image.yml`, where the scripts split the lists of precisions and settings into words on purpose, and SC2129 (several redirects to one file) in `benchmark.yml`. The scripts in these workflows produced the published results, so they stay unchanged. The one edit there is how the machine number reaches `pip freeze`: through an environment variable instead of `${{ }}` inside the script, as zizmor asks; the file it writes has the same name as before. Rejected: finding these errors only when a run fails.

### zizmor

Security checks for the workflows: actions not pinned to a commit, the checkout token left in the workspace, permissions wider than needed, values from outside pasted into shell commands. Rejected: reviewing workflows by eye only; zizmor knows the attacks that have hit real projects and runs on every change.

### gitleaks

Stops a commit that contains a key, a token or a password. Before a commit it reads what is staged; in CI, where nothing is staged, the step "No secret in any commit" reads the whole history (hence `fetch-depth: 0`). GitHub's secret scanning and push protection are on as well, but they act only when a commit reaches GitHub; gitleaks stops it before it leaves the machine. Rejected: the gitleaks GitHub Action, a second copy of the same tool with a version of its own to keep up to date.

### Coverage in the run summary

The tests run under coverage.py (`coverage run -m pytest`, with branch coverage), and `coverage report --format=markdown` writes the table into the run summary, so every run shows what the tests reach. Coverage counts the package `sqlbench/`. The scripts at the top level load the model and run in the benchmark job; `imagebench/` has its own tests in `image.yml`. The floor `fail_under = 95` in `pyproject.toml` fails the run when coverage drops: 98.6 % on 29 Nov 2026, rounded down to the multiple of 5 at least one point below, so that a small difference between Linux and Windows runs cannot fail it. Rejected: Codecov, a third-party app with a token; coverage comments on pull requests, which need a bot with write access; pytest-cov, a plugin for what one more command does.

### pip-audit

`.github/workflows/pip-audit.yml` installs the packages the way CI installs them for the tests and checks every installed package, the dependencies of the dependencies included, against the Python advisory database: on pull requests, on pushes to `main` and every Monday, because new advisories appear without any change here. Packages it cannot check are listed as skipped: the CPU build of PyTorch, whose version ends in `+cpu`. One advisory is ignored by its ID, PYSEC-2026-2447 (CVE-2025-69872): diskcache 5.6.3, which llama-cpp-python requires, reads its cache with pickle, so whoever can write to the cache directory can run code. No diskcache release fixes it, neither the benchmark nor pruna 0.3.5 opens a disk cache, and llama-cpp-python 0.3.36 is a pin of the published runs. The ignore is removed once a fixed diskcache exists. Rejected: Dependabot alerts alone, which see only the packages named in the requirement files, and `pypa/gh-action-pip-audit`, a wrapper around the same tool whose last release is from August 2024.

### Signed result files (actions/attest)

The `table` job of `benchmark.yml` signs every file a complete run writes, with `actions/attest`: a Sigstore signature stored on the repository. For a committed copy with the same bytes, `gh attestation verify results/f16.json --repo zuhalsicim/sql-under-compression` shows the workflow, commit and run that wrote it, so a figure on the website can be traced to its run. Only complete runs started by hand are signed, the kind the README publishes; the smoke test on every push is not, and runs before 29 Nov 2026 are not signed either. Rejected: SHA-256 sums in the README, which show that a file is unchanged but not where it came from.

### Actions pinned to commit SHAs

A tag such as `v7` can be moved to other code; a commit SHA cannot. The version stays as a comment, and Dependabot updates both. Every checkout sets `persist-credentials: false`, because no job pushes, and the token of every job may only read the repository (`contents: read`); only the CodeQL job may also write its findings (`security-events: write`), and the job that signs the result files may request a signing certificate (`id-token: write`) and store the signatures (`attestations: write`). Rejected: tags, which trust the action's owner and everyone who can push to it.

### Dependabot

Once a week, one grouped pull request per ecosystem: GitHub Actions, the pre-commit hooks and pip (`requirements*.txt` and `imagebench/requirements.txt`). A release is proposed only when it is seven days old, so a broken or hijacked release is usually withdrawn before it gets here. `requirements.txt` and `imagebench/requirements.txt` hold the versions the published runs used (pruna, llama-cpp-python, gguf). Its pull requests are never merged automatically: a bump to one of these pins needs a new run of the benchmark first, and is merged together with that run's results or closed. Rejected: Renovate, which needs an app, and updating by hand, which does not happen.

### CodeQL

GitHub's code scanning for the Python code: injection, path traversal, unsafe deserialisation, weak cryptography. It runs on pushes to `main` and on pull requests, and its findings appear under Security > Code scanning. Rejected: Bandit, which looks at one statement at a time, while CodeQL follows a value from where it enters to where it is used.

### AGENTS.md

The contributor guide (setup, checks, layout, rules for every change) is `AGENTS.md`, the file name that coding tools also read, so there is one guide for everyone. Rejected: rules spread over the README, where nobody looks for them before a change.

### CITATION.cff

The citation record is a `CITATION.cff` at the top level: GitHub turns it into "Cite this repository", and Zenodo reads it when it archives a release and gives it a DOI, so the author, ORCID and summary are written once. It names no version or date; the release tag carries those. Rejected: a `.zenodo.json` next to it, which would hold the same record twice.
