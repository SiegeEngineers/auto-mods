#! /usr/bin/env python3
"""Check that the copies made by the x3/x9 mods are disabled wherever their originals are.

A civ can't research a tech if its tech tree effect contains a "disable technology" command
(effect command type 102, tech ID in `d`) for that tech. The copies made by duplicate_techs have new
IDs, so they must be disabled alongside their originals; otherwise a civ that can't have a tech could
still research (or, for techs applied automatically, be given) its copies.

Run from the repository root, on the dat the mod produced:

    python check-tech-tree.py --mod x3 --modded-dat path/to/empires2_x2_p1.dat
"""

import argparse
from collections import Counter

from genieutils.datfile import DatFile

from ai_patch import tech_table
from mods import duplicate_techs

DISABLE_TECH = 102
COUNTS = {
    duplicate_techs.NAME: duplicate_techs.COUNT,
    duplicate_techs.NAME_2: duplicate_techs.COUNT_2,
}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--mod", choices=COUNTS.keys(), required=True)
    parser.add_argument("--modded-dat", required=True)
    parser.add_argument("--show", type=int, default=15, help="how many effects to list")
    args = parser.parse_args()

    data = DatFile.parse(args.modded_dat)
    count = COUNTS[args.mod]

    n, table = tech_table.infer_tail(
        data.techs, count, lambda i: duplicate_techs.is_duplicable(data, i)
    )
    print(
        f"{len(data.techs)} techs; {n} originals, {len(table)} of them duplicated {count}x"
    )

    types = Counter(c.type for e in data.effects for c in e.effect_commands)
    print(f"effect command types found: {dict(sorted(types.items()))}")
    if not types.get(DISABLE_TECH):
        print(
            f"No command of type {DISABLE_TECH} found: this dat has no per-civ tech restrictions to compare against."
        )
        return

    civ_of_effect = {}
    for civ in data.civs:
        for attr in ("tech_tree_id", "team_bonus_id"):
            idx = getattr(civ, attr, None)
            if idx is not None and idx >= 0:
                civ_of_effect.setdefault(idx, []).append(f"{civ.name} ({attr})")

    leaks = {}  # effect index -> originals disabled there whose copies are not
    for idx, effect in enumerate(data.effects):
        disabled = {int(c.d) for c in effect.effect_commands if c.type == DISABLE_TECH}
        missing = sorted(
            o
            for o in disabled & table.keys()
            if any(c not in disabled for c in table[o])
        )
        if missing:
            leaks[idx] = missing

    if not leaks:
        print(
            "OK: every duplicated tech that is disabled somewhere has its copies disabled there too."
        )
        return
    total = sum(len(v) for v in leaks.values())
    print(
        f"FAIL: {len(leaks)} effects disable an original tech but not its copies ({total} tech/effect pairs)."
    )
    for idx, missing in sorted(leaks.items(), key=lambda kv: -len(kv[1]))[: args.show]:
        who = ", ".join(civ_of_effect.get(idx, [f"effect {idx}"]))
        sample = ", ".join(str(data.techs[o].name) for o in missing[:4])
        print(f"  {who}: {len(missing)} techs, e.g. {sample}")
    print(
        "The copies must be disabled wherever their originals are "
        "(see disable_copies_like_originals in mods/duplicate_techs.py)."
    )


if __name__ == "__main__":
    main()
