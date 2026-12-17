# ZaloGalaxy

Read PROJECT_MAP.md and docs/CODEX_PC.md before changing anything. Update PROJECT_MAP.md when status, entry points, storage or responsibilities change. The Windows owner is Vietnamese. Use Vietnamese for UI, onboarding and handoff.

## Scope

One authorized Zalo Android production group. Prioritize fast retrieval by actual send day, then images and nearby text. Preserve individual messages, album order and uncertainty. A screen crop is never an original file. No scraping other conversations, login extraction, root, destructive phone operations, uploading real chat data, or resetting an archive to fix a scan. Keep ADB access local and opt-in. If the requested group cannot be identified, stop. No taps based on guessed coordinates.

## Coordination

- Fetch latest changes and inspect git status before editing. Work on a task branch when multiple contributors are active. Avoid reformatting unrelated files. Keep commits scoped and list concrete test results in the handoff.
- Public repository. Keep all real data, device dumps, identifiers, UI screenshots, local profiles, test exports and logs out of Git and CI. Never paste them into a remote AI session. Use only synthetic fixtures. Stage named files and inspect the staged diff.
- Add a regression test for each scanner change. Preserve the previous checkpoint on errors. Do not invent send times, silently skip gaps, or treat identical image hashes as identical orders.
- Run python -m unittest discover -s tests -v and node --check web/app.js. On Windows with Playwright and Edge run python tests/browser_smoke.py. GitHub Actions runs synthetic tests only, with no uploaded artifacts.
- Keep changes compatible with existing archives. Back up before migrations. Bump schema explicitly if changing an existing table. Never commit the backup.
