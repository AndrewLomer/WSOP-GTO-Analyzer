# WSOP-GTO-Analyzer
## Project Goal:
The goal of this project is to create a program that looks at previous poker hands from WSOP World Championship tournaments and compares the player accuracy to Game Theory Optimal(GTO) recommendations. It will then output the actual player accuracy from the profitable and unprofitable players, comparing them and seeing if GTO is actually a viable poker strategy.

## MVP
- Importing poker hands via Poker News live reportings from WSOP tournaments
- Organizing poker hands using Python classes
- Gathering GTO strategies from an external source
- Comparing actual player decisions with GTO recommendations
- Calculate the percentage of decisions that correlate with GTO strategy
- Display a summary of the results

## How to run it
Requirements: Python 3.12 with `pandas`, `requests` and `beautifulsoup4`, plus the [TexasSolver](https://github.com/bupticybee/TexasSolver/releases) console build (`console_solver.exe` and its `resources` folder) for stage 4.

Run the cells in `test.ipynb` in order:
1. Load `all_hands.csv` (or call `scrape_all()` to download it again).
2. `parse_all()` then `run()`: parses and replays all hands. Check the `report` table.
3. Optional: write `ohh_<Player>.json` files for the pokernow2gw converter / GTO Wizard.
4. `write_spots()` writes one TexasSolver spot per heads-up flop to a folder outside the repo. Run every spot with:
   ```
   <spots folder>\run_all.bat <path to console_solver.exe> <path to resources>
   ```
5. `compare_all()` reads the solver results and builds `solver_comparison.csv`.

### Parsing the text
The reports are written for readers, not computers, so the parser:
- splits each hand into sentences, and recognises dozens of ways of describing an action ("three-bet", "check-called", "asked for all his remaining chips", "let his hand go", "The call was made", ...);
- converts nicknames ("the Finn", "the Cypriot", "the chip leader") to player names;
- reads board cards with or without a street name ("the 10♥ left Hammoud…"), showdown lines ("Name: Q♣ J♣") and blind increases;
- fixes a short list of typos in the source text (for example "10,5000,000").

### 3. Replaying the hands
Every hand is replayed chip by chip: big-blind antes, uncalled bets, side pots, a 7-card hand evaluator for showdowns, and button movement as players are eliminated. Each hand is checked for legal action order and chip conservation.

The game state comes from these sources:
- **Seat order**: worked out from every "on the button / in the big blind / under the gun" mention in hands 1–40, and confirmed by the official Day 10 seat list.
- **Blind levels**: Levels 39–43 from the PokerNews post headers. The hand where each level starts is inferred from open-raise sizes, except hand 113, where the text states it.
- **Stacks**: starting stacks from the Day 9 chip counts, reset to the **official chip counts** at the start of Day 10 (hand 109) and Day 11 (hand 153). Within a day, a player's stack is corrected whenever the text states it.
- **Button**: moved one seat per hand, and re-anchored whenever the text says who had the button or a blind.

## Results
These cover 162 scored postflop decisions in 46 hands: 123 on the flop, 39 on the turn.

| How often the solver makes the same play | Decisions |
|---|---|
| over 70% | 69 |
| 30–70% (mixed strategy) | 52 |
| 5–30% | 23 |
| under 5% | 18 |

Players chose the solver's most frequent action in 96 of 162 decisions (59%).

| Player | Finish | Decisions | Avg `solver_freq` | Avg `match_ratio` | Clear deviations |
|---|---|---|---|---|---|
| Lucas Jumalon | 1st | 50 | 0.53 | 0.68 | 10 |
| Lauri Saaskilahti | 2nd | 28 | 0.53 | 0.72 | 3 |
| Greg Mueller | 3rd | 17 | 0.68 | 0.89 | 0 |
| Michael Gagliano | 4th | 18 | 0.54 | 0.74 | 1 |
| Han Feng | 5th | 10 | 0.60 | 0.73 | 2 |
| Rami Hammoud | 6th | 8 | 0.58 | 0.64 | 1 |
| Jamie Shaevel | 7th | 17 | 0.71 | 0.88 | 1 |
| Mario Boos | 8th | 12 | 0.67 | 0.87 | 1 |
| Evagoras Evagorou | 9th | 2 | 0.71 | 0.94 | 0 |

**Reading the results.** The champion and runner-up matched the solver least often. That doesn't on its own show that GTO play is less successful:
- They played by far the most decisions.
- Many of their spots were deep-stacked heads-up pots, which are the hardest to play like a solver.
- A chip leader can profitably exploit opponents in ways a chip-EV solver doesn't model.

## Future Plans
- Looking at larger WSOP datasets over a more extended period of time
- More detailed statistical analysis
- Analysis of different versions of poker other than Texas Hold'em
- Analyzing preflop play with GTO Wizards preflop ICM solver
- Create a Learning Machine that learns how to play poker like a player rather than just optimal play, and test its accuracy to players with this

## Tech Stack
- Python
- Jupyter Notebook in VS Code (conda environment)
- VS Code
- Github
- Git
- CSV Files
- [TexasSolver](https://github.com/bupticybee/TexasSolver) (console version)
- [pokernow2gw](https://github.com/whywaita/pokernow2gw) and GTO Wizard, for hand-history review

## Sources
- Hand reports and chip counts: [PokerNews 2026 WSOP Main Event live reporting](https://www.pokernews.com/tours/wsop/2026-wsop/2026-wsop-main-event/)

## Limitations
-Cannot look at hands preflop, only analyzes post-flop play
-Poker News does not report every hand. Unreported hands are missing, which is why stack corrections are needed
