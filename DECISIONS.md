# Decisions

Each entry: what was chosen, why, and what was rejected.

## Checks and CI

### pre-commit runs the checks

One file, `.pre-commit-config.yaml`, lists every check with a pinned version. The same hooks run locally before each commit and in CI on every push (job `pre-commit` in `.github/workflows/pre-commit.yml`), so a check cannot pass in one place and fail in the other. Rejected: a Makefile or a script, which runs only when someone remembers it, and pre-commit.ci, which needs a GitHub App with write access to the repository.

### Basic file checks (pre-commit-hooks)

`check-yaml` and `check-toml` stop config files that would not parse, `check-merge-conflict` stops leftover conflict markers, `check-added-large-files` stops a file over 500 kB from being committed by accident, and two fixers remove trailing spaces and add the final newline, so diffs show only real changes. No hook touches `results/` and the other `results-*/` folders: those files are written by code and must stay byte for byte as it wrote them.

### ruff check and ruff format

One fast tool for lint, import order and formatting. Ruff did not run here before. The settings are ruff's default rules and lines up to 120 characters, as in the other repositories; formatting changed only the layout (the syntax tree of every file is the same). Two files catch every exception on purpose, to write the error into the result file instead of stopping the run; `pyproject.toml` turns the blind-except rule off for those two files only. Rejected: flake8, isort and black, three tools for what ruff does alone.

### mypy --strict, vulture and import-linter

`mypy --strict` checks `sqlbench/`, `imagebench/`, the top-level benchmark scripts and the unit tests in CI (`benchmark.yml` job `tests`), with `ignore_missing_imports` scoped only to the heavy ML runtime wheels (`llama_cpp`, `pruna`, `torch`, `diffusers`, `transformers`) that the fast unit-test job deliberately omits. `vulture` enforces the zero-dead-code rule automatically, and `import-linter` enforces two contracts on `sqlbench`: top-down layering (`report`, `order` and `prompt` above the leaf helpers) and mutual independence across `sqlexec`, `sqlclean`, `stats`, `sampling`, `checksum` and `settings`. Rejected: running `mypy` inside pre-commit with an isolated hook environment, which either misses project imports or duplicates `requirements-dev.txt`.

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

### CONTRIBUTING.md

The contributor guide (setup, checks, layout, rules for every change) is `CONTRIBUTING.md`, the file GitHub links when someone opens an issue or a pull request. Rejected: rules spread over the README, where nobody looks for them before a change.

### CITATION.cff

The citation record is a `CITATION.cff` at the top level: GitHub turns it into "Cite this repository", and Zenodo reads it when it archives a release and gives it a DOI, so the author, ORCID and summary are written once. It names no version or date; the release tag carries those. Rejected: a `.zenodo.json` next to it, which would hold the same record twice.

## The order experiment

Why does q4_k_m answer a few questions differently when other questions come before them? `.github/workflows/order.yml` asks the 200 questions of the first run in its order and inside all 1034 questions, under several conditions; `order_table.py` compares the two orders. The README says what it found.

### A workflow of its own

The experiment needs another job graph than `benchmark.yml`: one job compresses q4_k_m once, every condition and order runs on a machine of its own with that file, and a last job compares the orders. `benchmark.yml`, which wrote the published runs, stays as it is. A run may take up to 360 minutes, GitHub's limit for a job on its machines, because the 1034 questions with a cleared cache take hours. Rejected: more inputs on `benchmark.yml`, which compresses the model again on every machine and would mix two kinds of run in one file.

### One model file for every run

pruna writes a GGUF file whose SHA-256 changes from build to build, because the file stores the name of a temporary folder (README, Limits). So the workflow compresses once, hands the file to every run as an artifact, and every run checks its SHA-256 before it starts; every result file records it again. Whether it is the same file as in the published runs cannot be shown by a checksum: those runs recorded none (`results/`, `results-full-dev/`) or three different ones (`results-q4-repeat/`). The answers show it instead: the baseline has to give the published answers, question by question. Rejected: compressing in every job, after which a difference between two runs could also come from the file.

### The second order replays the whole accuracy run

In the accuracy run every question came right after the one before it in the dataset, and llama.cpp reused whatever start of the prompt the two had in common. What a question finds in the cache was computed by earlier questions, some of them many questions earlier: the schema of a database is read once, at its first question. So the run "inside the 1034" asks all 1034 questions in the order of the accuracy run (`evaluate.py` with 1034 questions), and the table looks at the 200 only. Rejected: asking only the 200 questions, each after the question that came before it in the dataset; the cache would then hold values computed in another way than in the accuracy run.

