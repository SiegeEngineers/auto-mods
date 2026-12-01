"""Generate the AI script rules (plain text, '\\n' line endings)."""

AGE_IDS = frozenset({101, 102, 103, 104})

# Techs the AI is allowed to research this many levels of (original + copies).
# Building HP techs multiply HP, so many levels push e.g. a castle past the 32767 HP limit and it
# is destroyed; Hand Cart's villager speed bonus outruns what villagers can build.
DEFAULT_CAPS: dict[str, int] = {
    'ri-masonry': 4,
    'ri-architecture': 4,
    'ri-hoardings': 4,
    'ri-fortified-wall': 4,
    'ri-hand-cart': 5,
}

# Constants used by the eco rules, as numbers so they work in AI scripts that don't define names.
BUILDING_LUMBER_CAMP, BUILDING_MINING_CAMP, BUILDING_MILL = 562, 584, 68
VILLAGER, VILLAGER_FARMER, VILLAGER_STONE, VILLAGER_WOOD, VILLAGER_GOLD = 83, 975, 980, 979, 981

_WOOD = [('building-type-count', BUILDING_LUMBER_CAMP, '> 0'), ('unit-type-count-total', VILLAGER_WOOD, '>= 4')]
_GOLD = [('building-type-count', BUILDING_MINING_CAMP, '> 0'), ('unit-type-count-total', VILLAGER_GOLD, '>= 3')]
_STONE = [('building-type-count', BUILDING_MINING_CAMP, '> 0'), ('unit-type-count-total', VILLAGER_STONE, '>= 3')]
_FARM = [('building-type-count', BUILDING_MILL, '> 0'), ('unit-type-count-total', VILLAGER_FARMER, '>= 4')]

ECO_TECHS: list[tuple[str, list[tuple[str, int, str]] | None]] = [
    ('ri-double-bit-axe', _WOOD), ('ri-bow-saw', _WOOD), ('ri-two-man-saw', _WOOD),
    ('ri-gold-mining', _GOLD), ('ri-gold-shaft-mining', _GOLD),
    ('ri-stone-mining', _STONE), ('ri-stone-shaft-mining', _STONE),
    ('ri-horse-collar', _FARM), ('ri-heavy-plow', _FARM), ('ri-crop-rotation', _FARM),
    ('ri-wheelbarrow', None), ('ri-hand-cart', None),   # None: just a minimum villager count
]


def or_tree(conds: list[str], col: int = 0) -> str:
    """AoE2 scripts only allow (or A B) with exactly two operands, so nest them in a balanced
    tree, and wrap lines: the game's parser dislikes very long lines."""
    if len(conds) == 1:
        return conds[0]
    mid = len(conds) // 2
    left = or_tree(conds[:mid], col + 4)
    right = or_tree(conds[mid:], col + 4)
    return f'(or {left}\n\t{" " * (col + 4)}{right})'


def copy_rule(orig: int, copies: list[int]) -> str:
    """When `orig` is complete, research every copy that can currently be researched.

    up-research on a copy that can't be researched right now does nothing, so one rule per tech is
    enough (keeps the rule count low); it keeps firing until all copies are done.
    """
    cond = or_tree([f'(up-can-research 0 c: {c})' for c in copies])
    acts = '\n'.join(f'\t(up-research 0 c: {c})' for c in copies)
    return (f'(defrule\n\t(up-research-status c: {orig} c:== research-complete)\n\t{cond}\n=>\n{acts}\n)')


def eco_rule(tech_id: int, conds: list[tuple[str, int, str]] | None, min_villagers: int) -> str:
    facts = [f'(unit-type-count-total {VILLAGER} c:>= {min_villagers})'] if conds is None else \
        [f'({fact} {const} c:{test})' for fact, const, test in conds]
    body = '\n'.join(f'\t{f}' for f in facts)
    return (f'(defrule\n\t(up-research-status c: {tech_id} c:== research-available)\n{body}\n'
            f'\t(up-can-research 0 c: {tech_id})\n=>\n\t(up-research 0 c: {tech_id})\n)')


def debug_rules(probes: list[tuple[str, int, int]]) -> list[str]:
    """Chat diagnostics: a 'patch is running' canary plus the research status (0 unavailable,
    1 available, 2 pending, 3 complete) of the original and first copy of a few techs.

    probes: (label, original id, first copy id)
    """
    def rule(conds: list[str], msg: str) -> str:
        c = ''.join(f'\n\t{x}' for x in conds)
        return f'(defrule{c}\n=>\n\t(chat-to-all "{msg}")\n)'

    rules = [rule(['(game-time >= 30)', '(game-time < 32)'], 'ai_patch: rules are running')]
    for label, orig, copy in probes:
        for t in (480, 900):
            window = [f'(game-time >= {t})', f'(game-time < {t + 2})']
            for which, tid in (('original', orig), ('copy 1', copy)):
                for status in range(4):
                    rules.append(rule(window + [f'(up-research-status c: {tid} c:== {status})'],
                                      f'ai_patch t={t} {label} {which} status={status}'))
    return rules
