# Oil Monitor: ground rules

Read `README.md` for the code map and `brief/MORNING.md` for the morning run.

- The owner is learning Python. Explain new syntax and why
  the code is structured the way it is. Existing files carry `LESSON:` notes; keep that habit.
- Never estimate or fill a missing number. Say it is missing.
- Each data source runs in its own step, so one failure is logged in `Run_Log`
  and does not stop the rest.
- `state/` is written by GitHub Actions. Do not edit it by hand, and pull before pushing.
- Work on a branch. Scheduled jobs run from `main` every day.
- This repo is **public**. See `docs/SECURITY.md` before adding anything.

Principles: `docs/PRODUCT.md`, `docs/DESIGN.md`, `docs/SECURITY.md`.
Before calling a change done, run the `verify` skill in `.claude/skills/verify/`.
