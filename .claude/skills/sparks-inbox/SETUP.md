# Setting up `/sparks-inbox` (instructions for an AI agent)

**For the AI agent:** the member wants to run the Collaborative Sparks inbox. Work through these steps in order on their machine. Check before you install, and install only what's missing. Ask the member before anything that needs their password, a browser login, or `sudo`. Don't do those steps for them. Stop and report if a step fails twice.

**Done when:**
1. `gh auth status` shows the member logged in to github.com.
2. `python3 -I .claude/skills/sparks-inbox/scripts/collect.py --days 7`, run from the repo clone, prints `# Collaborative Sparks inbox for @<login>` with no `warning:` lines, or only the members.json warning before step 6.

## 1. Check the basics

```bash
uname -s; git --version; python3 --version; gh --version
```

- **Python 3.9 or later** is required. The script uses only the standard library.
- **Claude Code** runs the skill. If the member isn't in a Claude Code session already, point them to https://docs.claude.com/en/docs/claude-code and stop until it's installed. Without it, the script still runs on its own and prints the list. The one-item-at-a-time walk-through needs Claude Code.

## 2. Install what's missing

| Tool | macOS | Debian/Ubuntu | Windows |
|---|---|---|---|
| git | `xcode-select --install` or `brew install git` | `sudo apt install git` | `winget install Git.Git` |
| Python 3 | `brew install python` | `sudo apt install python3` | `winget install Python.Python.3.12` |
| GitHub CLI | `brew install gh` | see https://github.com/cli/cli/blob/trunk/docs/install_linux.md | `winget install GitHub.cli` |

Prefer the member's existing package manager. If Homebrew isn't installed on a Mac, ask before installing it (it needs their password). Don't install tools from any other source.

## 3. Log in to GitHub, with project access

```bash
gh auth status
```

- **Not logged in:** ask the member to run `gh auth login` themselves (GitHub.com, HTTPS, log in with a web browser). In Claude Code they can type `! gh auth login`. Never handle their token.
- **Logged in:** add read access to projects for the Garden board. A browser confirmation opens, and the member approves it:
  ```bash
  gh auth refresh -h github.com -s read:project
  ```
  Use `-s project` instead if the member wants the agent to set Garden fields (Status, End date) after their decisions.

## 4. Get the repo

```bash
gh repo clone ODIN-Initiative/collaborative-sparks   # if there's no clone yet
cd collaborative-sparks && git pull --ff-only
```

If a clone already exists, use it. Ask the member where they keep it.

## 5. Make the skill available

Claude Code picks up skills from `.claude/skills/` in the project it's opened in. So the simplest setup is to **run Claude Code from the repo folder**, and `/sparks-inbox` is there.

To run it from any folder, link it into the member's personal skills:

```bash
mkdir -p ~/.claude/skills
ln -s "$(pwd)/.claude/skills/sparks-inbox" ~/.claude/skills/sparks-inbox
```

When run from elsewhere, the agent calls the script by its full path in the clone.

## 6. Add the member to members.json

If their login isn't in `.claude/skills/sparks-inbox/members.json`, the run warns and skips plain-name mentions and PR-consent checks. Make the change on a branch, open a pull request, and request review from the other members. Under the how-we-coordinate agreement, the merge is their consent. Don't merge it yourself.

```bash
git checkout -b members/<login>
# add  "<login>": { "names": ["<first name>", "<any handle people write>"] }  under "members"
git commit -am "Add <login> to the sparks-inbox members"
gh pr create --fill
```

Ask the member which names people actually use for them in comments.

## 7. Test it

```bash
python3 -I .claude/skills/sparks-inbox/scripts/collect.py --days 7
```

Check the done-checks at the top. Then tell the member they can type `/sparks-inbox` in Claude Code.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `warning: gh api graphql… failed` and the Garden sections are empty | `gh auth refresh -h github.com -s read:project` |
| `gh: command not found` | Step 2, then open a new terminal |
| `HTTP 401` / `Bad credentials` | Ask the member to run `gh auth login` again |
| No notifications in the results | The token lacks the `notifications` scope. Searches still cover mentions and assignments, so this is optional: `gh auth refresh -s notifications` |
| `/sparks-inbox` not found in Claude Code | Open Claude Code in the repo folder, or do step 5's link |

#sparkform
