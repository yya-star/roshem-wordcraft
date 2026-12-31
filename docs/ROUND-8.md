> Historical. Current work follows `docs/QUEUE.md` and `AGENTS.md`, on the `next` branch.

# Round 8: brief

Work through `docs/QUEUE.md` continuously, item by item, without asking questions. Rules: `AGENTS.md` (read all of it first).

## Setup
1. `git fetch origin && git switch -c round-8 origin/merge-rounds-1-7`. `main` is older; do not start from it.
2. `git config user.name yya-star` and `git config user.email 363284426+yya-star@users.noreply.github.com`.
3. Read `docs/QUEUE.md`, `docs/STATUS.md` and the relevant rows of `docs/catalog.md`.
4. Run `python3 tools/check.py` before changing anything and keep the output. For `WORDCRAFT_CLI`, build `wordcraft-cli` from WordCraft `v0.22.0` (`e059dd7ec2d5477a367195d7789ad085a39a8368`) with `wordcraft/roshem.patch`; `.github/workflows/windows-installer.yml` has the exact steps.
5. Push the first small finished commit early, to learn whether pushing `round-8` works. If only another branch name is allowed, do not push there: commit locally and say so in the final message.

## Notes on the items
- **1:** a separate workflow or job on `windows-latest` that takes the built app, so a failing window test does not block the installer. Upload `tests/out` screenshots as an artifact. If the runner cannot draw a window, record exactly what failed. Give the tests a document outside the program folder: an installed copy (`installed.txt`) opens documents from its own folder as a copy elsewhere.
- **2:** `crates/ui-egui/src/language_packs.rs`, `pack_bar`: the dismissal is kept per document only.
- **9:** a plan document only, no code.
- WordCraft changes: an updated `wordcraft/roshem.patch` that applies cleanly to a fresh `v0.22.0`.

## Limits
- Never push to `main`, never force-push, never delete branches, tags or releases, never open issues or pull requests.
- The look of a typeset Torah page does not change, and `office-0.13/` is not edited.
- No code from ONLYOFFICE or from others' GPL/LGPL/AGPL projects, neither copied nor read. The spelling dictionary stays in `addons/` only.
- Public repository: no personal details, private paths or tokens; rule 19 of `AGENTS.md` also covers commit messages, trailers and branch names.
- No check for holy names. Test documents: random words only. The licence wording in `NOTICE.md` waits for the owner.

## Done
Every item is finished, stuck, or waiting for a decision, and `docs/log/round-8.md` says in plain Hebrew what is new, what was tested with real results, what was not, and what waits for a decision. The final message says the same, briefly, with the last commit and the state of its GitHub build.
