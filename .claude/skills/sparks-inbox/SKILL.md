---
name: sparks-inbox
description: "The Collaborative Sparks inbox for any member: collects everything in the CS repo and the Collaborative Sparks Garden project that needs you (issues and PRs assigned to you, review requests, @-mentions and plain-name mentions you haven't answered, open consent rounds, pull requests waiting for your consent, new issues and comments since your last run, Garden items due, coming due or gone quiet, and what to pick up next), drops the noise, ranks the rest, shows the queue, then works through it one item at a time with the facts, options and a recommendation, and acts only on your decision. Use for 'what needs me in Collaborative Sparks', 'sparks inbox', 'CS inbox', 'process the inbox', 'triage Collaborative Sparks', 'what should I work on next in Collaborative Sparks', or /sparks-inbox."
argument-hint: "[since YYYY-MM-DD] [--days N]"
---

# `/sparks-inbox`: the Collaborative Sparks inbox

**Status, 2026-11-30: v0.1.** Modelled on the Andamio Admin Team's `/admin-inbox`. Built so that any Collaborative Sparks member can run it from a clone of this repo. First time on a machine: follow [`SETUP.md`](SETUP.md).

<purpose>

Work in Collaborative Sparks arrives in many forms. Someone asks you something in a comment, sometimes by name and without an @. A pull request waits for your consent. A consent round sits open in an issue. A Garden item reaches its End date. And work you took on goes quiet. GitHub notifications catch only some of it, and an @-mention from months ago is easy to forget.

This skill sweeps all of it, ranks it, and works through it with you, **one item at a time, most urgent first, acting only on your decision.**

**You, the agent, collect, read, rank, draft and record. The member decides.** The runner is whoever is logged in to `gh`.

</purpose>

## How we work (the agreements this skill follows)

- **Coordination happens in this repo:** GitHub issues to coordinate, S3 consent to agree. Changes go through pull requests, and **a merge is the consent action, done by a person** ([agreement](../../../governance/agreements/2026-11-30-how-we-coordinate.md), consented in #89).
- **Consent in a pull request:** *Approve* = consent ("good enough for now, safe enough to try"). *Request changes* = an objection, with its reason and what would make it work. *Comment* = a concern.
- **Consent in an issue:** reply with *consent*, a *concern*, or an *objection* (with what would make it work for you).
- **Agent-written content carries `#sparkform`** at the end, unless the member rewrote it in their own words.

When the repo gains new agreements under `governance/agreements/`, read them at the start of each run and follow them over this file.

## Hard rules

1. **No action without the member's decision on that item.** Present, recommend, wait. A decision on one item never carries over to the next.
2. **Read the whole thread before presenting:** the body, every comment since the member's last word, and anything linked that the decision depends on (a PR's diff, an agreement, a related issue).
3. **Check whether it's already answered.** If the member or an agreement already answers it, say so and propose the short closing reply instead of re-deciding.
4. **Post only text the member has seen and approved, word for word.** That covers comments, reviews, labels, assignments, closing and merging.
5. **Never merge on the member's behalf** unless they ask for that specific merge. The merge is a person's consent action.
6. **Don't assign other people.** Ask, tag for visibility, and leave assignees to them.
7. **Write in the member's voice:** plain and short, with the decision or the answer first. No flattery and no filler.
8. **No personal data** in issues, comments or the repo beyond GitHub handles and first names.
9. **Messages outside GitHub** (Discord, email) are drafted, never sent, unless the member asks for that specific message.

<instructions>

## Step 1: Set the window

- With an argument, use it as `since`.
- Otherwise the collector reads the last run from `~/.local/state/collaborative-sparks/last-run-<login>.txt`. With no file, the window is the last 7 days.
- Say which window you're using.
- **Note the collection start time** (`date -u +%Y-%m-%dT%H:%M:%SZ`) just before Step 2. It becomes the next run's `since`, so replies that arrive while you work come up again.

