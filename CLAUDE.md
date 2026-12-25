# Oil Monitor: ground rules

Read `README.md` for the code map and `brief/MORNING.md` for the morning run.

- No syntax lessons. When something is built or changed, end with a short
  architecture note: the overall design, what was added, where it sits and why.
  Existing `LESSON:` comments can stay; do not add new ones.
- Never estimate or fill a missing number. Say it is missing.
- Each data source runs in its own step, so one failure is logged in `Run_Log`
  and does not stop the rest.
- `state/` is written by GitHub Actions. Do not edit it by hand, and pull before pushing.
- Work on a branch. Scheduled jobs run from `main` every day.
- This repo is **public**. See `docs/SECURITY.md` before adding anything.

Principles: `docs/PRODUCT.md`, `docs/DESIGN.md`, `docs/SECURITY.md`.
Before calling a change done, run the `verify` skill in `.claude/skills/verify/`.
