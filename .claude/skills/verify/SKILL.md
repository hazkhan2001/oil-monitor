---
name: verify
description: Check an oil-monitor change end to end before calling it done. Use after any edit to monitor/, brief/, config.py, the run_*.py scripts, or the GitHub workflows.
---

# Verify an oil-monitor change

1. **Tests** (seconds, no internet): `python -m pytest -q`
   They include a full offline run with made-up data.
2. **Live data** (needs internet, only if you touched PortWatch or EIA code):
   `python run_daily.py --only portwatch,eia`
   then open the CSVs in `output/sheet/` and check the newest dates and that
   counts look like ship counts. If the network blocks it, say it was not run.
3. **The brief page** (only if you touched `brief/`): render it with a downloaded
   copy of the sheet and look at a screenshot at desktop and phone width:
   `python -I brief/render.py SHEET.xlsx brief/example_notes.json out.html`
4. **Workflows** (only if you touched `.github/workflows/`): re-read the cron line
   in UTC and convert it to New York time for summer and winter.

Then check: no secrets or personal data in `git diff`, `state/` unchanged, and a
new source that fails is logged rather than crashing the run.
