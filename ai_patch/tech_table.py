"""Work out which tech IDs the duplicate_techs mod created for each original tech."""
import logging
from typing import Callable, Sequence


def table_from_original(selected: Sequence[int], n_techs: int, count: int) -> dict[int, list[int]]:
    """The mod appends `count` copies per selected tech, in order, after the n_techs originals.

    `selected` is duplicate_techs.techs_to_duplicate(dat) evaluated on the unmodded DAT,
    n_techs its len(techs).
    """
    return {tech: [n_techs + j * count + k for k in range(count)] for j, tech in enumerate(selected)}


def infer_tail(techs: Sequence, count: int, eligible: Callable[[int], bool]) -> tuple[int, dict[int, list[int]]]:
    """Recover the table from an already-modded DAT.

    Walks backwards from the end in blocks of `count` identical techs, each equal to an earlier
    eligible tech (the highest such index below the previous match). Returns (original tech
    count, table).
    """
    table: dict[int, list[int]] = {}
    end = len(techs)
    prev_orig = None
    while end - count >= 0:
        start = end - count
        block = techs[start:end]
        if any(t != block[0] for t in block[1:]):
            break
        limit = start if prev_orig is None else min(start, prev_orig)
        orig = next((i for i in range(limit - 1, -1, -1) if eligible(i) and techs[i] == block[0]), None)
        if orig is None:
            break
        table[orig] = list(range(start, end))
        prev_orig = orig
        end = start
    return end, table


def verify(table: dict[int, list[int]], original, modded) -> list[str]:
    """Compare a table computed from the original DAT with the mod's output DAT."""
    problems = []
    expected = len(original.techs) + sum(len(c) for c in table.values())
    if len(modded.techs) != expected:
        problems.append(f'modded DAT has {len(modded.techs)} techs, expected {expected}')
    for orig, copies in table.items():
        for c in copies:
            if c >= len(modded.techs) or modded.techs[c].name != original.techs[orig].name:
                problems.append(f'tech {c} is not a copy of tech {orig}')
                break
    logging.info(f'verification found {len(problems)} problem(s)')
    return problems
