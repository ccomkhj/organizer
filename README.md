# Organizer

A second brain for [Claude Code](https://claude.com/claude-code). It reads what came through your Slack and Outlook and writes it down as a wiki of exchanges, decisions and open actions. Three flows:

- `/sync` — sweep everything since the last sync into `wiki/daily/<today>.md`
- `/today` — collect the open actions across those notes, say what needs doing, and mirror them into a TickTick list — completing a task there ticks the box in its daily note
- `/lint` — health-check the wiki: dangling links, duplicate or stale actions, topics due for promotion

![How it works: Slack and Outlook flow into a private wiki via /sync; the wiki syncs both ways with TickTick; /today sends a briefing and ticks work GitHub shows is done](docs/flow.png)

![A day in it: the daily note /sync writes, the briefing /today sends, and the same actions as tagged TickTick tasks](docs/day.png)

<sub>Illustrative, with fictional names and data. Sources in `docs/src/`; re-render with `docs/src/render.sh`.</sub>

Your notes stay out of this repo. `wiki/` is a clone of a separate private repo and is ignored here, so only the skills and the conventions are public.

## Setup

1. Create a private repo for the notes and clone it into `wiki/`:

   ```sh
   gh repo create <you>/organizer-wiki --private
   git clone git@github.com:<you>/organizer-wiki.git wiki
   ```

   Every flow that writes the wiki pulls it first and pushes `main` after. That is how the cloud routine and your laptop stay in step.
2. Connect the Slack and Microsoft 365 connectors at claude.ai → Customize → Connectors. The same connectors serve Claude Code on your laptop and in the cloud.
3. Create `wiki/identity.md` and commit it to the wiki repo. It is the only place your identity lives:

   ```md
   # Identity

   - Name: Ada Lovelace
   - Slack: `U01234567` (example.slack.com)
   - Mailbox: ada@example.com (Microsoft 365 / Outlook)
   - GitHub org: `example-org`
   - Timezone: Europe/London
   ```

4. Run `/sync`. First run sweeps the last 24 hours and writes a `wiki/.last-sync.<source>` watermark per source; every run after that picks up where the last one stopped.
5. Connect TickTick: register an app at https://developer.ticktick.com/manage with redirect URI `http://127.0.0.1:8642/callback`, then

   ```sh
   TICKTICK_CLIENT_ID=… TICKTICK_CLIENT_SECRET=… python3 skills/today/scripts/ticktick.py auth
   ```

   It saves the token to `~/.config/organizer/ticktick-token`; the first sync creates an `Organizer` list.
6. Run `/today` for the briefing.

## TickTick

Tick actions on your phone; the daily notes stay the source of truth. `ticktick.py sync` runs inside `/sync` and `/today` (laptop and cloud) and reconciles both ways:

| Happens | Becomes |
| --- | --- |
| new `- [ ]` in a daily note | task in the `Organizer` list — title is the action, description keeps the source links |
| task completed in TickTick | `- [x]` in its note |
| task deleted in TickTick | `- [x] … · dropped in TickTick <date>` |
| box checked, or line removed by `/lint` | task completed |
| line edited (`· re-raised`) | task retitled |

`wiki/.ticktick.json` maps tasks to boxes and travels with the wiki, so both writers share it. A tick in TickTick reaches the wiki at the next sync, not instantly.

## Layout

| Path | What |
| --- | --- |
| `skills/` | The three skills. `.claude/skills` is a symlink here, so anything you add is picked up. Connector specifics live in `skills/sync/sources/`; `skills/today/scripts/ticktick.py` is the two-way TickTick sync (stdlib Python, `python3 skills/today/scripts/ticktick.py auth|sync`). |
| `CLAUDE.md` | Wiki layout and note conventions — read by every run. |
| `wiki/` | Your notes: `daily/`, `topics/`, `people/`, plus `index.md` (catalog) and `log.md` (what happened when). A clone of your private wiki repo, ignored here. |

## Scheduling

A Claude Code routine runs the morning briefing in the cloud, so the laptop can stay off. Create it with `/schedule` or at claude.ai/code/routines:

- **Repos** — this one and your wiki repo. Allow unrestricted branch pushes on the wiki repo: each run clones `main`, so the sync must land there.
- **Connectors** — Slack and Microsoft 365 only.
- **Network secret** — on the routine's cloud environment: type Bearer, host `api.ticktick.com`, value = the contents of `~/.config/organizer/ticktick-token`. Without it the briefing still goes out, reporting the TickTick sync as failed.
- **Schedule** — weekdays 07:00 in your timezone.
- **Prompt**:

  ```
  You are running unattended — nobody will answer questions.
  1. In the organizer checkout, symlink the organizer-wiki checkout to ./wiki (ln -sfn). Never commit to organizer.
  2. Run /today as an unattended run (skills/today/SKILL.md, "Unattended runs").
  ```

Each run syncs, pushes the wiki, and sends the briefing as a Slack DM and an email to yourself. The laptop is the second writer: `/today` pulls first and pushes what it ticks. Tasks you complete in TickTick reach the wiki at the next `/sync` or `/today`, laptop or cloud.

## Adding to it

The setup is deliberately small: three skills, one conventions file, markdown checkboxes as the only state. To add a source (calendar, Linear, GitHub), drop a `skills/sync/sources/<name>.md` describing its sweep and quirks, list it in `skills/sync/SKILL.md`, and add a section to the daily-note template — it gets its own `.last-sync.<name>` watermark and nothing else needs to know about it.