## Step 2: Collect

```bash
git pull --ff-only
python3 -I .claude/skills/sparks-inbox/scripts/collect.py [--since <since>] [--days 7]
```

The script is read-only. It reads the repos in `members.json`, your GitHub notifications for them, and the Garden project.

**Signals:**

| Signal | Meaning |
|---|---|
| `assigned to you` | open item assigned to you |
| `review requested` | open PR asking for your review |
| `@-mentions you · date` | an @-mention after your last word, at any age while open |
| `names you (no @) · date` | your name or handle from `members.json`, written without the @, after your last word |
| `consent round awaiting you` | an issue asking for consent / concern / objection that you haven't replied to |
| `PR needs your consent` | another member's open, non-draft PR that you haven't approved or objected to since its last commit |
| `new review or comment on your PR` | someone responded to your PR in the window |
| `new issue` / `new PR` | opened by someone else in the window |
| `new comments in a thread you're in` | new comments in the window on a thread you've spoken in, are assigned to, or get notifications for |
| `milestone … due` | an open item of yours whose milestone is due within `--days` |
| `quiet since date` | an open item assigned to you with no activity for 21 days |

**Due or quiet on the Garden project:** your items that aren't Done, with an **End date** on or before today + `--days`, or **In progress** with no activity for 21 days. An item that is also in the inbox is presented once, as the inbox item.

**Next up** (after the inbox and the due items, so the run ends with what to pick up):
- **yours:** your Garden items in Backlog (prioritized) or In progress, not already in the inbox or the due list, sorted by Priority (P0, P1, P2, unset), then End date;
- **unclaimed:** the top five unassigned items in Backlog (prioritized), by Priority, then their order on the board;
- **hygiene:** a count of In progress items with no assignee, and of listed items with no Priority.

**Over-collection is expected.** A plain-name match can be a different person, or your name in a quote. Read before classing.

## Step 3: Triage

Read each thread (rule 2) and class it:

| Class | Meaning |
|---|---|
| **Consent** | A PR or consent round needs your consent, concern or objection |
| **Input** | Someone asked you something or asked for your view |
| **Review** | A PR review requested from you, beyond consent (code, content, wording) |
| **Your PR** | Feedback on your own PR to respond to or act on |
| **Due** | Garden or milestone work of yours due, coming due, or gone quiet |
| **Triage** | A new issue or PR nobody has picked up that falls in your area |
| **FYI** | Progress worth one line. No action |
| **Noise** | Drop it, but count it |

**Rank** Consent, Input, Review and Your PR items by:
1. a hard date (an event, a launch, a grant or funding deadline);
2. what it blocks (someone else is waiting on you);
3. age: the oldest unanswered first.

**Due items come next,** overdue first, then by End date. Triage items come last.

## Step 4: Show the queue

Two tables:
- **Inbox:** number, item (link), what it needs, since when.
- **Due:** number, item (link), why (End date and days left or overdue, or quiet since), Status.

Then **Next up:** your items, then the unclaimed ones, one line each with Priority and End date, plus the hygiene line.

Below them: one line per FYI item, each with links to its new comments (author, UTC time), and a count of the Noise dropped. Then go straight to item 1.

## Step 5: One item at a time

For each item, in rank order:
- **Heading:** `## N of M: #<n>, <plain title>`.
- **New comments, in full:** every comment and review by someone else since the member's last word, oldest first. Head each with the author, UTC time and link, then give the body as a quote block. Fetch them in full, because the collector truncates:
  ```bash
  gh api repos/<owner>/<repo>/issues/<n>/comments --paginate \
    --jq '.[]|select(.created_at > "<member last word>")|"**\(.user.login), \(.created_at)** · \(.html_url)\n\n\(.body)\n"'
  ```
  For a PR, also read the reviews (`gh api repos/<owner>/<repo>/pulls/<n>/reviews`) and the diff (`gh pr diff <n>`). If a comment runs past about 80 lines, show the first 80 and say where it continues.
