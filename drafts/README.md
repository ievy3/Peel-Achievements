# Drafts

Sets that have **not been tried in the game to the end**. They pass the structure check and the
engine parses their triggers. What was seen in a running game is in the table, and in more detail in
the notes; nothing is known about the rest. They are not listed on the site and nothing loads them
by itself: to try one, copy it to `/data/peel/achievements/sets/` on the device yourself.

A draft moves to `sets/` once somebody has seen every achievement unlock when it should and
stay locked when it should not.

| File | Game | Achievements | Notes |
| --- | --- | --- | --- |
| `0004000000055E00.json` | Pokémon Y, version 1.0 | 80, for 445 points | [docs/games/pokemon-y.md](../docs/games/pokemon-y.md); ids 1 to 7 seen to unlock |
| `000400000011C500.json` | Pokémon Alpha Sapphire, version 1.0 | 84, for 563 points | [docs/games/alpha-sapphire.md](../docs/games/alpha-sapphire.md); ids 1 to 5 seen to unlock |
| `00040000001B5100.json` | Pokémon Ultra Moon, version 1.0 | 89, for 891 points | [docs/games/ultra-moon.md](../docs/games/ultra-moon.md); id 36 seen to unlock |

Version 1.0 is a cartridge or eShop copy with no update installed. An update of Pokémon Y or Alpha
Sapphire moves every address, and the draft is expected to do nothing then. For Ultra Moon the
sources give the same addresses for 1.0, 1.1 and 1.2, so its draft should work with an update as
well. That has not been tried either.

These three are written by scripts in `tools/games/`. Change the script and run it, not the file;
`tools/tests/test_sets.py` runs all of them in the engine on made-up memory and fails if a file
and its script disagree. The Korean and Chinese texts are in `tools/games/texts/`, each beside the
English text it was made from; a script stops when the English has changed and the others have not.
They use the official names of places, Pokémon and people where there are any.
