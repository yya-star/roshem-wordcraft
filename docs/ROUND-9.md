> Historical. Current work follows `docs/QUEUE.md` and `AGENTS.md`, on the `next` branch.

# Round 9: brief

Carry out item 10 of `docs/QUEUE.md` to the end, without asking questions. Rules: `AGENTS.md`. The setup notes, limits and definition of done in `docs/ROUND-8.md` apply here too, with these differences:

- Start with `git fetch origin && git switch -c round-9 origin/round-8`. Push to `round-9` only.
- The scope is steps 0 and 1 of `docs/WRITE-IN-PAGE-PLAN.md`. Steps 2 to 4 are not approved: no code for them.
- Step 0 comes first. Measure in the real window on GitHub, and write the numbers down before changing anything.
- Known starting points: `place` in `shell-src/editor.js` drops a click while the pane is busy; `go` in `shell-src/shell.js` hands the keyboard back without waiting for the caret; `place` in `bridge/main.py` sets the caret in WordCraft.
- The vowel-point problem was seen in the pane only. First check what WordCraft does with such a position, then fix it in `shell-src/` or `bridge/`, not in `office-0.13/`.
- Test documents with vowel points use random letters and points.
- Do not change files under `.github/workflows/` while an installer is being built: publishing then fails with 403.
- The summary goes to `docs/log/round-9.md`.