### Two threads

The published runs used 2 threads on machines with 2 vCPUs. Since the repository is public, GitHub's standard Linux machine has 4 vCPUs, and `evaluate.py` takes one thread per CPU unless told otherwise. The experiment sets `--threads 2`, so that only the condition under test differs from the published runs. Rejected: 4 threads, which add a second change, how the work is split between threads, before the baseline could show that nothing else changed.

### Clearing the cache: `--reset`

`llm.reset()` before every question: llama-cpp-python then reuses nothing of the prompt before, and llama.cpp reads every prompt from its first token, in the same batches whatever came before. Rejected: a new `Llama` object for every question, which loads the model again each time and would put the loading into the time per question.

### Turning the re-arranged weights off: `--no-repack`

llama.cpp keeps a re-arranged copy of most q4_k_m weights for faster CPU kernels unless its model parameter `use_extra_bufts` is false; its command-line programs call this `--no-repack`. llama-cpp-python 0.3.36 has the field in `llama_model_params`, but its `Llama` class never sets it. For the one load, `evaluate.py` therefore swaps the function that `Llama` takes its default parameters from for one that returns the same defaults with this field false, and puts the original back afterwards. The library and its compiled code stay the same; only where the weights lie and which kernels read them change. llama.cpp's own load log shows it: with `--no-repack` it reports the `CPU_Mapped` buffer of the file and no `CPU_REPACK` buffer (`results-order/*/q4_k_m.llama_load.txt`). Rejected: building llama-cpp-python 0.3.36 from source with `-DGGML_CPU_REPACK=OFF`; a source build is compiled for the CPU of the machine it runs on and with other flags than the published wheel, so more than the repack would change.

### llama.cpp's log: `--llama-log`

`evaluate.py` keeps llama.cpp quiet unless `--llama-log` is given (llama-cpp-python's `verbose`). The order workflow sets it in every run and keeps the lines about the weight buffers, as `benchmark.yml` keeps them from the log of `compress.py`. Rejected: the buffers from `compress.py`'s log, which show how pruna loaded the model, not how `evaluate.py` did.

### Why prompt batch size changes q4_k_m answers

What run 46616532833 measured: when llama.cpp reuses the start of the previous prompt, it reads fewer prompt tokens (`prompt_tokens_read`), and the two orders read 72 of the 200 prompts with another number of tokens. All 11 texts that changed are among these 72. Clearing the cache before every question (`--reset`, `llm.reset()`) or keeping no re-arranged copy of the weights (`--no-repack`, `use_extra_bufts = False`) each removed every difference. So both are needed: the reused prefix decides which tokens are computed together, and only the re-arranged q4_k_m weights give another result for another grouping.

What it did not measure: in which kernel, and for which groupings, the numbers differ. A likely reason, not tested here, is that llama.cpp computes a batch of prompt tokens with other matrix routines than a single token, and that a floating-point sum in another order can differ in the last bits, enough to flip a greedy choice between two nearly tied tokens. Rejected: stating that reason as a finding, which would need a run that logs the logits of one prompt in both groupings.

### Three conditions, not four

The workflow can also clear the cache and turn the copy off together (`reset-no-repack`), but run 46616532833 did not: each switch alone already left all 200 answers the same in both orders, so the combination had no difference left to remove, and it would have been the slowest run of all, every prompt read in full by the slower kernels. Rejected: running it anyway, for a complete two-by-two table that could not change the answer.

## Accuracy and speed stay two runs

The README table takes file size, memory and tokens per second from `results/` (200 questions, one machine) and execution accuracy from `results-full-dev/` (1034 questions). Both files record both kinds of number, and the speeds are not the same. `full_dev_accuracy_summary` reads only the accuracy file, and only when it holds 1034 answers with a correct count that matches those answers. A file with 200 questions raises. Whenever a second accuracy mapping is supplied to `make_table`, the accuracy columns go through that summary regardless of question count, so the 200-question file cannot stand in for the full development set, and the two correct-counts are not added. Tokens per second still come only from the speed file. Rejected: averaging the two speeds, or accepting any second file as the accuracy of the full run.
