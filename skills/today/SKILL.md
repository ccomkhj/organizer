---
name: today
description: Morning briefing from the wiki — open actions, what the user is waiting on, today's meetings, and ticks actions GitHub shows are already done; syncs first when the wiki is stale. Use when the user asks what is on their plate, what to do today, or for a briefing.
---

# What needs doing today

Every unchecked box in `wiki/daily/` lands in exactly one of the four briefing sections — nothing open goes unmentioned, nothing appears twice. Read `CLAUDE.md` for the wiki conventions.

## 1. Bring the wiki current

`git -C wiki pull --rebase --autostash` first. Syncs and ticks made by the other writer arrive this way. Then `date -u +%Y-%m-%dT%H:%MZ` and `cat wiki/.last-sync.*`. Oldest watermark over 12 hours old → say the wiki is `<n>h` stale and run `/sync` before briefing; it writes the notes for the days the window spans, and their new `- [ ]` lines join the open set. Under 12 hours → brief on the wiki as it stands.

Then `python3 skills/today/scripts/ticktick.py sync` — it ticks the boxes completed in TickTick and pushes new ones there (its docstring has the rules). It prints what moved; if it ticked anything, commit and push as `tick <date>`. Put its counts in the status line.

A failed source, a connector that will not resolve, or a failed TickTick sync never cancels the briefing: report it in the status line and brief on what the wiki holds. Then skim `wiki/index.md` for the live topics.

## 2. Collect the open loops

- `grep -rn '^- \[ \]' wiki/daily/` — open actions. The filename gives each one its age.
- `grep -rn -A20 '^## Waiting on' wiki/daily/` — what others owe the owner, and since when. A line naming a deadline ("by EOD 2026-08-26") is **overdue** once that date has passed.

## 3. Check GitHub for work already done

An action may be finished without anyone saying so in Slack. Look for evidence from two places, then tick what is plainly done. If `gh` is unauthenticated or a repo is unreachable, say so in the status line and skip the rest of this step.

**Cited PRs, anyone's.** Actions cite PRs as a full `https://github.com/ORG/REPO/pull/N` link, or as a bare `#N` with the repo named nearby (`pipelines PRs … #331`). Resolve each:

```sh
gh pr view <url> --json state,mergedAt,title,author,reviews
gh pr view <N> --repo <org>/<repo> --json state,mergedAt,title,author,reviews
```

`<org>` is the GitHub org in `wiki/identity.md`. A bare `#N` with no repo in the text is listed as unresolved.

**The owner's own activity** since the oldest open action was raised:

```sh
gh search prs --author @me --updated ">=<oldest open date>" --json repository,number,title,state,url,closedAt --limit 100
gh search commits --author "$(gh api user --jq .login)" --committer-date ">=<oldest open date>" --json repository,sha,commit,url --limit 100
```

Match a result to an open action when it shares a ticket id (`ENG-1618`), a cited PR, or the action's repo together with its client or subject (`acme-shop`, `min_replicas`). Only activity on or after the action's note date counts.

**Strong evidence ticks the box.** The line becomes `- [x] … · done per <PR or commit url> <date>`. Strong evidence means one of:

- the action *is* the PR (build, fix, deploy, merge, triage it) and the PR is merged;
- a review action, and the owner approved the PR or it merged;
- a merged PR of the owner's that cites the action's ticket or PR.

**Anything weaker leaves the box open with a tag**: `· PR #412 open`, `· PR #6 merged 2026-08-21` when the PR is only context for a follow-up ("raise `min_replicas` after PR #6"), `· PR #303 closed unmerged`. Each line carries one tag per PR, so update an existing tag rather than adding a second. A name in common is never enough to tick.

If anything was ticked, run `ticktick.py sync` (it completes those tasks), then commit and push as `tick <date>`. Ticked items leave the open set and are listed under `## Ticked from GitHub`.

## 4. Pull today's calendar

`mcp__claude_ai_Microsoft_365__outlook_calendar_search` for today, `order: oldest`. Times in the owner's timezone (`wiki/identity.md`) — the tool returns UTC. List only meetings still ahead. A meeting whose subject or attendees match an open action turns that action into prep work due before it.

## 5. Deliver the briefing

Scannable first, complete second: the owner reads the status line and `## Today`; the rest is there when needed. One line per item, two at most.

