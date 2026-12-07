#!/usr/bin/env python3
"""Collect a Collaborative Sparks member's inbox: everything in the CS repos and the Garden
project that may need them.

Read-only. Uses the gh CLI (already authenticated as the member). Prints markdown, one block per
candidate, with the signals that put it there and the new comments from other people.

Sources:
  * open issues and PRs in the CS repos that are assigned to you, request your review, or
    @-mention you;
  * everything in the CS repos updated since the window opened (new issues, new comments);
  * your GitHub notifications for the CS repos (they reach closed threads too);
  * the Collaborative Sparks Garden project: your items with an End date due or coming due,
    and your In progress items that have gone quiet;
  * milestones with a due date coming up that hold open items of yours.

Standing checks ignore the window, so nothing that went quiet is lost:
  * open items assigned to you;
  * an @-mention or a name mention (from members.json, no @ needed) after your last comment;
  * open consent rounds (an issue that asks for consent / concern / objection) you haven't answered;
  * open pull requests by another member that you haven't approved or objected to since the last
    commit: in CS a merge is the consent action, so every member's consent is asked for.

A standing item you decide needs nothing is dismissed in
~/.local/state/collaborative-sparks/dismissed-<login>.tsv (key<TAB>UTC time); it comes back only
when something new happens on it after that time.

Usage:
  python3 -I .claude/skills/sparks-inbox/scripts/collect.py --since 2026-11-23 [--login xeeban] [--days 7] [--json]
  python3 -I .claude/skills/sparks-inbox/scripts/collect.py --count [--json]   # one line for other rituals

--count prints only the totals: items that need you (a question, mention, consent round, PR consent
or review, milestone), Garden items due or quiet, open items assigned to you, and FYI-only items.
With --json it prints them as one JSON object, with the keys of the items that need you.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.path.dirname(HERE), "members.json")
STATE = os.path.expanduser("~/.local/state/collaborative-sparks")
BOTS = re.compile(r"github-actions|\[bot\]$|copilot|coderabbit|dependabot|vercel|netlify", re.I)
CONSENT_ROUND = re.compile(r"consent round|\bconsent\b.{0,40}\bconcern\b.{0,40}\bobjection|reply with \*?consent", re.I | re.S)
QUIET_DAYS = 21
# Signals that ask something of you (used by --count); the rest are FYI.
ACTION = ("review requested", "@-mentions you", "names you", "consent round awaiting you",
          "PR needs your consent", "new review or comment on your PR", "milestone")

FIELDS = """
      ... on Issue{ __typename number title url state createdAt updatedAt body
        repository{nameWithOwner} author{login}
        labels(first:20){nodes{name}}
        assignees(first:10){nodes{login}}
        milestone{title dueOn}
        comments(last:50){nodes{author{login} createdAt body url}} }
      ... on PullRequest{ __typename number title url state isDraft createdAt updatedAt body
        repository{nameWithOwner} author{login}
        labels(first:20){nodes{name}}
        assignees(first:10){nodes{login}}
        milestone{title dueOn}
        commits(last:1){nodes{commit{committedDate}}}
        reviewRequests(first:10){nodes{requestedReviewer{... on User{login}}}}
        reviews(last:30){nodes{author{login} createdAt state body url}}
        comments(last:50){nodes{author{login} createdAt body url}} }
