import logging

from genieutils.datfile import DatFile

from mods.ids import TRANSPORT_SHIP
from mods.util import is_unit_upgrade, affects_units

NAME = 'x3'
NAME_2 = 'x9'
COUNT = 2    # extra copies per tech, i.e. 3 instances in total
COUNT_2 = 8  # extra copies per tech, i.e. 9 instances in total


def has_unit_upgrade_command(data: DatFile, tech_id: int) -> bool:
    for command in data.effects[data.techs[tech_id].effect_id].effect_commands:
        if is_unit_upgrade(command) and affects_units(data, command):
            return True
    return False


def techs_to_duplicate(data: DatFile) -> list[int]:
    """IDs of the techs that get duplicated: repeatable techs that don't upgrade units.

    Must be called on the data *before* any copies were appended; the copies of the n-th returned
    tech get the IDs len(techs) + n * count ... len(techs) + (n + 1) * count - 1. ai-patch.py
    relies on this to teach AI scripts about the copies.
    """
    return [i for i in range(len(data.techs))
            if data.techs[i].repeatable and not has_unit_upgrade_command(data, i)]


def duplicate_techs(data: DatFile, count: int):
    for i in techs_to_duplicate(data):
        tech = data.techs[i]
        for _ in range(count):
            data.techs.append(tech)
        logging.info(f'Added Tech {tech.name} for a total of {count} instances')


def mod(data: DatFile):
    duplicate_techs(data, count=COUNT)


def mod_2(data: DatFile):
    duplicate_techs(data, count=COUNT_2)
