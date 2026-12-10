"""Advent of Code 2026, Day 8: Word Pass (Part 1).

Grow a sequence of letters from its seed one step at a time: on step N, the
N characters starting at the Nth character are appended in reverse order.
Stop as soon as the sequence reaches the end of the requested password, then
print the password.
"""

import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

INPUT_PATH = Path(__file__).resolve().parent / "input.txt"
SEED = "Seed"
PASSWORD_START = "Password start"
PASSWORD_LENGTH = "Password length"
PARAMETER_NAMES = (SEED, PASSWORD_START, PASSWORD_LENGTH)
INTEGER_PATTERN = re.compile(r"[+-]?[0-9]+")


class Parameters(NamedTuple):
    """The seed, and the password's one-based start position and its length."""

    seed: str
    password_start: int
    password_length: int


def parse_seed(text: str) -> str:
    """Check that the seed is one or more ASCII letters, and return it unchanged."""
    if not text:
        raise ValueError("the seed is empty")
    if not (text.isascii() and text.isalpha()):
        raise ValueError(f"the seed must contain only the letters a to z or A to Z, got {text!r}")
    return text


def parse_positive_integer(name: str, text: str) -> int:
    """Parse a whole number of ASCII digits with an optional sign, which must be at least 1."""
    if not INTEGER_PATTERN.fullmatch(text):
        raise ValueError(f"{name} must be a whole number, got {text!r}")
    value = int(text)
    if value < 1:
        raise ValueError(f"{name} must be at least 1, got {value}")
    return value


def parse_parameters(text: str) -> Parameters:
    """Read the three 'Name: value' lines, in any order, ignoring blank lines.

    Raises ValueError, naming the line where possible, for a malformed line,
    an unknown or repeated parameter, an invalid value, a missing parameter
    or an input without parameters.
    """
    values: dict[str, str | int] = {}
    given_on: dict[str, int] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            name, separator, value_text = line.partition(":")
            name, value_text = name.strip(), value_text.strip()
            if not separator:
                raise ValueError("expected 'Name: value'")
            if name not in PARAMETER_NAMES:
                raise ValueError(f"unknown parameter {name!r}; expected {', '.join(PARAMETER_NAMES)}")
            if name in given_on:
                raise ValueError(f"{name} is already given on line {given_on[name]}")
            values[name] = parse_seed(value_text) if name == SEED else parse_positive_integer(name, value_text)
            given_on[name] = line_number
        except ValueError as error:
            raise ValueError(f"line {line_number}: {error}") from None
    if not values:
        raise ValueError("the input contains no parameters")
    missing = [name for name in PARAMETER_NAMES if name not in values]
    if missing:
        raise ValueError(f"missing {', '.join(missing)}")
    return Parameters(str(values[SEED]), int(values[PASSWORD_START]), int(values[PASSWORD_LENGTH]))


def required_length(password_start: int, password_length: int) -> int:
    """Return the one-based position of the password's last character."""
    return password_start + password_length - 1


def append_step(sequence: list[str], step: int) -> None:
    """Perform step N in place: append the N characters from one-based position N, reversed.

    The segment is copied before anything is appended, so it always comes
    from the sequence as it was before this step. Raises ValueError if the
    sequence is too short to supply all N characters, which, starting from a
    seed, can only happen with a one-character seed.
    """
    start = step - 1
    end = start + step
    if end > len(sequence):
        raise ValueError(f"step {step} needs characters {step} to {end}, but the sequence has only {len(sequence)}")
    segment = sequence[start:end]
    sequence.extend(reversed(segment))


def generate_sequence(seed: str, minimum_length: int) -> tuple[list[str], int]:
    """Extend the seed step by step until it has at least minimum_length characters.

    Returns a new list of the characters and the number of steps performed.
    No step is performed once the sequence is long enough, including when the
    seed already is.
    """
    sequence = list(seed)
    step = 1
    while len(sequence) < minimum_length:
        append_step(sequence, step)
        step += 1
    return sequence, step - 1


def extract_password(sequence: Sequence[str], password_start: int, password_length: int) -> str:
    """Return password_length characters starting at the one-based position password_start."""
    if password_start < 1 or password_length < 1:
        raise ValueError("the password start and length must both be at least 1")
    start = password_start - 1
    end = start + password_length
    if end > len(sequence):
        raise ValueError(f"the password ends at position {end}, but the sequence has only {len(sequence)} characters")
    return "".join(sequence[start:end])


def find_password(parameters: Parameters) -> str:
    """Generate just enough of the sequence, then read the password from it."""
    last_position = required_length(parameters.password_start, parameters.password_length)
    sequence, _ = generate_sequence(parameters.seed, last_position)
    return extract_password(sequence, parameters.password_start, parameters.password_length)


def main() -> int:
    """Solve for input.txt, print the password, and return an exit code."""
    try:
        password = find_password(parse_parameters(INPUT_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(password)
    return 0


if __name__ == "__main__":
    sys.exit(main())
