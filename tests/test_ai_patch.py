import re

import pytest

from ai_patch import names, rules, tech_table
from ai_patch.patcher import MARKER, Options, count_rules, patch_text

AI = (
    '; test ai\r\n'
    '(defconst ri-forging 67)\r\n'
    '(defrule\r\n\t(true)\r\n=>\r\n\t(research ri-forging)\r\n\t(research ri-masonry)\r\n)\r\n'
    '(defrule\r\n\t(true)\r\n=>\r\n\t(research ri-hand-cart)\r\n\t(research ri-feudal-age)\r\n)\r\n'
    ';=== END-SCRIPT ===\r\n'
)


def parse(text, pos=0):
    """Tiny s-expression parser (comments and strings skipped) to check balance and `or` arity."""
    items, tok, j = [], '', pos + 1
    while True:
        c = text[j]
        if c == '(':
            sub, j = parse(text, j)
            items.append(sub)
            continue
        if c == ')':
            if tok:
                items.append(tok)
            return items, j + 1
        if c == ';':
            while text[j] != '\n':
                j += 1
        elif c.isspace():
            if tok:
                items.append(tok)
                tok = ''
        else:
            tok += c
        j += 1


def all_ors(node):
    if isinstance(node, list):
        if node and node[0] == 'or':
            yield node
        for child in node:
            yield from all_ors(child)


@pytest.mark.parametrize('n', range(1, 12))
def test_or_tree_is_binary_and_balanced(n):
    conds = [f'(up-can-research 0 c: {i})' for i in range(n)]
    tree = rules.or_tree(conds)
    assert tree.count('(') == tree.count(')')
    parsed, _ = parse('(' + tree + ')')
    assert all(len(node) == 3 for node in all_ors(parsed))
    assert all(len(line) < 100 for line in tree.split('\n'))


def test_table_from_original():
    assert tech_table.table_from_original([5, 9], 100, 2) == {5: [100, 101], 9: [102, 103]}


def test_infer_tail_round_trip_with_placeholder_trap():
    originals = [('t', i) for i in range(12)]
    originals[10] = originals[11] = ('placeholder', 0)
    selected = [2, 5, 6]
    modded = list(originals)
    for i in selected:
        modded += [originals[i]] * 3
    n, table = tech_table.infer_tail(modded, 3, lambda i: i in selected)
    assert n == 12
    assert table == tech_table.table_from_original(selected, 12, 3)


def test_resolve_order():
    consts = {'ri-forging': 1}
    ids, how, unresolved = names.resolve(
        {'ri-forging', 'ri-wheel-barrow', 'ri-masonry', 'ri-cartography', 'ri-nonsense'},
        consts, overrides={'ri-masonry': 7}, dat_index={'cartography': [123]})
    assert ids == {'ri-forging': 1, 'ri-wheel-barrow': 213, 'ri-masonry': 7, 'ri-cartography': 123}
    assert how['ri-forging'] == 'script constant' and how['ri-cartography'] == 'DAT name'
    assert unresolved == ['ri-nonsense']


def test_resolve_ignores_ambiguous_dat_names():
    _, _, unresolved = names.resolve({'ri-cartography'}, dat_index={'cartography': [1, 2]})
    assert unresolved == ['ri-cartography']


def patch(text=AI, **kw):
    ids, _, _ = names.resolve(names.referenced_names(text), names.file_constants(text))
    table = {67: [1000, 1001, 1002, 1003], 50: [2000, 2001, 2002, 2003, 2004, 2005],
             249: [3000, 3001, 3002, 3003, 3004, 3005, 3006, 3007], 101: [4000]}
    return patch_text(text, table, ids, Options(**kw))


def test_patch_inserts_before_end_marker_and_keeps_everything_else():
    r = patch()
    assert r.text.startswith(AI[:AI.index(';=== END-SCRIPT')])
    assert r.text.endswith(';=== END-SCRIPT ===\r\n')
    assert MARKER in r.text
    assert '\n' not in r.text.replace('\r\n', '')          # line endings stay CRLF
    parsed, _ = parse('(' + r.text + ')')                  # parens balanced overall
    assert all(len(node) == 3 for node in all_ors(parsed))
    assert count_rules(r.text) == count_rules(AI) + r.rules_added


def test_patch_skips_ages_and_unreferenced_techs():
    r = patch()
    assert '4000' not in r.text                            # age (101) never copied
    assert r.techs_with_copies == 3                        # forging, masonry, hand cart


def test_default_caps_limit_levels():
    r = patch()
    assert r.capped == {'ri-masonry': 4, 'ri-hand-cart': 5}
    assert '2002' in r.text and '2003' not in r.text       # masonry: 4 levels = original + 3 copies
    assert '3003' in r.text and '3004' not in r.text       # hand cart: 5 levels = original + 4 copies
    assert '1003' in r.text                                # forging uncapped


def test_no_caps_and_custom_cap():
    assert '2005' in patch(caps={}).text
    capped = patch(caps={'ri-forging': 2}).text            # 2 levels = original + 1 copy
    assert '1000' in capped and '1001' not in capped


def test_patch_refuses_twice():
    with pytest.raises(ValueError):
        patch(patch().text)


def test_without_end_marker_appends():
    text = AI.replace(';=== END-SCRIPT ===\r\n', '')
    r = patch(text)
    assert r.text.startswith(text) and MARKER in r.text


def test_lf_files_stay_lf():
    r = patch(AI.replace('\r\n', '\n'))
    assert '\r' not in r.text


def test_eco_rules_only_for_known_techs():
    text = AI.replace('(research ri-feudal-age)', '(research ri-double-bit-axe)')
    r = patch(text, eco_priority=True)
    assert 'c: 202 c:== research-available' in r.text      # double-bit axe is referenced
    assert 'c: 203 c:== research-available' not in r.text  # bow saw is not


def test_debug_rules():
    r = patch(debug=True)
    assert 'ai_patch: rules are running' in r.text and 'copy 1 status=1' in r.text


def test_count_rules_ignores_comments_and_strings():
    assert count_rules('; (defrule\n(defrule (true) => (chat-to-all "(defrule"))\n') == 1


def test_defconst_only_names_are_not_referenced():
    text = '(defconst ri-unused 5)\n(defconst ri-used 6)\n(defrule (true) => (research ri-used))\n'
    assert names.referenced_names(text) == {'ri-used'}
    assert names.file_constants(text) == {'ri-unused': 5, 'ri-used': 6}
