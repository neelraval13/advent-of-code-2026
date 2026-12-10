"""Advent of Code 2026, Day 8: Word Pass (Part 2).

The password now starts 100 trillion positions further on, far beyond any
sequence that could be built. Every appended character is a copy of an
earlier one, so each password character is traced backwards, one creation
step at a time, until it lands in the seed. The extended sequence is never
generated.
"""

import sys
from collections.abc import Iterator
from math import isqrt

from part1 import INPUT_PATH, Parameters, parse_parameters

PASSWORD_START_OFFSET = 100_000_000_000_000


def find_creation_step(position: int, seed_length: int) -> int:
    """Return the step n that appended a position beyond the seed: the n with L(n - 1) < position <= L(n).

    L(n) = seed_length + n(n + 1)/2. With exact integer square roots, the
    largest k with k(k + 1)/2 <= distance is found first; the creation step
    is k itself if the position is the last one appended by step k, and k + 1
    otherwise.
    """
    distance = position - seed_length
    step = (isqrt(8 * distance + 1) - 1) // 2
    if step * (step + 1) // 2 < distance:
        step += 1
    return step


def source_position(position: int, seed_length: int) -> int:
    """Return the earlier position that the character at a position beyond the seed was copied from.

    Step n appends positions n to 2n - 1 in reverse order, so its first
    appended character comes from 2n - 1 and its last from n.
    """
    step = find_creation_step(position, seed_length)
    previous_length = seed_length + step * (step - 1) // 2
    offset = position - previous_length
    return 2 * step - offset


def check_position(position: int, seed_length: int) -> None:
    """Raise ValueError unless the position exists in the sequence grown from a seed of this length.

    A one-character seed can only complete step 1: step 2 would need
    positions 2 and 3 while only 2 exist, so no position beyond 2 is ever
    created. This matches Part 1, which refuses the same requests.
    """
    if seed_length < 1:
        raise ValueError("the seed is empty")
    if position < 1:
        raise ValueError(f"positions start at 1, got {position}")
    if seed_length == 1 and position > 2:
        raise ValueError(
            f"position {position} is never created: with a one-character seed, "
            "step 2 needs characters 2 to 3, but the sequence has only 2"
        )


def backward_trace(position: int, seed_length: int) -> Iterator[int]:
    """Yield position, then each earlier position its character was copied from, ending inside the seed.

    Each position beyond the seed is replaced by the position it was copied
    from. Only the current position is held, so following a trace needs a
    fixed number of integers however many steps it takes. Raises ValueError,
    when iteration starts, for a position that does not exist.
    """
    check_position(position, seed_length)
    yield position
    while position > seed_length:
        position = source_position(position, seed_length)
        yield position


def trace_to_seed(position: int, seed_length: int) -> list[int]:
    """Return the whole backward trace as a list, starting with position itself; for diagnostics and tests."""
    return list(backward_trace(position, seed_length))


def seed_position(position: int, seed_length: int) -> int:
    """Return the seed position that the character at position was ultimately copied from."""
    for origin in backward_trace(position, seed_length):
        pass
    return origin


def character_at(seed: str, position: int) -> str:
    """Return the character at a one-based position of the sequence grown from seed, without generating it."""
    return seed[seed_position(position, len(seed)) - 1]


def retrieve_password(seed: str, password_start: int, password_length: int) -> str:
    """Return the password_length characters from the one-based position password_start, each traced on its own.

    No offset is applied here, so this works for any actual position,
    including the small ones that Part 1 can also reach.
    """
    if password_start < 1 or password_length < 1:
        raise ValueError("the password start and length must both be at least 1")
    return "".join(
        character_at(seed, position) for position in range(password_start, password_start + password_length)
    )


def find_offset_password(parameters: Parameters) -> str:
    """Apply Part 2's start offset, once, and retrieve the password from the shifted position."""
    return retrieve_password(
        parameters.seed, parameters.password_start + PASSWORD_START_OFFSET, parameters.password_length
    )


def main() -> int:
    """Solve for input.txt, print the password, and return an exit code."""
    try:
        password = find_offset_password(parse_parameters(INPUT_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(password)
    return 0


if __name__ == "__main__":
    sys.exit(main())