```md
**2026-08-27** · synced just now · 4 slack, 2 mail, 3 new actions · 13 open · 1 meeting left

**Meetings** — 09:30 Daily Stand Up Tech Team (Sam, Lee, Robin, Alex)

## Today — 5 of 13
1. **Start the `acme-shop` pipeline** — [[Dana Fischer]] blocked, cannot trigger from admin · `2026-08-26`
2. **Deploy + test api_server PR #104** — Sam waiting since yesterday · PR #104 open · `2026-08-26`

## Ticked from GitHub
- **Triage pipelines #303** — done per PR #303, merged 2026-08-26 · `2026-08-26`

## Waiting on — 8
- ⚠ **#integrations** — northwind plan feedback, was due EOD 2026-08-26 · nudge at standup
- [[Lee Moreau]] — northwind step 1 timeline · 1d
- [[Robin Hale]] — interview feedback · 1d; SSO admin role · 2d, not urgent

## Aging — 7+ days, 2
- **Answer Alex Novak's 10 questions** — 24d, external · `2026-08-03` — still live, or drop?

## Backlog — 6
- Raise `api-external-prod` min_replicas → 2-3 · PR #6 merged 2026-08-21 · `2026-08-21`
- `globex` import date — blocked on Dana naming it · `2026-08-24`
```

What the example cannot show:

- **Today** holds at most five, ranked: what someone else is blocked on or expecting, then prep for today's meetings, then the rest. The backticked date stands for `wiki/daily/<date>.md`.
- **Waiting on** is one line per person, items joined with `;`, each with its age in days; ⚠ lines sort first.
- **Aging** is every action open 7+ days that is not in Today. **Backlog** is everything else, so the four sections partition the open set exactly — an item that seems to need a fifth section belongs here.
- `## Ticked from GitHub` is omitted when empty. It lists what step 3 ticked, so a wrong tick can be undone. People are linked `[[Name]]` on first mention per section.

## 6. When the user acts on an item in chat

- **Marks it done** → check the box in its daily note and reply with the new open count and what moved into the top five.
- **Asks you to do it** → look at the target system's current state first: the line was written from a Slack fragment and may already be partly done. Then do it, check the box, and append the outcome to the line (`· ENG-1618, ENG-1597 created 2026-08-28`).

Each box checked here is committed and pushed as `tick <date>`, then `ticktick.py sync` completes its TickTick task. Otherwise the routine re-raises the action the next morning. Person pages (`## Owed to`) are not touched here; `/lint` reconciles them.

## Unattended runs

When the cloud routine runs this, nobody is in chat. Never ask, never wait.

- **Always sync** in step 1, whatever the watermarks say. A morning briefing that skips the night is the one failure this run exists to prevent.
- **Sync in full.** Follow every cursor, read the threads that carry a decision or a question, and refresh people pages, exactly as `/sync` says. Nobody is waiting on this run, so never sample or abridge. Anything left unread inside the window is lost for good once its watermark advances.
- **Load connector tools before calling them.** They may be deferred. Fetch each one with ToolSearch first, `outlook_send_mail` included. A tool counts as missing only when ToolSearch cannot find it.
- **Skip step 6.** Nobody is there to act in chat.
- **Deliver the briefing twice.** The owner's Slack id, workspace and mailbox are in `wiki/identity.md`.
  - **Slack DM** — `mcp__claude_ai_Slack__slack_send_message` with `channel_id` = the owner's Slack id. Send the status line, the meetings line, `## Today`, and any ⚠ waiting-on lines, then the session link. Write it in standard markdown (the tool converts it), with `[[Name]]` as plain names and at most 5000 characters.
  - **Email** — `mcp__claude_ai_Microsoft_365__outlook_send_mail` to the owner's mailbox, subject `Briefing <date>`, `bodyType: "html"`. Send the full briefing, then the session link.
- **Link every item to its note.** In both deliveries the backticked date becomes a link to that daily note, `[2026-08-26](https://github.com/ccomkhj/organizer-wiki/blob/main/daily/2026-08-26.md)`, so a line leads back to its source links. The repo is private, so only the owner can open it.
- **Session link** — `echo "https://claude.ai/code/${CLAUDE_CODE_REMOTE_SESSION_ID/#cse_/session_}"`.
- **Log the briefing.** Append `## [<date>] today | <n> open, <n> in Today | slack <permalink> · email sent` to `wiki/log.md`, naming a failed channel as `slack failed: <error>`. Take the permalink from what `slack_send_message` returns, or build it from the returned channel and `ts` (`https://<workspace>.slack.com/archives/<channel>/p<ts without the dot>`). Commit and push as `today <date>`. The wiki then records which briefing went out each morning, even though `/sync` skips it in the self-DM.
- **Failures are reported, never fatal.** A channel that fails is named in the other one (`Slack DM failed: <error>`) and never stops it. If both fail, say so in the transcript. A failed sync is reported in the status line of both, as in step 1.