- **The facts** that aren't in the comments: what the PR changes, what an agreement says, what a linked issue settled.
- **Why it needs the member:** the ask, who is waiting, and any date.
- **Options**, then **one recommendation with its reasoning.**
- **One question at the end.**

Then stop and wait.

**Due items** are presented the same way. Check at source first: if the work is already done, say so with the evidence. Then offer one of:
- **Do it now**, in this session, where the agent can do or draft it.
- **Close it as done**, with the evidence.
- **Re-plan it** with a new End date, saying what changed or what it waits on.
- **Hand it back:** unassign yourself, with a comment so the item isn't orphaned.
- **Put it On Hold.**

**Next up** comes last, after the inbox and due items. Don't walk it item by item. Ask once: "Which one do you want to pick up?" Recommend one with a reason (Priority, what it unblocks, what's already in motion). If the member picks an unclaimed item, offer to assign them, move it to In progress and set an End date, with their OK. If the hygiene line shows unset Priorities, offer to take setting them to the next sync with the other members, rather than setting them alone: priority is a shared decision.

**When the member decides:**
1. **Do it.** That means posting the approved comment or review (`gh issue comment`, `gh pr review --approve | --request-changes | --comment`), setting the Garden fields, or doing the work on a branch and opening a PR. Every PR that changes the repo follows the agreement: open it, request the members' review, and never self-merge without consent.
2. **Confirm in one or two lines** what changed, with links.
3. **Present the next item.**

"Skip", "later" or "nothing needed": note it for the summary and move on. If the member says a standing item needs nothing (an old mention, a PR they won't review), add it to `~/.local/state/collaborative-sparks/dismissed-<login>.tsv` as `<owner>/<repo>#<n><TAB><UTC now>`. It stays quiet until something new happens on it.

**Garden fields** (Status, End date) are set through the project:
```bash
gh project item-list 5 --owner ODIN-Initiative --format json   # find the item id
gh project item-edit --project-id <id> --id <item> --field-id <field> --date YYYY-MM-DD
```
Read the field and option ids with `gh project field-list 5 --owner ODIN-Initiative --format json`. Read the value back after setting it.

## Step 6: Close the run

- **Re-collect** with `--since <collection start>` and present anything new before the summary.
- **Summary:** what was decided and posted (links), what was skipped, what is waiting on someone else, and each Due item that is still due.
- **Write the collection start time** to `~/.local/state/collaborative-sparks/last-run-<login>.txt` (create the folder if needed).
- If the member keeps a daily note or log, offer one line for it.

</instructions>

## Joining

To be treated as a member (plain-name mentions, PR consent checks), add yourself to [`members.json`](members.json) through a pull request:

```json
"your-github-login": { "names": ["Your first name", "any handle people use for you"] }
```

Use names people actually write in comments. A short, common word as a name will over-collect.

To cover a new repo, such as the website once it moves to its own repository (agreement point 3), add it to `repos`.

## Notes

- **Count mode, for other rituals** (a morning check, a status line): `collect.py --count` prints one line, `needs you N · due N · assigned N · fyi N`, followed by the keys of the items that need you. `--count --json` prints the same as one JSON object. "Needs you" means a review request, an @- or name mention after your last word, an open consent round, a PR waiting for your consent, a new review on your PR, or a milestone coming due. Count mode is read-only and doesn't move the last-run time, so the full run still sees everything. When the count says something needs you, run `/sparks-inbox`.

- **Next up is only as good as the Garden.** It reads Status, Assignees, Priority and End date. While those are mostly empty, "unclaimed" falls back to board order.
- The collector needs `gh` logged in with read access to the repos and the ODIN-Initiative project. Run `gh auth refresh -s read:project` if the Garden section warns.
- To run it from anywhere, symlink the folder into `~/.claude/skills/sparks-inbox` and run the script by its full path from a clone.

#sparkform
