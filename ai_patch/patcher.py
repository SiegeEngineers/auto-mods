"""Append the copy-research rules to an AI script."""
import logging
import re
from dataclasses import dataclass, field

from ai_patch import rules
from ai_patch.names import ALIASES
from ai_patch.ri_ids import RI_IDS

MARKER = '; ---- ai_patch: extra tech copies ----'
_END_SCRIPT = re.compile(r'^;=== END-SCRIPT ===.*$', re.MULTILINE)


@dataclass
class Options:
    caps: dict[str, int] = field(default_factory=lambda: dict(rules.DEFAULT_CAPS))
    eco_priority: bool = False
    eco_min_villagers: int = 10
    debug: bool = False


@dataclass
class Result:
    text: str
    rules_added: int
    techs_with_copies: int
    capped: dict[str, int]
    total_rules: int


def count_rules(text: str) -> int:
    """Number of top-level (defrule ...) forms; ignores comments and strings."""
    depth = n = i = 0
    size = len(text)
    while i < size:
        c = text[i]
        if c == ';':
            while i < size and text[i] not in '\r\n':
                i += 1
            continue
        if c == '"':
            i += 1
            while i < size and text[i] != '"':
                i += 1
        elif c == '(':
            if depth == 0 and text.startswith('(defrule', i):
                n += 1
            depth += 1
        elif c == ')':
            depth -= 1
        i += 1
    return n


def apply_caps(table: dict[int, list[int]], caps: dict[str, int],
               name_to_id: dict[str, int]) -> tuple[dict[int, list[int]], dict[str, int]]:
    """Limit how many levels (original + copies) are researched. Returns (new table, applied caps)."""
    out = {k: list(v) for k, v in table.items()}
    applied = {}
    for name, levels in caps.items():
        tid = name_to_id.get(name, RI_IDS.get(name, RI_IDS.get(ALIASES.get(name, ''))))
        if tid in out and len(out[tid]) > max(levels - 1, 0):
            out[tid] = out[tid][:max(levels - 1, 0)]
            applied[name] = levels
    return out, applied


def patch_text(text: str, table: dict[int, list[int]], name_to_id: dict[str, int],
               options: Options) -> Result:
    """Return the script with the rules inserted (before `;=== END-SCRIPT ===` if present,
    otherwise at the end). Only techs the script refers to by name get rules."""
    if MARKER in text:
        raise ValueError('this script is already patched')
    nl = '\r\n' if '\r\n' in text else '\n'
    known = set(name_to_id.values())

    capped_table, applied = apply_caps(table, options.caps, name_to_id)
    chunks = [rules.copy_rule(orig, copies) for orig, copies in sorted(capped_table.items())
              if orig in known and orig not in rules.AGE_IDS and copies]
    techs = len(chunks)

    if options.eco_priority:
        for name, conds in rules.ECO_TECHS:
            tid = RI_IDS.get(name)
            if tid is not None and tid in known:
                chunks.append(rules.eco_rule(tid, conds, options.eco_min_villagers))

    if options.debug:
        preferred = ('ri-loom', 'ri-wheelbarrow', 'ri-forging', 'ri-fletching', 'ri-double-bit-axe')
        probes = [(n, name_to_id[n], capped_table[name_to_id[n]][0]) for n in preferred
                  if name_to_id.get(n) in capped_table and capped_table[name_to_id[n]]][:3]
        chunks += rules.debug_rules(probes)

    block = ('\n' + MARKER + '\n' + '\n'.join(chunks) + '\n').replace('\n', nl)
    m = _END_SCRIPT.search(text)
    if m:
        new = text[:m.start()] + block.lstrip('\r\n') + nl + text[m.start():]
    else:
        new = text + ('' if text.endswith(('\n', '\r')) else nl) + block
    total = count_rules(new)
    logging.info(f'{len(chunks)} rules added ({techs} tech copy rules), script now has {total} rules')
    if total > 10000:
        logging.warning(f'the script now has {total} rules; scripts with more than 10000 rules have not been tested')
    return Result(new, len(chunks), techs, applied, total)

