# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Zuhal Karadavut

import json
from pathlib import Path

import pytest

from sqlbench.report import (
    describe_agreement,
    describe_differences,
    describe_memory,
    describe_model_files,
    describe_runners,
    describe_second_pass,
    full_dev_accuracy_summary,
    make_table,
)


def result(correct_flags, size=1_000_000_000):
    """A result file like evaluate.py writes it, with made-up numbers."""
    return {
        "questions": len(correct_flags),
        "correct": sum(correct_flags),
        "file_size_bytes": size,
        "peak_memory_bytes": 2_500_000_000,
        "tokens_per_second": 12.34,
        "mean_seconds_per_question": 5.67,
        "per_question": [{"index": i, "correct": flag} for i, flag in enumerate(correct_flags)],
        "runner": {
            "name": "Runner 1",
            "cpu_model": "Test CPU",
            "cpu_count": 2,
            "memory_bytes": 8_000_000_000,
            "image": "ubuntu24",
        },
    }


def test_table_has_one_row_per_precision_in_fixed_order():
    results = {name: result([True, False]) for name in ["q4_k_m", "f16", "q8_0", "q5_k_m"]}
    rows = make_table(results).splitlines()[2:]
    assert [row.split("|")[1].strip() for row in rows] == ["f16", "q8_0", "q5_k_m", "q4_k_m"]


def test_row_shows_the_measured_numbers():
    table = make_table({"f16": result([True, True, True, False], size=3_090_000_000)})
    row = table.splitlines()[2]
    assert "| 3.09 GB | 2.50 GB | 12.3 | 5.7 |" in row
    assert "3/4 = 75.0% (30.1% to 95.4%)" in row
    assert row.endswith("| baseline |")


def test_change_counts_lost_and_gained_questions():
    results = {
        "f16": result([True, True, True, False]),
        "q4_k_m": result([True, False, False, True]),
    }
    row = make_table(results).splitlines()[-1]
    assert row.endswith("| -25.0 points (lost 2, gained 1, p = 1.000) |")


def test_change_shows_a_small_p_value_for_a_one_sided_split():
    results = {
        "f16": result([True] * 8),
        "q4_k_m": result([False] * 8),
    }
    row = make_table(results).splitlines()[-1]
    assert row.endswith("| -100.0 points (lost 8, gained 0, p = 0.008) |")


def test_missing_precision_is_shown_as_missing():
    table = make_table({"f16": result([True])})
    assert "| q8_0 | no result in this run |" in table


def test_different_questions_are_not_compared():
    other = result([True, True])
    other["per_question"][0]["index"] = 99
    table = make_table({"f16": result([True, True]), "q8_0": other})
    assert "not comparable: different questions" in table


def test_precisions_measured_on_the_same_machine_share_a_line():
    other = result([True])
    other["runner"]["name"] = "Runner 2"
    text = describe_runners({"f16": result([True]), "q8_0": other, "q4_k_m": result([True])})
    assert text == (
        '- f16, q4_k_m: runner "Runner 1", Test CPU, 2 vCPU, 8.0 GB RAM, ubuntu24\n'
        '- q8_0: runner "Runner 2", Test CPU, 2 vCPU, 8.0 GB RAM, ubuntu24\n'
    )


def test_memory_lines_split_mapped_file_and_allocated_memory():
    one = result([True])
    one["memory_after_generation"] = {"RssFile": 1_000_000_000, "RssAnon": 930_000_000}
    assert describe_memory({"q4_k_m": one}) == (
        "- q4_k_m: 1.00 GB model file mapped into memory, 0.93 GB allocated by the process\n"
    )


def second_pass(share, different=0):
    """A file like evaluate_with_pruna.py writes it, with made-up numbers."""
    return {
        "execution_accuracy_with_pruna": {"works": True, "value": share},
        "questions_with_a_different_outcome": different,
        "seconds_for_all_questions_with_evaluate_py": 40.0,
        "seconds_for_all_questions_with_pruna": 42.0,
    }


