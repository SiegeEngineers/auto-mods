# ai-patch: let AI players use the x3 / x9 tech mods

The `x3` and `x9` mods (`mods/duplicate_techs.py`) give the techs that stack 2 or 8 extra copies, so
a tech can be researched 3 or 9 times. Human players can research the copies. AI players can't: an
AI script refers to techs by their original ID (`ri-forging`), so it researches each tech once and
never touches the copies, which have brand-new IDs at the end of the tech list.

`ai-patch.py` fixes that by adding rules to an AI script (a `.per` file). It does **not** change the
dat file or anything else in the mod.

## How it works

`duplicate_techs` appends the copies after the last original tech, in order:

```
copy k (0-based) of the j-th duplicated tech  =  len(techs before the mod) + j * count + k
```

`ai-patch.py` computes exactly that table (it reuses `duplicate_techs.techs_to_duplicate`, so it can't
drift from the mod), then appends one rule per tech to the AI script:

```
(defrule
	(up-research-status c: 67 c:== research-complete)       ; the original is done...
	(or (or (up-can-research 0 c: 1510)
	        (up-can-research 0 c: 1511))
	    (up-can-research 0 c: 1512))
=>
	(up-research 0 c: 1510)                                  ; ...so research the copies
	(up-research 0 c: 1511)
	(up-research 0 c: 1512)
)
```

* The AI's own logic still decides **when** and **whether** to research the original tech. The new
  rules only take over once the original is complete.
