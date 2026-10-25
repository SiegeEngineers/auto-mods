#! /usr/bin/env python3

import argparse
import logging
import time
from pathlib import Path

from genieutils.datfile import DatFile

from ai_patch import names, rules, tech_table
from ai_patch.patcher import Options, patch_text
from mods import duplicate_techs

COUNTS: dict[str, int] = {
    duplicate_techs.NAME: duplicate_techs.COUNT,
    duplicate_techs.NAME_2: duplicate_techs.COUNT_2,
}


def parse_pairs(values: list[str], what: str) -> dict[str, int]:
    out = {}
    for value in values:
        key, sep, number = value.partition('=')
        if not sep or not number.lstrip('-').isdigit():
            raise SystemExit(f'--{what} expects NAME=NUMBER, got {value!r}')
        out[key] = int(number)
    return out


def build_table(args, data: DatFile, count: int) -> tuple[int, dict[int, list[int]]]:
    if args.dat:
        selected = duplicate_techs.techs_to_duplicate(data)
        n = len(data.techs)
        table = tech_table.table_from_original(selected, n, count)
        logging.info(f'{len(selected)} techs get {count} copies each, copies start at ID {n}')
        if args.verify_dat:
            problems = tech_table.verify(table, data, DatFile.parse(args.verify_dat))
            if problems:
                raise SystemExit('The modded DAT does not match: ' + '; '.join(problems[:5]))
            logging.info('Verified: tech IDs match the modded DAT')
        return n, table

    def eligible(i: int) -> bool:
        return bool(data.techs[i].repeatable) and not duplicate_techs.has_unit_upgrade_command(data, i)

    n, table = tech_table.infer_tail(data.techs, count, eligible)
    selected = [i for i in range(n) if eligible(i)]
    if sorted(table) != selected:
        raise SystemExit(f'Could not recover the copies from {args.modded_dat}: found {len(table)} duplicated techs, '
                         f'expected {len(selected)}. Is --mod right ({args.mod} = {count} copies)? '
                         f'If other mods ran before, or the DAT is not an {args.mod} DAT, use --dat instead.')
    logging.info(f'Recovered {len(table)} duplicated techs; the DAT had {n} techs before the mod')
    return n, table


def main():
    start = time.time()
    parser = argparse.ArgumentParser(
        prog='ai-patch',
        description='Teach AoE2 AI scripts (.per) about the tech copies created by the x3/x9 mods, '
                    'so the AI researches every level instead of just the first.')
    parser.add_argument('ai_files', type=Path, nargs='+', help='AI .per scripts to patch (they are not modified, '
                                                              'patched copies are written to --output-dir)')
    parser.add_argument('--mod', choices=COUNTS.keys(), required=True, help='the tech mod the dat was built with')
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--dat', type=Path, help='the original, unmodded dat file (exact; same input as auto-mod.py)')
    source.add_argument('--modded-dat', type=Path, help='the dat file produced by the mod (the copies are recovered '
                                                       'from its tech list)')
    parser.add_argument('--verify-dat', type=Path, help='with --dat: check the IDs against the mod\'s output dat')
    parser.add_argument('--output-dir', type=Path, default=Path('ai-out'))
    parser.add_argument('--cap', action='append', default=[], metavar='NAME=LEVELS',
                        help='research at most LEVELS levels (original included) of a tech, e.g. ri-keep=3; repeatable')
    parser.add_argument('--no-default-caps', action='store_true',
                        help='do not apply the built-in caps: ' + ', '.join(f'{k}={v}' for k, v in rules.DEFAULT_CAPS.items()))
    parser.add_argument('--eco-priority', action='store_true',
                        help='also research gathering upgrades (axes, mining, farming, carts) as soon as they are '
                             'affordable, instead of waiting for the AI\'s own timing')
    parser.add_argument('--eco-min-villagers', type=int, default=10)
    parser.add_argument('--constants-from', type=Path, action='append', default=[], metavar='FILE',
                        help='extra file with (defconst ri-... N) lines used to look up tech names; repeatable')
    parser.add_argument('--tech-id', action='append', default=[], metavar='NAME=ID',
                        help='force the ID of a tech name, e.g. ri-tracking=123; repeatable')
    parser.add_argument('--no-dat-names', action='store_true',
                        help='do not try to resolve unknown tech names by matching the dat\'s tech names')
    parser.add_argument('--debug', action='store_true',
                        help='add chat messages that show whether the patched script runs and the research '
                             'status of a few techs (remove for real games)')
    parser.add_argument('-v', '--verbose', action='store_true', help='list every tech name that could not be resolved')
    parser.add_argument('--logfile', type=Path, required=False)
    args = parser.parse_args()

    handlers = [logging.StreamHandler()]
    if args.logfile:
        handlers.append(logging.FileHandler(args.logfile))
    logging.basicConfig(level=logging.INFO, handlers=handlers, format='%(message)s')

    count = COUNTS[args.mod]
    dat_path = args.dat or args.modded_dat
    logging.info(f'Loading dat file {dat_path}')
    data = DatFile.parse(dat_path)
    n, table = build_table(args, data, count)

    dat_index = None if args.no_dat_names else names.build_dat_index(data.techs[:n], table.keys())
    extra_consts: dict[str, int] = {}
    for path in args.constants_from:
        extra_consts.update(names.file_constants(path.read_bytes().decode('latin-1')))
    overrides = parse_pairs(args.tech_id, 'tech-id')

    caps = {} if args.no_default_caps else dict(rules.DEFAULT_CAPS)
    caps.update(parse_pairs(args.cap, 'cap'))
    options = Options(caps=caps, eco_priority=args.eco_priority, eco_min_villagers=args.eco_min_villagers,
                      debug=args.debug)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for path in args.ai_files:
        out_path = args.output_dir / path.name
        if out_path.resolve() == path.resolve():
            raise SystemExit(f'--output-dir would overwrite {path}; choose another directory')
        text = path.read_bytes().decode('latin-1')   # latin-1 round-trips every byte unchanged
        consts = {**extra_consts, **names.file_constants(text)}
        ids, _, unresolved = names.resolve(names.referenced_names(text), consts, overrides, dat_index)
        try:
            result = patch_text(text, table, ids, options)
        except ValueError as e:
            raise SystemExit(f'{path}: {e}')
        out_path.write_bytes(result.text.encode('latin-1'))
        logging.info(f'{path.name}: {result.rules_added} rules added ({result.techs_with_copies} techs with copies), '
                     f'{result.total_rules} rules in total -> {out_path}')
        for name, levels in result.capped.items():
            logging.info(f'  capped {name} at {levels} levels')
        if unresolved:
            logging.info(f'  {len(unresolved)} tech names could not be resolved to an ID'
                         + (f': {", ".join(unresolved)}' if args.verbose else ' (use -v to list them)'))
    logging.info(f'Took {time.time() - start:.2f} seconds')


if __name__ == '__main__':
    main()