def test_second_pass_line_compares_counts_and_time():
    text = describe_second_pass({"f16": result([True, True, True, False])}, {"f16": second_pass(0.75)})
    assert text == (
        "- f16: evaluate.py 3 correct, pruna 3 correct, 0 questions with a different outcome; "
        "10.0 s per question in the first pass, 10.5 s in the second\n"
    )


def test_second_pass_line_shows_an_error_of_pruna():
    failed = {"execution_accuracy_with_pruna": {"works": False, "error": "ValueError: no"}}
    text = describe_second_pass({"f16": result([True])}, {"f16": failed})
    assert text == "- f16: pruna's EvaluationAgent failed: ValueError: no\n"


def answers(rows):
    """A result file with an answer text and an outcome per question, with made-up content."""
    one = result([correct for _, correct in rows])
    for row, (text, _) in zip(one["per_question"], rows, strict=True):
        row["answer"] = row["sql"] = text
    return one


def test_accuracy_columns_can_come_from_a_second_run():
    # Size and speed stay on the short run. Accuracy has to be the 1034-question run,
    # and its tokens per second are not averaged into the speed column.
    first = {"f16": result([True, True], size=3_000_000_000), "q8_0": result([True, True], size=1_500_000_000)}
    first["f16"]["tokens_per_second"] = 7.94
    first["q8_0"]["tokens_per_second"] = 12.64
    f16_flags = [True, True, True, False] + [False] * (1034 - 4)
    q8_flags = [True, False, False, False] + [False] * (1034 - 4)
    second = {"f16": result(f16_flags), "q8_0": result(q8_flags)}
    second["f16"]["tokens_per_second"] = 99.9
    second["q8_0"]["tokens_per_second"] = 1.0
    rows = make_table(first, second).splitlines()[2:4]
    assert "| 3.00 GB | 2.50 GB | 7.9 |" in rows[0]
    assert "3/1034 = " in rows[0] and "99.9" not in rows[0]
    assert "| 1.50 GB | 2.50 GB | 12.6 |" in rows[1]
    assert "1/1034 = " in rows[1] and "1.0" not in rows[1]
    assert rows[1].endswith("| -0.2 points (lost 2, gained 0, p = 0.500) |")


def test_precision_missing_in_the_second_run_is_shown_as_missing():
    table = make_table({"f16": result([True]), "q8_0": result([True])}, {"f16": result([True] * 1034)})
    assert "| q8_0 | no result in this run |" in table


def test_differences_count_other_text_and_changed_outcomes():
    results = {
        "f16": answers([("SELECT 1", True), ("SELECT 2", True), ("SELECT 3", False), ("SELECT 4", True)]),
        "q4_k_m": answers([("SELECT 1", True), ("SELECT two", True), ("SELECT three", True), ("SELECT four", False)]),
    }
    assert describe_differences(results) == (
        "- q4_k_m: 3 of 4 answers have another SQL text than f16. "
        "2 of them change the outcome: 1 lost, 1 gained, p = 1.000. "
        "With 2 such questions no split can fall below 0.05.\n"
    )


def test_differences_say_which_split_would_be_needed():
    f16 = answers([(f"SELECT {i}", True) for i in range(14)])
    q8_0 = answers([(f"SELECT {i} + 0", i >= 9) for i in range(14)])
    text = describe_differences({"f16": f16, "q8_0": q8_0})
    assert "14 of 14 answers have another SQL text than f16." in text
    assert "9 of them change the outcome: 9 lost, 0 gained, p = 0.004." in text
    assert "With 9 such questions the split would have to be at least 8 to 1 to fall below 0.05." in text


def test_agreement_looks_only_at_questions_in_both_runs():
    first = answers([("SELECT 1", True), ("SELECT 2", False)])
    second = answers([("SELECT 1", True), ("SELECT two", False), ("SELECT 3", True)])
    assert describe_agreement({"f16": first}, {"f16": second}) == (
        "- f16: 2 questions are in both runs. 1 got the same answer text, 2 got the same outcome.\n"
    )


def test_a_very_small_p_value_is_not_printed_as_zero():
    results = {"f16": result([True] * 20), "q4_k_m": result([False] * 20)}
    row = make_table(results).splitlines()[-1]
    assert row.endswith("| -100.0 points (lost 20, gained 0, p < 0.001) |")


