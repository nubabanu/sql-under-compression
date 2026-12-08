# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Zuhal Karadavut

from sqlbench.order import (
    HEADER,
    compare,
    describe_machines,
    describe_model_file,
    describe_reading,
    order_row,
    other_predecessor,
    same_relative_order,
    start_of_prompt,
    weights,
)


def run(rows, reset=False):
    """A result file like evaluate.py writes it: (index, answer, correct, seconds, prompt tokens read) per question."""
    return {
        "questions": len(rows),
        "correct": sum(correct for _, _, correct, _, _ in rows),
        "settings": {"threads": 2, "reset_before_every_question": reset},
        "runner": {"cpu_model": "Test CPU", "cpu_count": 4},
        "per_question": [
            {"index": index, "answer": answer, "correct": correct, "seconds": seconds, "prompt_tokens_read": read}
            for index, answer, correct, seconds, read in rows
        ],
    }


# Questions 2 and 5 alone, and inside the run of questions 1 to 5.
ALONE = run([(2, "SELECT b", True, 2.0, 300), (5, "SELECT e", False, 3.0, 20)])
INSIDE = run(
    [
        (1, "SELECT a", True, 1.0, 300),
        (2, "SELECT b", True, 1.0, 10),
        (3, "SELECT c", False, 1.0, 10),
        (4, "SELECT d", True, 1.0, 10),
        (5, "SELECT e2", True, 2.0, 16),
    ]
)


def test_compare_counts_only_the_questions_both_runs_asked():
    assert compare(ALONE, INSIDE) == {
        "shared": 2,
        "other_text": 1,
        "other_outcome": 1,
        "read_differently": 2,
        "other_text_read_differently": 1,
    }


def test_an_answer_read_the_same_way_is_not_counted_as_read_differently():
    alone = run([(5, "SELECT x", True, 1.0, 15)])
    inside = run([(4, "SELECT d", True, 1.0, 10), (5, "SELECT y", True, 1.0, 15)])
    counts = compare(alone, inside)
    assert counts["other_text"] == 1
    assert counts["read_differently"] == 0
    assert counts["other_text_read_differently"] == 0


def test_identical_runs_differ_nowhere():
    counts = compare(INSIDE, INSIDE)
    assert counts["other_text"] == counts["other_outcome"] == counts["read_differently"] == 0


def test_predecessors_differ_where_questions_were_left_out():
    # Alone, question 2 comes first and 5 comes after 2. Inside, 2 comes after 1 and 5 after 4.
    assert other_predecessor(ALONE, INSIDE) == 2
    consecutive = run([(3, "x", True, 1.0, 1), (4, "y", True, 1.0, 1)])
    # 4 comes after 3 in both runs; 3 comes first alone and after 2 inside.
    assert other_predecessor(consecutive, INSIDE) == 1


def test_relative_order_of_the_shared_questions():
    assert same_relative_order(ALONE, INSIDE)
    reversed_run = run([(5, "SELECT e", False, 3.0, 20), (2, "SELECT b", True, 2.0, 300)])
    assert not same_relative_order(reversed_run, INSIDE)


def test_weights_from_the_load_log():
    mapped = "load_tensors:   CPU_Mapped model buffer size =   927.31 MiB\n"
    repack = "load_tensors:   CPU_REPACK model buffer size =   596.53 MiB\n"
    assert weights(mapped + repack) == "repacked"
    assert weights(mapped) == "not repacked"
    assert weights("") == "no load log"


def test_start_of_prompt_follows_the_reset_setting():
    assert start_of_prompt(run([], reset=True)) == "read in full"
    assert start_of_prompt(run([])) == "reused"
    assert start_of_prompt({"settings": {"threads": 2}}) == "reused"  # a published run, before the setting existed


def test_row_shows_counts_accuracy_and_means_on_the_shared_questions():
    row = order_row("baseline", ALONE, INSIDE, "repacked", "repacked")
    assert row == "| baseline | reused | repacked | 1 of 2 | 1 of 2 | 1 / 2 | 4 of 5 | 2.5 / 1.5 | 160 / 13 |"
    assert len(row.split("|")) == len(HEADER.splitlines()[0].split("|"))


def test_row_shows_both_values_when_the_two_runs_differ_in_a_setting():
    inside = run([(2, "SELECT b", True, 1.0, 10), (5, "SELECT e", False, 1.0, 10)], reset=True)
    row = order_row("mixed", ALONE, inside, "repacked", "not repacked")
    assert "| reused / read in full | repacked / not repacked |" in row


def test_reading_line_relates_other_texts_to_prompts_read_differently():
    assert describe_reading("baseline", ALONE, INSIDE) == (
        "- baseline: 2 of 2 prompts were read with another number of tokens in the two orders. "
        "1 of the 1 answers with another text are among them.\n"
    )


def test_model_file_line_when_all_runs_used_one_file():
    one, two = run([]), run([])
    one["model_sha256"] = two["model_sha256"] = "ab" * 32
    assert describe_model_file({"baseline-200": one, "reset-200": two}) == (
        f"- All 2 runs used the same model file, SHA-256 {'ab' * 32}.\n"
    )


def test_model_file_lines_when_the_files_differ_or_a_checksum_is_missing():
    one, two = run([]), run([])
    one["model_sha256"] = "ab" * 32
    assert describe_model_file({"baseline-200": one, "reset-200": two}) == (
        f"- baseline-200: SHA-256 {'ab' * 32}\n- reset-200: SHA-256 None\n"
    )


def test_machine_lines_name_cpu_and_threads():
    assert describe_machines({"baseline-200": run([])}) == "- baseline-200: Test CPU, 4 vCPU, 2 threads\n"
