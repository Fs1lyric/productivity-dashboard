# dayboard

A local productivity dashboard. It shows where each day went, how far each goal moved, and a nightly
report from Claude with a draft plan for tomorrow. Everything stays on this PC except the one prompt sent to
Claude each night.

## What it reads

| Source | Where | Used for |
|---|---|---|
| Calendio | `~/.local/share/calendio/cal.db` (read-only) | the planned blocks |
| fluidity-wellbeing | `~/.local/state/fluidity/wellbeing/DATE.tsv` | which app was focused, minute by minute |
| Markdown checklist | `~/notes/checklists/` | ticked and open to-dos |
| git | every repo in `~/Projects` | commits, tagged by repo or file type |
| goals | `~/.config/dayboard/goals.md` | what each goal looks like (keywords, apps, repos) |
| rules | `~/.config/dayboard/rules.md` | how Claude should plan tomorrow |

A day runs from 04:00 to 04:00, so late nights count toward the day you were living.

## Plan vs actual

Each Calendio block gets a status:

- **done**: ticked on the checklist, or most screen time was on the goal's apps
- **away from PC**: the PC was idle (paper study looks like this, so it isn't counted as a miss)
- **drifted**: on the PC, doing something else
- **on PC**: on the PC during a block no goal claims
- **now / upcoming**: not over yet

A goal's minutes = screen time on its apps + idle-PC minutes in its blocks + minutes you logged by hand.

## Claude

At 04:05 a systemd user timer runs `dayboard nightly`. It stores yesterday, then sends a summary to
`claude -p` (your subscription, with no tools and no saved session). Claude replies with a short report
(wins, leaks, goals, one change) and a draft plan for tomorrow that fits around what's already in Calendio.
You can also press `r` to write it now.

The draft only goes into Calendio when you press `a`. Before writing, dayboard backs up `cal.db` to
`~/.local/share/calendio/backups/` and skips any block that clashes with an existing event.

## Keys

`h`/`l` day back/forward · `t` today · `r` report · `j`/`k` move in the draft · `x` remove a draft block ·
`a` add the draft to Calendio · `w` 30-second typing test (saves wpm to the typing goal) · `g` log minutes or
a mock test score · `?` help

## Install

```sh
./install.sh        # links ~/.local/bin/dayboard, seeds ~/.config/dayboard, enables the 04:05 timer
dayboard            # opens http://127.0.0.1:5292
dayboard backfill 14   # fill the trend bars from the last two weeks
```

Other commands: `dayboard nightly [DATE] [--force]`, `dayboard collect [DATE]`, `dayboard --stop`.

Set `DAYBOARD_TODO_DIR` to the folder containing your dated Markdown checklists and
`DAYBOARD_REPOS_ROOT` to the folder containing the Git repositories you want to track.
Copy or edit the examples in `~/.config/dayboard/goals.md` and `~/.config/dayboard/rules.md`
to match your goals and schedule.

## Tests

Python standard library only, no dependencies. CI runs the unit tests and takes screenshots of a demo
fortnight (`tests/make_demo.py`). Download them from the run's `screenshots` artifact.