def test_model_files_with_the_same_checksum():
    first, second = result([True]), result([True])
    first["model_sha256"] = second["model_sha256"] = "ab" * 32
    assert describe_model_files({"q4_k_m": first}, {"q4_k_m": second}) == (
        f"- q4_k_m: the same model file in both runs (SHA-256 {'ab' * 32}).\n"
    )


def test_model_files_with_different_checksums():
    first, second = result([True]), result([True])
    first["model_sha256"], second["model_sha256"] = "ab" * 32, "cd" * 32
    text = describe_model_files({"q4_k_m": first}, {"q4_k_m": second})
    assert text == f"- q4_k_m: different model files (SHA-256 {'ab' * 32} and {'cd' * 32}).\n"


def test_model_files_cannot_be_compared_without_a_checksum():
    second = result([True])
    second["model_sha256"] = "ab" * 32
    text = describe_model_files({"q4_k_m": result([True])}, {"q4_k_m": second})
    assert text == "- q4_k_m: cannot be compared, a run without checksum is involved.\n"


def test_model_files_only_for_precisions_in_both_runs():
    assert describe_model_files({"f16": result([True])}, {"q4_k_m": result([True])}) == ""


def _published(folder):
    """The four result files of one published run."""
    return {
        name: json.loads((Path(folder) / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("f16", "q8_0", "q5_k_m", "q4_k_m")
    }


def test_full_dev_accuracy_summary_rejects_a_200_question_file():
    # results/ is the speed run. It must not be summarized as the 1034-question accuracy.
    short = json.loads(Path("results/q4_k_m.json").read_text(encoding="utf-8"))
    assert short["questions"] == 200
    with pytest.raises(ValueError, match="needs 1034 questions, got 200"):
        full_dev_accuracy_summary(short)
    with pytest.raises(ValueError, match="needs 1034 questions, got 200"):
        make_table(_published("results-full-dev"), _published("results"))
    speed = _published("results")
    with pytest.raises(ValueError, match="needs 1034 questions, got 200"):
        make_table(speed, speed.copy())


def test_full_dev_accuracy_summary_keeps_the_published_counts():
    q4 = json.loads(Path("results-full-dev/q4_k_m.json").read_text(encoding="utf-8"))
    f16 = json.loads(Path("results-full-dev/f16.json").read_text(encoding="utf-8"))
    assert full_dev_accuracy_summary(q4) == {"correct": 614, "questions": 1034}
    assert full_dev_accuracy_summary(f16) == {"correct": 647, "questions": 1034}
    assert set(full_dev_accuracy_summary(q4)) == {"correct", "questions"}


def test_two_run_table_keeps_speed_and_accuracy_on_their_own_runs():
    table = make_table(_published("results"), _published("results-full-dev"))
    assert "647/1034" in table and "614/1034" in table
    assert "7.9" in table and "20.4" in table
    # Speeds recorded in the accuracy run are different and must not replace or average these.
    assert "16.3" not in table and "8.1" not in table and "13.7" not in table and "10.1" not in table


def test_one_run_table_still_accepts_the_200_question_file():
    short = json.loads(Path("results/f16.json").read_text(encoding="utf-8"))
    table = make_table({"f16": short})
    assert "118/200" in table
    assert "7.9" in table


def test_full_dev_accuracy_summary_rejects_a_short_answer_list():
    claimed = result([True] * 200)
    claimed["questions"] = 1034
    with pytest.raises(ValueError, match="needs 1034 answers, got 200"):
        full_dev_accuracy_summary(claimed)


def test_full_dev_accuracy_summary_rejects_a_file_without_answers():
    with pytest.raises(ValueError, match="needs 1034 answers, got 0"):
        full_dev_accuracy_summary({"questions": 1034, "correct": 614})


def test_full_dev_accuracy_summary_rejects_a_mismatched_correct_count():
    full = result([True] * 1034)
    full["correct"] = 1033
    with pytest.raises(ValueError, match="does not match the 1034 correct answers"):
        full_dev_accuracy_summary(full)