* One rule per tech keeps the rule count small. `up-research` on a copy that can't be researched right
  now (building busy, can't afford it) does nothing, so the rule just fires again later.
* The rules are inserted before a `;=== END-SCRIPT ===` line if the script has one, otherwise
  appended at the end. Nothing in the script is edited, so jump targets and `up-jump-rule` offsets
  keep working.
* Tech IDs are written as numbers, because AI scripts disagree about constant names.

## Requirements

Same as the rest of the repository (see the main README): Python 3.11+ and the virtualenv from
`requirements.txt`. Nothing new is needed to run it; `pytest` is only needed for the tests.

## Usage

Build the tech mod as usual, then patch the AI scripts you want to use with it. Run everything from
the repository root with the virtualenv active. Patched copies are written to `--output-dir` under
the **same file names**; the inputs are never modified. Always patch the **original** AI file; a file
that was already patched is refused.

You need the dat the tech mod was built from, in one of two forms:

* `--dat`: the original, unmodded `empires2_x2_p1.dat` (the same input you give `auto-mod.py`). Exact.
* `--modded-dat`: the dat the mod produced. The copies are recovered from the end of its tech list.

## Examples

Replace the paths with your own. `<AoE2DE>` is the game's install folder.

**Linux / macOS**

```bash
# x3, from the original dat
./ai-patch.py --mod x3 --dat "<AoE2DE>/resources/_common/dat/empires2_x2_p1.dat" \
    --output-dir ai-x3 "/path/to/Immortal v0d10f.per" /path/to/promisory/researches.per

# x9, from the dat the mod produced
./ai-patch.py --mod x9 --modded-dat /path/to/x9-mod/resources/_common/dat/empires2_x2_p1.dat \
    --output-dir ai-x9 "/path/to/Immortal v0d10f.per"

# x9 with gathering upgrades bought early, and a stricter Hand Cart / Wheelbarrow cap
./ai-patch.py --mod x9 --dat "<AoE2DE>/resources/_common/dat/empires2_x2_p1.dat" \
    --eco-priority --cap ri-hand-cart=4 --cap ri-wheelbarrow=5 \
    --output-dir ai-x9-eco /path/to/promisory/researches.per

# check the IDs against the mod's own output while computing them from the original dat
./ai-patch.py --mod x3 --dat "<AoE2DE>/resources/_common/dat/empires2_x2_p1.dat" \
    --verify-dat /path/to/x3-mod/resources/_common/dat/empires2_x2_p1.dat \
    --output-dir ai-x3 /path/to/promisory/researches.per
```

**Windows (PowerShell)**

```powershell
# x3, from the original dat
python ai-patch.py --mod x3 --dat "<AoE2DE>\resources\_common\dat\empires2_x2_p1.dat" `
    --output-dir ai-x3 "C:\path\to\Immortal v0d10f.per" "C:\path\to\promisory\researches.per"

# x9, from the dat the mod produced
python ai-patch.py --mod x9 --modded-dat "C:\path\to\x9-mod\resources\_common\dat\empires2_x2_p1.dat" `
    --output-dir ai-x9 "C:\path\to\Immortal v0d10f.per"
```

**Diagnosing and special cases** (any platform; shown for x3)

```
# add chat messages that show whether the patched script runs (see "Checking that it works")
python ai-patch.py --mod x3 --dat <original dat> --debug --output-dir ai-x3-debug researches.per

# a script that keeps its tech constants in another file, and a tech name the tool can't resolve
python ai-patch.py --mod x3 --dat <original dat> --constants-from promisory/defaultConstants.per \
    --tech-id ri-some-tech=123 -v --output-dir ai-x3 researches.per

# the AI may research every level of everything, including the capped techs
python ai-patch.py --mod x9 --dat <original dat> --no-default-caps --output-dir ai-x9 researches.per
```

| Option | |
|---|---|
| `--mod x3\|x9` | which tech mod the dat was built with (2 or 8 copies per tech) |
| `--dat FILE` | the original dat. Exact. |
| `--modded-dat FILE` | the dat the mod produced. The copies are recovered from the end of its tech list and cross-checked against the mod's selection rule; the tool refuses to continue if they don't match. |
| `--verify-dat FILE` | with `--dat`: also check the result against the mod's output dat |
| `--output-dir DIR` | default `ai-out` |
| `--cap NAME=LEVELS` | research at most `LEVELS` levels (original included) of a tech, e.g. `--cap ri-wheelbarrow=5`. Repeatable. |
| `--no-default-caps` | disable the built-in caps (below) |
| `--eco-priority` | research gathering upgrades as soon as they are affordable (see below) |
| `--eco-min-villagers N` | villager minimum for `--eco-priority` (default 10) |
| `--constants-from FILE` | extra file with `(defconst ri-... N)` lines, for scripts that keep their constants in another file. Repeatable. |
| `--tech-id NAME=ID` | force a tech name to a specific ID. Repeatable. |
| `--no-dat-names` | don't resolve unknown tech names by matching the dat's tech names |
| `--debug` | add chat messages for diagnosing (see below) |
| `-v` | list tech names that could not be resolved |

### Installing the patched scripts

Put each patched file where the original lives, under the original name, and use it with the matching
mod: **IDs are specific to one dat**, so an x3-patched script used with the x9 mod (or after the mod
was rebuilt for a new game patch) points at the wrong techs. Rerun the tool whenever the dat changes.

## Default caps

At 9 levels some techs break the game when the AI researches all of them, so the AI is capped:

| Tech | Levels (original + copies) | Why |
|---|---|---|
| Masonry, Architecture, Hoardings, Fortified Wall | 4 | They multiply building HP. Stacked levels push a Castle past the 32,767 HP limit and it destroys itself. |
| Hand Cart | 5 | The villager speed bonus outruns what villagers can build. |

The numbers are conservative estimates; change them with `--cap` (or turn them off with
`--no-default-caps`). With the x3 mod they have no effect, since 3 levels is already below the caps.
The caps only limit the AI. Human players can still research every level; fixing that would be a
change to the dat mod itself.

## `--eco-priority`

Many AI scripts hold back gathering upgrades until fairly late. With boosted resource mods that is a
missed opportunity, so this adds rules that research Double-Bit Axe, Bow Saw, Two-Man Saw, Gold and
Stone Mining (and shaft), Horse Collar, Heavy Plow, Crop Rotation, Wheelbarrow and Hand Cart as soon as
they are available and affordable, provided the AI has the matching building and some villagers on that
resource. Only techs the script actually uses are touched.

## Checking that it works

Add `--debug` and play against the patched AI. In the chat you should see:

* **~0:30** `ai_patch: rules are running`. If this never appears, the game isn't loading your patched
  file: check the file name and folder, and which `.ai` file the lobby entry uses.
* **at 8:00 and 15:00** the research status of a few techs for the original and the first copy
  (0 unavailable, 1 available, 2 pending, 3 complete). Original `3` with the copy at `1` means the
  copy should be getting researched; a copy at `0` means the copy isn't available to the AI at all
  (wrong dat for this script).

Rebuild without `--debug` for normal games.

## Tested

| AI script | x3 | x9 |
|---|---|---|
| Immortal AI v0d10f | tested in game | tested in game |
| Promisory `researches.per` | tested in game | tested in game |
| HD / 2013 Edition AI (`AI (HD version).per`) | patches cleanly, not played yet | not played yet |

Unit tests (`pytest tests`) cover the ID formula, recovery from a modded dat, name resolution, caps,
line-ending preservation and the structure of the generated rules.

## Limitations

* **Name resolution.** A tech is only patched if the tool can turn its AI name into an ID. It looks in
  (1) `--tech-id`, (2) `(defconst ri-... N)` lines in the script and `--constants-from` files, (3) a
  built-in table, (4) an unambiguous match against the dat's tech names. The rest is skipped, and the
  tool reports how many (`-v` lists them). If a script keeps its constants in another file, pass it
  with `--constants-from`.
* **AI scripts that don't research through a plain rule list** (for example ones that build research
  from many small goal-gated files) are not covered. The tool only adds rules; it doesn't edit the
  script's own logic.
* **Throughput.** A building researches one tech at a time, so reaching 9 levels of everything takes
  time. The AI can fall behind a human who queues research by hand.
* **Rule count.** Immortal v0d10f has ~9,740 rules; the patch adds roughly 150. The tool warns above
  10,000 rules because larger scripts haven't been tested.
* **Licences.** AI scripts have their own authors and licences. This tool only writes a modified copy
  for your own use; get the author's permission before redistributing patched copies.

## Resource-boosting mods

The tool only needs the dat the tech mod was built from, so it works with mods that change resource
values: make the changes in the dat (for example with Genie Editor), build the tech mod from that dat
with `auto-mod.py`, and then run `ai-patch.py` on the result.