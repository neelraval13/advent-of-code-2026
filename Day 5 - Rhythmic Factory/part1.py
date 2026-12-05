"""Advent of Code 2026, Day 5: Rhythmic Factory (Part 1).

Find every number the display can show after at most three button presses,
starting from 0, and print their sum.
"""

import sys
from pathlib import Path
from typing import NamedTuple

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
MAX_PRESSES = 3

APPEND = "append"
MULTIPLY = "multiply"
DIVIDE = "divide"
REPLACE = "replace"
OCTAL = "octal"
BACKSPACE = "backspace"


class Operation(NamedTuple):
    """One parsed button. Fields a kind does not use keep their defaults."""

    kind: str
    number: int = 0
    pattern: str = ""
    replacement: str = ""


def extract_button_labels(text: str) -> list[str]:
    """Return the contents of each bracket pair, in order.

    Only whitespace may appear between buttons. Raises ValueError for an
    unmatched or nested bracket, any other character outside brackets, an
    empty bracket pair, or input without buttons.
    """
    labels: list[str] = []
    current_label: list[str] | None = None
    for position, character in enumerate(text, start=1):
        if current_label is None:
            if character == "[":
                current_label = []
            elif character == "]":
                raise ValueError(f"position {position}: ']' has no matching '['")
            elif not character.isspace():
                raise ValueError(
                    f"position {position}: unexpected {character!r} outside brackets"
                )
        elif character == "[":
            raise ValueError(f"position {position}: '[' inside another bracket")
        elif character == "]":
            if not current_label:
                raise ValueError(f"position {position}: empty brackets")
            labels.append("".join(current_label))
            current_label = None
        else:
            current_label.append(character)
    if current_label is not None:
        raise ValueError("the last '[' is never closed")
    if not labels:
        raise ValueError("the input contains no buttons")
    return labels


def is_digits(text: str) -> bool:
    """Return whether text is one or more ASCII digits."""
    return text.isascii() and text.isdigit()


def parse_number(text: str) -> int:
    """Parse a non-negative whole number written without leading zeros."""
    if not is_digits(text):
        raise ValueError(f"expected a non-negative whole number, got {text!r}")
    if len(text) > 1 and text.startswith("0"):
        raise ValueError(f"the number {text!r} has a leading zero")
    return int(text)


def parse_operation(label: str) -> Operation:
    """Convert the contents of one bracket pair into an operation."""
    if label == "oct":
        return Operation(OCTAL)
    if label == "bksp":
        return Operation(BACKSPACE)
    if label.startswith("*"):
        return Operation(MULTIPLY, number=parse_number(label[1:]))
    if label.startswith("/"):
        divisor = parse_number(label[1:])
        if divisor == 0:
            raise ValueError("division by zero")
        return Operation(DIVIDE, number=divisor)
    if "->" in label:
        pattern, _, replacement = label.partition("->")
        if not (is_digits(pattern) and is_digits(replacement)):
            raise ValueError("a replacement needs digits on both sides of '->'")
        return Operation(REPLACE, pattern=pattern, replacement=replacement)
    if is_digits(label):
        return Operation(APPEND, number=parse_number(label))
    raise ValueError("unsupported operation")


def parse_operations(text: str) -> list[Operation]:
    """Parse every button in the input, naming the button in any error."""
    operations: list[Operation] = []
    for button_number, label in enumerate(extract_button_labels(text), start=1):
        try:
            operations.append(parse_operation(label))
        except ValueError as error:
            raise ValueError(f"button {button_number} [{label}]: {error}") from None
    return operations


def apply_operation(operation: Operation, value: int) -> int:
    """Return the displayed value after pressing one button."""
    if operation.kind == APPEND:
        return operation.number if value == 0 else int(f"{value}{operation.number}")
    if operation.kind == MULTIPLY:
        return value * operation.number
    if operation.kind == DIVIDE:
        return value // operation.number
    if operation.kind == REPLACE:
        # int() drops any leading zeros the replacement creates.
        return int(str(value).replace(operation.pattern, operation.replacement))
    if operation.kind == OCTAL:
        return int(format(value, "o"))
    if operation.kind == BACKSPACE:
        return value // 10
    raise ValueError(f"unknown operation kind {operation.kind!r}")


def reachable_values(operations: list[Operation], max_presses: int = MAX_PRESSES) -> set[int]:
    """Return every value shown after 0 to max_presses presses, starting from 0.

    Each round presses every button from every value reached in the previous
    round. Values are kept in sets, so a value reached by several sequences
    in the same round is expanded only once.
    """
    current_states = {0}
    all_reachable = {0}
    for _ in range(max_presses):
        next_states: set[int] = set()
        for value in current_states:
            for operation in operations:
                next_states.add(apply_operation(operation, value))
        all_reachable |= next_states
        current_states = next_states
    return all_reachable


def sum_reachable_values(operations: list[Operation]) -> int:
    """Return the sum of the distinct values reachable within MAX_PRESSES."""
    return sum(reachable_values(operations))


def main() -> int:
    """Solve for input.txt, print the result, and return an exit code."""
    try:
        operations = parse_operations(INPUT_PATH.read_text(encoding="utf-8"))
        result = sum_reachable_values(operations)
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
