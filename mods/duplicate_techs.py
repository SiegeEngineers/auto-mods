import copy
import logging
from collections import Counter

from genieutils.datfile import DatFile

from mods.ids import TRANSPORT_SHIP
from mods.util import is_unit_upgrade, affects_units

NAME = 'x3'
NAME_2 = 'x9'
COUNT = 2    # extra copies per tech, i.e. 3 instances in total
COUNT_2 = 8  # extra copies per tech, i.e. 9 instances in total

DISABLE_TECH = 102  # effect command type "disable technology"; the tech ID is in `d`
RESOURCE_MODIFIER = 1  # effect command type; `b` is 0 to set the resource, 1 to add to it
# Effect command types whose effect adds up when a tech is researched again: attribute add (4) and
# multiply (5), resource multiplier (6), tech cost / research time modifiers (101, 103) and the DE
# variants of add / multiply (201, 202). A resource modifier that adds (b == 1) counts as well.
STACKING_COMMANDS = frozenset({4, 5, 6, 101, 103, 201, 202})


def has_unit_upgrade_command(data: DatFile, tech_id: int) -> bool:
    for command in data.effects[data.techs[tech_id].effect_id].effect_commands:
        if is_unit_upgrade(command) and affects_units(data, command):
            return True
    return False


def has_research_location(tech) -> bool:
    """Whether a player can research the tech at some building.

    Techs without one (the Dark Age start tech, civ bonuses, "(make avail)" unit unlockers, ...) are
    applied by the game itself, for example automatically when their prerequisites (an age) are met.
    A copy of such a tech would be applied automatically as well, to every civ whose tech tree does
    not disable it, which is how civs got units that were never meant for them.
    """
    return any(location.location_id != -1 for location in tech.research_locations)


def has_stacking_effect(data: DatFile, tech) -> bool:
    """Whether researching the tech twice does more than researching it once.

    Techs that only set a value, enable a unit or disable a tech gain nothing from copies, and a copy
    researched later can overwrite the final state.
    """
    if tech.effect_id < 0:
        return False
    return any(command.type in STACKING_COMMANDS
               or (command.type == RESOURCE_MODIFIER and command.b == 1)
               for command in data.effects[tech.effect_id].effect_commands)


def skip_reason(data: DatFile, tech_id: int) -> str | None:
    """Why a tech does not get copies, or None if it does."""
    tech = data.techs[tech_id]
    if not tech.repeatable:
        return 'not repeatable'
    if not has_research_location(tech):
        return 'cannot be researched at any building'
    if not has_stacking_effect(data, tech):
        return 'researching it again adds nothing'
    if has_unit_upgrade_command(data, tech_id):
        return 'upgrades units'
    return None


def is_duplicable(data: DatFile, tech_id: int) -> bool:
    """Whether a tech gets copies."""
    return skip_reason(data, tech_id) is None


def techs_to_duplicate(data: DatFile) -> list[int]:
    """IDs of the techs that get duplicated: see is_duplicable().

    Must be called on the data *before* any copies were appended; the copies of the n-th returned
    tech get the IDs len(techs) + n * count ... len(techs) + (n + 1) * count - 1. ai-patch.py
    relies on this to teach AI scripts about the copies.
    """
    return [i for i in range(len(data.techs)) if is_duplicable(data, i)]


def disable_copies_like_originals(data: DatFile, copies_of: dict[int, list[int]]):
    """Wherever an effect disables an original tech (civ tech trees, ...), disable its copies too.

    The copies have new IDs that no tech tree mentions, so without this a civ that can't have a tech
    could still research (or, for automatic techs, be given) its copies.
    """
    added = 0
    for effect in data.effects:
        for command in list(effect.effect_commands):
            if command.type == DISABLE_TECH and int(command.d) in copies_of:
                for copy_id in copies_of[int(command.d)]:
                    copied_command = copy.copy(command)
                    copied_command.d = type(command.d)(copy_id)
                    effect.effect_commands.append(copied_command)
                    added += 1
    logging.info(f'Disabled the copies wherever the original tech is disabled ({added} commands added)')


def duplicate_techs(data: DatFile, count: int):
    reasons = Counter(skip_reason(data, i) for i in range(len(data.techs)))
    reasons.pop(None, None)
    for reason, number in reasons.most_common():
        logging.info(f'Not duplicating {number} techs: {reason}')
    selected = techs_to_duplicate(data)
    first_copy = len(data.techs)
    copies_of = {tech_id: [first_copy + j * count + k for k in range(count)] for j, tech_id in enumerate(selected)}
    for i in selected:
        tech = data.techs[i]
        for _ in range(count):
            data.techs.append(tech)
        logging.info(f'Added Tech {tech.name} for a total of {count} instances')
    disable_copies_like_originals(data, copies_of)


def mod(data: DatFile):
    duplicate_techs(data, count=COUNT)


def mod_2(data: DatFile):
    duplicate_techs(data, count=COUNT_2)
