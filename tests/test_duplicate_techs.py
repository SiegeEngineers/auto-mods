from types import SimpleNamespace as NS

import pytest

from mods import duplicate_techs as dt


def command(type_, a=-1, b=-1, c=-1, d=0.0):
    return NS(type=type_, a=a, b=b, c=c, d=float(d))


def tech(name, effect_id, location=10, repeatable=True):
    return NS(name=name, effect_id=effect_id, repeatable=repeatable,
              research_locations=[NS(location_id=location)] + [NS(location_id=-1)] * 4)


@pytest.fixture(autouse=True)
def no_unit_upgrades(monkeypatch):
    """The unit upgrade rule lives in mods.util; these tests are about the rest of the selection."""
    monkeypatch.setattr(dt, 'has_unit_upgrade_command', lambda data, tech_id: tech_id in data.unit_upgrades)


def make_data():
    effects = [
        NS(name='stacking', effect_commands=[command(5, a=1, c=0, d=1.1)]),          # 0
        NS(name='sets a value', effect_commands=[command(1, a=6, b=0, d=2)]),         # 1
        NS(name='adds a resource', effect_commands=[command(1, a=0, b=1, d=25)]),     # 2
        NS(name='enables a unit', effect_commands=[command(2, a=1132, b=1)]),         # 3
        NS(name='civ A tree', effect_commands=[command(102, d=1), command(102, d=3), command(5, a=1, d=2)]),  # 4
        NS(name='civ B tree', effect_commands=[command(102, d=1)]),                   # 5
        NS(name='civ C tree', effect_commands=[]),                                    # 6
    ]
    techs = [
        tech('Stacking tech', 0),                                  # 0: duplicated
        tech('Stacking, disabled for civ A and B', 0),             # 1: duplicated
        tech('Sets a value', 1),                                   # 2: nothing to gain from copies
        tech('Unit unlock (make avail)', 3, location=-1),          # 3: no building, only automatic
        tech('Resource bonus', 2),                                 # 4: duplicated
        tech('Not repeatable', 0, repeatable=False),               # 5
        tech('Placeholder', -1),                                   # 6: no effect at all
        tech('Unit upgrade', 0),                                   # 7: skipped by the unit upgrade rule
    ]
    return NS(techs=techs, effects=effects, unit_upgrades={7})


@pytest.mark.parametrize('tech_id, reason', [
    (0, None), (1, None), (2, 'researching it again adds nothing'),
    (3, 'cannot be researched at any building'), (4, None), (5, 'not repeatable'),
    (6, 'researching it again adds nothing'),
    (7, 'upgrades units'),
])
def test_skip_reason(tech_id, reason):
    assert dt.skip_reason(make_data(), tech_id) == reason


def test_techs_to_duplicate():
    assert dt.techs_to_duplicate(make_data()) == [0, 1, 4]


def test_resource_add_stacks_but_resource_set_does_not():
    data = make_data()
    assert dt.has_stacking_effect(data, data.techs[4])
    assert not dt.has_stacking_effect(data, data.techs[2])


def test_copies_get_ids_after_the_originals():
    data = make_data()
    originals = len(data.techs)
    dt.duplicate_techs(data, 2)
    assert len(data.techs) == originals + 2 * 3
    # n-th selected tech: copies at originals + n * count + k
    assert data.techs[originals + 0] is data.techs[0] and data.techs[originals + 1] is data.techs[0]
    assert data.techs[originals + 2] is data.techs[1] and data.techs[originals + 3] is data.techs[1]
    assert data.techs[originals + 4] is data.techs[4] and data.techs[originals + 5] is data.techs[4]


def test_copies_are_disabled_wherever_the_original_is():
    data = make_data()
    originals = len(data.techs)
    dt.duplicate_techs(data, 2)
    disabled = lambda e: {int(c.d) for c in data.effects[e].effect_commands if c.type == 102}
    # tech 1 has copies at originals+2, originals+3
    assert disabled(4) == {1, 3, originals + 2, originals + 3}        # civ A: tech 1 (duplicated) and 3 (not)
    assert disabled(5) == {1, originals + 2, originals + 3}           # civ B
    assert disabled(6) == set()                                       # civ C disables nothing
    # other commands in the tree are untouched and keep their order
    assert [c.type for c in data.effects[4].effect_commands][:3] == [102, 102, 5]


def test_only_copies_of_duplicated_techs_are_added_to_trees():
    data = make_data()
    originals = len(data.techs)
    dt.duplicate_techs(data, 8)
    disabled = {int(c.d) for e in data.effects for c in e.effect_commands if c.type == 102}
    copies_of_tech_1 = set(range(originals + 8, originals + 16))   # tech 0 is first, tech 1 second
    assert disabled == {1, 3} | copies_of_tech_1                   # tech 3 is not duplicated: no copies disabled


def test_counts():
    for fn, count in ((dt.mod, dt.COUNT), (dt.mod_2, dt.COUNT_2)):
        data = make_data()
        n = len(data.techs)
        fn(data)
        assert len(data.techs) == n + count * 3
