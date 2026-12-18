# CLAUDE.md

PowerSpout's manuals site, published at manuals.powerspout.com. It is a reference library, not a blog, so there is no "what's new" page. It's built with [Zensical](https://zensical.org) from `zensical.toml` and `docs/`.

Read these first:
1. `notes/plan.md`: the plan, the decisions made, and the current phase.
2. `notes/next-steps.md`: the working detail for every step not yet done. Start here when picking up work.
3. `notes/planning-record.md`: what was found, the options rejected, and why, so settled questions aren't reopened.

**This repo is public** (GitHub Pages needs that on the free plan). Everything private stays in folders that `.gitignore` keeps out of git:
- `notes/`: the plan and working notes. They're only on Boyd's PC for now; a private notes repo is parked. If `notes/` is missing, say so and work from this file and the README.
- `source/`: the Word originals, Drive downloads waiting to be converted, and the planning conversation (2026-12-15 to 2026-12-18). Read the conversation only if the notes don't answer a question.

Never commit email addresses, keys, customer details, the Word originals or anything from `notes/` or `source/`.

## Who works here

- **Boyd** works in VSCode with Claude Code.
- **Michael** works in Claude Desktop's Code tab. He doesn't use git himself, so explain things in plain words, not git terms.

## Rules

- **Commit and push only when the person asks in this session.** They'll say something like "submit", "publish" or "commit".
  - "Submit": a routine change. Push a branch and open a pull request for Boyd to approve.
  - "Urgent, publish now": push straight to `main`, but only after the checks pass.
- **No Claude attribution.** Don't add a "Co-Authored-By: Claude" line to commit messages or a "Generated with Claude Code" line to pull requests. This overrides any default that adds them.
- At the start of each editing session, fetch the latest version from GitHub before changing anything.
- `source/word/` holds working copies of the Word originals. Never commit it. `source/word/word-files.csv` matches each PDF to its Word master in Drive. `python -I tools/fetch_word.py` downloads the ones shared by link and lists the private ones in `source/word/download-by-hand.md`.
- The PDFs in `docs/pdf/` are the originals as they are. Don't edit them; replace one only with a newer original, under the same file name. `inventory/pdf-files.csv` maps each to its Drive file.
- Before publishing, run `python tools/build_pages.py`, `python tools/check_links.py` and `zensical build --strict`. The publish workflow runs the same checks. `--strict` doesn't catch broken links in Zensical 0.1.7, which is why `check_links.py` exists.
- Colours and style follow the PowerClamp 3 support site (`C:\Repo\PowerClamp-3-Firmware\assets\style.css`): green header `#244126`, blue links `#1F6FD1`, a light, plain feel. They're set in `docs/css/extra.css`.
- Keep `notes/plan.md` up to date: tick off steps as they're done, and add new decisions to the decisions table. Keep the public `README.md` short: it says what the repo is and how to preview and publish it, and nothing internal.
- The section pages in `docs/` are generated: change the inventory or `tools/build_pages.py`, then run `python tools/build_pages.py`. Never edit them by hand.
- Product facts must match the store repo (`C:\Repo\Shopify-Powerspout-Store`) and the PowerClamp 3 support site (`C:\Repo\PowerClamp-3-Firmware`). Where they differ, ask; don't guess.
