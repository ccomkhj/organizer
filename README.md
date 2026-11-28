# Organizer

A second brain for [Claude Code](https://claude.com/claude-code). What comes through Slack and Outlook becomes a private wiki of notes and to-dos, and you tick the to-dos off in TickTick.

![How it works](docs/flow.png)

![The life of one action](docs/day.png)

| Command | Does |
| --- | --- |
| `/sync` | Writes new Slack and Outlook messages into today's note, `wiki/daily/<date>.md` |
| `/today` | Briefing: what to do today and who you're waiting on. Ticks work that GitHub shows is done |
| `/lint` | Finds broken links and duplicate or stale to-dos |

Your notes live in a separate private repo cloned to `wiki/`. This repo holds only the skills.

## Setup

1. Clone your private notes repo into `wiki/` (`gh repo create <you>/organizer-wiki --private`).
2. Connect Slack and Microsoft 365 at claude.ai → Customize → Connectors.
3. Commit `wiki/identity.md`:
   ```md
   - Name: Ada Lovelace
   - Slack: `U01234567` (example.slack.com)
   - Mailbox: ada@example.com
   - GitHub org: `example-org`
   - Timezone: Europe/London
   ```
4. Connect TickTick. Register an app at https://developer.ticktick.com/manage with redirect URI `http://127.0.0.1:8642/callback`, then run:
   ```sh
   TICKTICK_CLIENT_ID=… TICKTICK_CLIENT_SECRET=… python3 skills/today/scripts/ticktick.py auth
   ```
5. Run `/sync`, then `/today`.

## Every weekday at 07:00

Create a routine at claude.ai/code/routines so the briefing runs without your laptop:

- **Repos:** this one and your notes repo, with pushes to `main` allowed on the notes repo.
- **Connectors:** Slack and Microsoft 365.
- **Network secret** on its cloud environment: Bearer, host `api.ticktick.com`, value from `~/.config/organizer/ticktick-token`.
- **Prompt:**
  ```
  You are running unattended — nobody will answer questions.
  1. In the organizer checkout, symlink the organizer-wiki checkout to ./wiki (ln -sfn). Never commit to organizer.
  2. Run /today as an unattended run (skills/today/SKILL.md, "Unattended runs").
  ```

Details: [`CLAUDE.md`](CLAUDE.md) and [`skills/`](skills/).

<sub>Images are illustrative, with fictional data. Sources and render script: `docs/src/`.</sub>
