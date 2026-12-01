"""Resolve AI tech constants (`ri-forging`, ...) to tech IDs."""
import re

from ai_patch.ri_ids import RI_IDS

# Names some AI scripts use for techs that the table above names differently.
ALIASES: dict[str, str] = {
    'ri-wheel-barrow': 'ri-wheelbarrow',
    'ri-scale-mail': 'ri-scale-mail-armor',
    'ri-chain-mail': 'ri-chain-mail-armor',
    'ri-plate-mail': 'ri-plate-mail-armor',
    'ri-scale-barding': 'ri-scale-barding-armor',
    'ri-chain-barding': 'ri-chain-barding-armor',
    'ri-plate-barding': 'ri-plate-barding-armor',
    'ri-crossbow': 'ri-crossbowman',
    'ri-heavy-camel': 'ri-heavy-camel-rider',
}

_RI_NAME = re.compile(r'(?<![\w-])ri-[\w-]+')
_DEFCONST = re.compile(r'\(defconst (ri-[\w-]+) (\d+)\)')
_ANY_DEFCONST = re.compile(r'\(defconst ri-[\w-]+[^)]*\)')


def normalize(name: str) -> str:
    """'ri-double-bit-axe' / 'Double Bit Axe' / 'Double-Bit Axe' -> 'doublebitaxe'"""
    name = name.lower().removeprefix('ri-')
    return re.sub(r'[^a-z0-9]', '', name)


def referenced_names(text: str) -> set[str]:
    """Every `ri-*` identifier the script actually uses. Names that are only declared with
    (defconst ...) don't count: full AI scripts declare hundreds of constants they never use."""
    return set(_RI_NAME.findall(_ANY_DEFCONST.sub('', text)))


def file_constants(text: str) -> dict[str, int]:
    """`(defconst ri-foo 123)` definitions inside a script."""
    return {m.group(1): int(m.group(2)) for m in _DEFCONST.finditer(text)}


def build_dat_index(techs, candidate_ids) -> dict[str, list[int]]:
    """Normalized DAT tech name -> tech IDs, restricted to `candidate_ids` (the duplicated techs)."""
    index: dict[str, list[int]] = {}
    for i in candidate_ids:
        name = getattr(techs[i], 'name', '') or ''
        if isinstance(name, bytes):
            name = name.decode('latin-1')
        key = normalize(name.strip('\x00 '))
        if key:
            index.setdefault(key, []).append(i)
    return index


def resolve(names, file_consts: dict[str, int] | None = None,
            overrides: dict[str, int] | None = None,
            dat_index: dict[str, list[int]] | None = None) -> tuple[dict[str, int], dict[str, str], list[str]]:
    """Map names to IDs. Returns (name -> id, name -> where it was resolved, unresolved names).

    Order: explicit overrides, constants defined in the script, the built-in table (+aliases),
    then an unambiguous match against the DAT's tech names.
    """
    ids: dict[str, int] = {}
    how: dict[str, str] = {}
    unresolved: list[str] = []
    for name in sorted(names):
        if overrides and name in overrides:
            ids[name], how[name] = overrides[name], 'override'
        elif file_consts and name in file_consts:
            ids[name], how[name] = file_consts[name], 'script constant'
        elif name in RI_IDS:
            ids[name], how[name] = RI_IDS[name], 'table'
        elif ALIASES.get(name) in RI_IDS:
            ids[name], how[name] = RI_IDS[ALIASES[name]], 'table alias'
        elif dat_index and len(dat_index.get(normalize(name), [])) == 1:
            ids[name], how[name] = dat_index[normalize(name)][0], 'DAT name'
        else:
            unresolved.append(name)
    return ids, how, unresolved
