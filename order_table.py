# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Zuhal Karadavut

"""Print the table of the order experiment: does the order of the questions change the answers of q4_k_m, and why?

Usage: python order_table.py results-order results results-full-dev

The first folder holds one folder per condition and number of questions, as
.github/workflows/order.yml writes them: baseline-200, baseline-1034, reset-200
and so on. The other two folders are the published runs that asked the
questions in these two orders: the 200 questions alone, and all 1034.
"""

import sys
from pathlib import Path
from typing import Any

from make_table import read_files
from sqlbench.order import (
    HEADER,
    describe_machines,
    describe_model_file,
    describe_reading,
    order_row,
    other_predecessor,
    same_relative_order,
    weights,
)
from sqlbench.report import describe_agreement, describe_differences
from sqlbench.settings import BASELINE

PRECISION = "q4_k_m"
# The conditions in the order of the table. A condition without both runs is left out.
CONDITIONS = ["baseline", "reset", "no-repack", "reset-no-repack"]
# The folder names end in the number of questions the run asked.
ALONE, INSIDE = "200", "1034"


def read_runs(folder: Path) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    """Read the result file and llama.cpp's load log of every run in `folder`, by run name."""
    results: dict[str, dict[str, Any]] = {}
    load_logs: dict[str, str] = {}
    for condition in CONDITIONS:
        for questions in (ALONE, INSIDE):
            name = f"{condition}-{questions}"
            files = read_files(folder / name, ".json")
            if PRECISION in files:
                results[name] = files[PRECISION]
                log = folder / name / f"{PRECISION}.llama_load.txt"
                load_logs[name] = log.read_text(encoding="utf-8") if log.exists() else ""
    return results, load_logs


def main() -> None:
    folder, alone_run, inside_run = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    results, load_logs = read_runs(folder)
    complete = [c for c in CONDITIONS if f"{c}-{ALONE}" in results and f"{c}-{INSIDE}" in results]

    rows, reading = [], []
    for condition in complete:
        alone, inside = f"{condition}-{ALONE}", f"{condition}-{INSIDE}"
        rows.append(
            order_row(condition, results[alone], results[inside], weights(load_logs[alone]), weights(load_logs[inside]))
        )
        reading.append(describe_reading(condition, results[alone], results[inside]))
    print(HEADER + "\n".join(rows) + "\n")

    print(f"The two orders ({folder}):\n")
    for condition in complete:
        alone_run_data = results[f"{condition}-{ALONE}"]
        inside_run_data = results[f"{condition}-{INSIDE}"]
        diff_pred = other_predecessor(alone_run_data, inside_run_data)
        print(
            f"- {condition}: the shared questions come in the same relative order: "
            f"{'yes' if same_relative_order(alone_run_data, inside_run_data) else 'no'}. "
            f"{diff_pred} of them follow a different question in the two orders."
        )
    print("\nHow the prompts were read:\n")
    print("".join(reading))
    print(f"The baseline against the published runs ({alone_run} and {inside_run}):\n")
    for questions, published in ((ALONE, alone_run), (INSIDE, inside_run)):
        name = f"baseline-{questions}"
        if name in results:
            print(f"{name} against {published}:")
            print(describe_agreement(read_files(published, ".json"), {PRECISION: results[name]}))
    # Does the loss against f16 hold under every condition? f16 comes from the
    # accuracy run; it was not run under these conditions, but it gave the same
    # 200 answers in both orders, so the cache did not change its answers.
    f16 = read_files(inside_run, ".json")[BASELINE]
    print(f"Every run of all {INSIDE} questions against {BASELINE} of {inside_run}:\n")
    for condition in complete:
        print(f"{condition}-{INSIDE}:")
        print(describe_differences({BASELINE: f16, PRECISION: results[f"{condition}-{INSIDE}"]}))
    print("Model file:\n")
    print(describe_model_file(results))
    print("Weights, from llama.cpp's load log:\n")
    for name, log in load_logs.items():
        # A line reads "load_tensors:   CPU_Mapped model buffer size =   927.31 MiB".
        print(f"- {name}: " + "; ".join(" ".join(line.split(":", 1)[-1].split()) for line in log.splitlines()))
    print("\nMachines:\n")
    print(describe_machines(results))


if __name__ == "__main__":
    main()
