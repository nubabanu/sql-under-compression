# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Zuhal Karadavut

"""Cut the answer of the model down to one SQL statement."""

import re
import sqlite3

# The start of a ``` code block, with an optional language tag such as "sql" or "sqlite3".
FENCE_START = r"```(?:[a-zA-Z0-9_+-]*[ \t]*\r?\n)?"
CODE_BLOCK = re.compile(FENCE_START + r"(.*?)```", re.DOTALL)
_SQL_COMMENT = r"(?:/\*[\s\S]*?\*/|--[^\n]*\n)"
_OPT_GAP = rf"(?>\s*(?:{_SQL_COMMENT}\s*)*)"
_REQ_GAP = rf"(?>\s+(?:{_SQL_COMMENT}\s*)*|(?:{_SQL_COMMENT}\s*)+)"
CTE_START = re.compile(
    rf"\bwith{_REQ_GAP}(?:recursive{_REQ_GAP})?"
    rf"(?:\w+|\"[^\"]+\"|'[^']+'|`[^`]+`|\[[^\]]+\])"
    rf"{_OPT_GAP}(?:\([^)]*\){_OPT_GAP})?"
    rf"as(?:{_REQ_GAP}(?:not{_REQ_GAP})?materialized)?{_OPT_GAP}\(",
    re.IGNORECASE,
)
SELECT_WORD = re.compile(r"\bselect\b", re.IGNORECASE)


def extract_sql(answer: str) -> str:
    """Return the first SQL statement in `answer`, or "" if there is none.

    Models often wrap the query in a ```sql code block, write a sentence
    before it, or add an explanation after it. This removes all of that.
    """
    block = CODE_BLOCK.search(answer)
    text = block.group(1) if block else re.sub(FENCE_START, "", answer)
    text = text.strip()

    # A query starts with SELECT, or with WITH <name> AS (...) if it defines a CTE first.
    candidates = [match.start() for pattern in (CTE_START, SELECT_WORD) if (match := pattern.search(text))]
    if not candidates:
        return ""
    text = text[min(candidates) :]

    # Cut at the first semicolon that really ends a statement.
    # A semicolon inside quotes does not end it.
    for position, character in enumerate(text):
        if character == ";" and sqlite3.complete_statement(text[: position + 1]):
            return text[:position].strip()
    return text.strip()