"""
QUERY = "query($q:String!,$endCursor:String){ search(query:$q,type:ISSUE,first:40,after:$endCursor){ pageInfo{hasNextPage endCursor} nodes{" + FIELDS + "} } }"
ONE = "query($o:String!,$r:String!,$n:Int!){ repository(owner:$o,name:$r){ issueOrPullRequest(number:$n){" + FIELDS + "} } }"
PROJECT = """query($org:String!,$num:Int!,$endCursor:String){ organization(login:$org){ projectV2(number:$num){
  items(first:100,after:$endCursor){ pageInfo{hasNextPage endCursor} nodes{
    end:fieldValueByName(name:"End date"){... on ProjectV2ItemFieldDateValue{date}}
    status:fieldValueByName(name:"Status"){... on ProjectV2ItemFieldSingleSelectValue{name}}
    role:fieldValueByName(name:"Role"){... on ProjectV2ItemFieldSingleSelectValue{name}}
    priority:fieldValueByName(name:"Priority"){... on ProjectV2ItemFieldSingleSelectValue{name}}
    content{ ... on Issue{number title url state updatedAt repository{nameWithOwner} assignees(first:10){nodes{login}}}
             ... on PullRequest{number title url state updatedAt repository{nameWithOwner} assignees(first:10){nodes{login}}}
             ... on DraftIssue{title updatedAt assignees(first:10){nodes{login}}} } } } } } }"""
NOTIFY = {"mention", "team_mention", "review_requested", "assign", "author", "comment", "manual"}


def gh(args, soft=False):
    r = subprocess.run(["gh"] + args, capture_output=True, text=True)
    if r.returncode != 0:
        if soft:
            print(f"warning: gh {' '.join(args[:2])}… failed: {r.stderr.strip()[:200]}", file=sys.stderr)
            return ""
        sys.exit(f"gh {' '.join(args[:3])}… failed: {r.stderr.strip()}")
    return r.stdout


def pages(out, path):
    for chunk in out.replace('}{"data"', '}\n{"data"').split("\n"):
        if chunk.strip():
            d = json.loads(chunk)["data"]
            for p in path:
                d = d[p]
            yield from (n for n in d["nodes"] if n)


def search(q):
    return list(pages(gh(["api", "graphql", "--paginate", "-f", f"q={q}", "-f", f"query={QUERY}"]),
                      ["search"]))


def fetch(key):
    repo, num = key.split("#")
    o, r = repo.split("/")
    out = gh(["api", "graphql", "-f", f"o={o}", "-f", f"r={r}", "-F", f"n={num}", "-f", f"query={ONE}"], soft=True)
    return json.loads(out)["data"]["repository"]["issueOrPullRequest"] if out else None


def notifications(since, repos):
    out = gh(["api", "--paginate", f"notifications?all=true&since={since}",
              "--jq", ".[] | [.reason, .repository.full_name, .subject.type, .subject.url] | @tsv"], soft=True)
    found = {}
    for line in out.split("\n"):
        reason, repo, kind, url = (line.split("\t") + ["", "", "", ""])[:4]
        if reason in NOTIFY and repo in repos and kind in ("Issue", "PullRequest") and url:
            found.setdefault(f"{repo}#{url.rsplit('/', 1)[1]}", reason)
    return found


def login_of(x):
    return ((x or {}).get("author") or {}).get("login") or "ghost"


def name_pattern(me, members):
    """Your @login, plus the plain names and handles you go by (members.json), as whole words."""
    names = [me] + members.get(me, {}).get("names", [])
    alts = "|".join(re.escape(n) for n in sorted(set(names), key=len, reverse=True))
    return re.compile(rf"(?<![\w/-])@?(?:{alts})\b", re.I), re.compile(rf"@{re.escape(me)}\b", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", help="YYYY-MM-DD or ISO time (UTC); default: last run, else 7 days ago")
    ap.add_argument("--login", help="GitHub login of the runner (default: gh api user)")
    ap.add_argument("--days", type=int, default=7, help="how far ahead counts as coming due (default 7)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--count", action="store_true", help="print only the totals (one line; JSON with --json)")
    a = ap.parse_args()

    cfg = json.load(open(CONFIG))
    repos = cfg["repos"]
    members = cfg.get("members", {})
    me = a.login or gh(["api", "user", "--jq", ".login"]).strip()
    if me not in members:
        print(f"warning: @{me} isn't in members.json, so only @-mentions count as mentions and PR consent "
              "isn't checked. Add yourself (see SKILL.md, 'Joining').", file=sys.stderr)
    since = a.since
    if not since:
        try:
            since = open(os.path.join(STATE, f"last-run-{me}.txt")).read().strip()
        except OSError:
            since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if "T" not in since:
        since += "T00:00:00Z"
    today = dt.date.today()
    horizon = today + dt.timedelta(days=a.days)
    dismissed = {}
    try:
        for line in open(os.path.join(STATE, f"dismissed-{me}.tsv")):
            k, _, t = line.strip().partition("\t")
            if k and not k.startswith("#"):
                dismissed[k] = t
    except OSError:
        pass
    named, at_me = name_pattern(me, members)
    scope = " ".join(f"repo:{r}" for r in repos)

    nodes = []
    nodes += search(f"{scope} is:open assignee:{me}")
    nodes += search(f"{scope} is:open review-requested:{me}")
    nodes += search(f"{scope} is:open mentions:{me}")
    nodes += search(f"{scope} is:open is:pr")  # consent check needs every open PR
    nodes += search(f"{scope} updated:>={since[:10]}")
    notified = notifications(since, set(repos))
    have = {f"{n['repository']['nameWithOwner']}#{n['number']}" for n in nodes}
    nodes += [x for x in (fetch(k) for k in notified if k not in have) if x]

    seen, cands = set(), []
    for n in nodes:
        key = f"{n['repository']['nameWithOwner']}#{n['number']}"
        if key in seen:
            continue
        seen.add(key)
        is_pr = n["__typename"] == "PullRequest"
        is_open = n["state"] == "OPEN"
        author = login_of(n)
        comments = [c for c in n["comments"]["nodes"] + (n.get("reviews") or {}).get("nodes", [])
                    if not BOTS.search(login_of(c))]
        mine = [c["createdAt"] for c in comments if login_of(c) == me]
        last_me = max(mine + ([n["createdAt"]] if author == me else []), default="")
        others_after = sorted((c for c in comments if login_of(c) != me and c["createdAt"] > last_me
                               and (c.get("body") or "").strip()), key=lambda c: c["createdAt"])
        new_in_window = [c for c in others_after if c["createdAt"] >= since]
        quiet_until = dismissed.get(key, "")
        signals = []

        assignees = {x["login"] for x in n["assignees"]["nodes"]}
        if is_open and me in assignees:
            signals.append("assigned to you")
        if is_pr and is_open and me in {(r.get("requestedReviewer") or {}).get("login")
                                       for r in n["reviewRequests"]["nodes"]}:
            signals.append("review requested")

        # Mentions after your last word, with or without the @, at any age while open.
        texts = [(c["createdAt"], c.get("body") or "", login_of(c)) for c in others_after]
        if author != me and n["createdAt"] > last_me:
            texts.append((n["createdAt"], n.get("body") or "", author))
        at = [t for t, b, _ in texts if at_me.search(b)]
        plain = [t for t, b, _ in texts if named.search(b) and not at_me.search(b)]
        for kind, hits in (("@-mentions you", at), ("names you (no @)", plain)):
            if hits and (is_open or max(hits) >= since) and max(hits) > quiet_until:
                signals.append(f"{kind} · {max(hits)[:10]}")

        # Open consent rounds you haven't answered.
        # A round addressed to named members only asks them; an unaddressed round asks every member.
        body = n.get("body") or ""
        addressed = {m for m in members if name_pattern(m, members)[0].search(body)}
        if (is_open and not is_pr and author != me and me in members and CONSENT_ROUND.search(body)
                and (not addressed or me in addressed) and not mine and n["createdAt"] > quiet_until):
            signals.append("consent round awaiting you")

        # Pull requests: a merge is the consent action, so each member's consent is asked for.
        if is_pr and is_open and not n.get("isDraft") and author != me and me in members:
            last_commit = max((x["commit"]["committedDate"] for x in n["commits"]["nodes"]), default=n["createdAt"])
            mine_r = [r for r in n["reviews"]["nodes"] if login_of(r) == me
                      and r["state"] in ("APPROVED", "CHANGES_REQUESTED") and r["createdAt"] >= last_commit]
            if not mine_r and author in members and max(last_commit, n["createdAt"]) > quiet_until:
                signals.append("PR needs your consent (approve, request changes, or comment a concern)")
        if is_pr and is_open and author == me and new_in_window:
            signals.append("new review or comment on your PR")

        if key in notified and notified[key] not in ("author", "comment"):
            signals.append(f"notification: {notified[key]}")
        if (n["createdAt"] >= since and author != me and not BOTS.search(author)):
            signals.append("new " + ("PR" if is_pr else "issue"))
        elif new_in_window and (last_me or me in assignees or key in notified):
            signals.append("new comments in a thread you're in")

        m = n.get("milestone") or {}
        if is_open and me in assignees and m.get("dueOn"):
            due = dt.date.fromisoformat(m["dueOn"][:10])
            if due <= horizon:
                signals.append(f"milestone '{m['title']}' due {due} ({(due - today).days:+d} days)")
        if is_open and me in assignees and n["updatedAt"][:10] < str(today - dt.timedelta(days=QUIET_DAYS)):
            signals.append(f"quiet since {n['updatedAt'][:10]}")

        if not signals:
            continue
        if not is_open and not new_in_window:
            continue
        cands.append({
            "key": key, "title": n["title"], "url": n["url"], "state": n["state"],
            "kind": "PR" if is_pr else "issue", "signals": signals,
            "your_last_word": last_me[:16],
            "new_from_others": [
                {"by": login_of(c), "at": c["createdAt"][:16], "state": c.get("state", ""), "url": c.get("url", ""),
                 "text": re.sub(r"\s+", " ", c["body"])[:600]} for c in others_after[-5:]],
        })

    # The Garden project: dates and quiet work, then what to pick up next.
    due, next_mine, next_open, orphans = [], [], [], []
    proj = cfg.get("project")
    if proj:
        out = gh(["api", "graphql", "--paginate", "-f", f"org={proj['org']}", "-F", f"num={proj['number']}",
                  "-f", f"query={PROJECT}"], soft=True)
        items = list(pages(out, ["organization", "projectV2", "items"])) if out else []
        for it in items:
            c = it.get("content") or {}
            who = {x["login"] for x in (c.get("assignees") or {}).get("nodes", [])}
            status = (it.get("status") or {}).get("name") or ""
            if status.lower().startswith("done") or c.get("state") in ("CLOSED", "MERGED"):
                continue
            end = (it.get("end") or {}).get("date")
            ref = f"{c['repository']['nameWithOwner']}#{c['number']}" if c.get("number") else "draft item"
            row = {"key": ref, "title": c.get("title", ""), "url": c.get("url", ""), "status": status,
                   "role": (it.get("role") or {}).get("name") or "", "end": end or "",
                   "priority": (it.get("priority") or {}).get("name") or "", "_pos": len(next_open) + len(orphans)}
            active = status.lower().startswith(("backlog", "in progress"))
            if me not in who:
                if not who and status.lower().startswith("backlog"):
                    next_open.append(row)
                elif not who and status.lower().startswith("in progress"):
                    orphans.append(row)
                continue
            if active:
                next_mine.append(row)
            if end and dt.date.fromisoformat(end) <= horizon:
                row["why"] = f"End date {end} ({(dt.date.fromisoformat(end) - today).days:+d} days)"
                due.append(row)
            elif status.lower().startswith("in progress") and (c.get("updatedAt") or "")[:10] < str(today - dt.timedelta(days=QUIET_DAYS)):
                row["why"] = f"In progress, quiet since {(c.get('updatedAt') or '')[:10]}"
                due.append(row)
        due.sort(key=lambda r: r["end"] or "9999")
        rank = lambda r: (r["priority"] or "P9", r["end"] or "9999", r["_pos"])
        dkeys = {r["key"] for r in due} | {c["key"] for c in cands}
        next_mine = sorted((r for r in next_mine if r["key"] not in dkeys), key=rank)
        next_open = sorted(next_open, key=rank)[:5]

    weight = {"consent round awaiting you": 6, "review requested": 5, "assigned to you": 3, "new PR": 2, "new issue": 2}
    for c in cands:
        c["_w"] = sum(6 if s.startswith(("@-mentions", "PR needs your consent")) else
                      4 if s.startswith(("names you", "milestone", "new review")) else weight.get(s, 1)
                      for s in c["signals"])
    cands.sort(key=lambda c: -c.pop("_w"))

    if a.count:
        needs = [c["key"] for c in cands if any(s.startswith(ACTION) for s in c["signals"])]
        assigned = sum(1 for c in cands if "assigned to you" in c["signals"] and c["key"] not in needs)
        fyi = len(cands) - len(needs) - assigned
        if a.json:
            print(json.dumps({"login": me, "since": since, "needs_you": len(needs), "due": len(due),
                              "assigned": assigned, "fyi": fyi, "needs_you_items": needs}))
        else:
            print(f"needs you {len(needs)} · due {len(due)} · assigned {assigned} · fyi {fyi}"
                  + (f" · {', '.join(needs)}" if needs else ""))
        return
    if a.json:
        print(json.dumps({"login": me, "since": since, "horizon": str(horizon), "candidates": cands, "due": due,
                          "next_mine": next_mine, "next_unclaimed": next_open,
                          "in_progress_unassigned": len(orphans)}, indent=1))
        return
    print(f"# Collaborative Sparks inbox for @{me} since {since} (coming due = by {horizon})\n")
    print(f"## Inbox: {len(cands)} candidates\n")
    for c in cands:
        print(f"### {c['key']} [{c['kind']} {c['state']}] {c['title']}")
        print(f"{c['url']} · signals: {'; '.join(c['signals'])} · your last word: {c['your_last_word'] or 'none'}")
        for x in c["new_from_others"]:
            print(f"- {x['by']} {x['at']} {x['state']} {x['url']}: {x['text']}")
        print()
    print(f"## Due or quiet on the Garden project: {len(due)}\n")
    for r in due:
        print(f"- {r['key']} {r['title']} · {r['why']} · Status: {r['status'] or '—'} · Role: {r['role'] or '—'} · {r['url']}")
    if proj:
        print(f"\n## Next up: yours on the Garden (Backlog or In progress), by Priority then End date: {len(next_mine)}\n")
        for r in next_mine:
            print(f"- {r['key']} {r['title']} · {r['status']} · Priority: {r['priority'] or 'unset'} · End: {r['end'] or '—'} · {r['url']}")
        print(f"\n## Next up: unclaimed in Backlog (prioritized), top {len(next_open)}\n")
        for r in next_open:
            print(f"- {r['key']} {r['title']} · Priority: {r['priority'] or 'unset'} · {r['url']}")
        unset = sum(1 for r in next_mine + next_open if not r["priority"])
        if orphans or unset:
            print(f"\nHygiene: {len(orphans)} Garden items are In progress with no assignee; "
                  f"{unset} of the items above have no Priority.")


if __name__ == "__main__":
    main()
