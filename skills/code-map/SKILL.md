---
name: code-map
description: Build a clickable map of an app's code for people who don't read code - the app shown as parts named in its own words (Booking, Admin, Host dashboard), each growing on tap into screens, screen pieces, behind-the-scenes work and helpers, then files and functions, each with its own comment (or "Not commented") beside the actual code, plus how much of each part is commented. Uses graphify's free code-only mode, so it costs no AI tokens to build. Use whenever someone wants to see, explore, understand, visualize or learn their codebase or project structure without being a developer; asks "what's in my code", "how is my app built", "where does X live", "what did the AI build", for a code map, architecture diagram or dependency graph for non-techies; worries the AI wrote sloppy, messy or unexplained code; or asks how well their code is commented.
---

# Code Map

## Why this exists

People who build with AI can judge the screens they see, but not the code they can't read. So sloppy code (copied rules, unexplained functions, one part reaching into every other) grows unnoticed until a bug bites. This skill gives them a way in: a map of their own app, in their own words, that they open one layer at a time until they are looking at real code with an explanation beside it. It is meant to be fun to poke at, not a report to read.

The map also makes one kind of slop impossible to miss: code nobody explained. Every function shows a green dot (it has a comment) or an orange ring (it doesn't), and every part shows its share. That nudges people to ask their AI for better comments, without anyone telling them how their AI must work.

## Hard rules

1. **Never spend AI tokens through graphify.** Build only with `scripts/build_map.py`, which runs graphify's code-only update (`graphify update --no-cluster`) with every AI key blanked. Never run the `/graphify` skill, `graphify` with `--mode deep`, `graphify label`, `cluster-only` without `--no-label`, or anything that extracts docs, PDFs or images: those use an AI model and one run has cost a user millions of tokens. If the script's output ever reports `tokens used by graphify` above 0, stop and tell the user.
2. **Ask before installing anything.** If graphify is missing, say what it is (a free, open-source code reader, Apache-2.0 license) and the exact command, and install only after the user says yes.
3. **Recommend, never implement.** Read the code; write only inside `docs/code-map/`. Never edit source files, add comments to code, or commit. Suggestions (like a commenting rule) are offered for the owner to adopt.
4. **Descriptions come from the code's own comments only.** Where there is none, the map says "Not commented". Don't fill gaps with made-up explanations.

## Steps

### 1. Check the tools

```
python scripts/build_map.py check
```

Exit 0: ready. Exit 3: graphify is missing. Tell the user, in one message:
- what it is: a free, open-source program that reads code structure on their computer; nothing is uploaded and no AI is used,
- the command: `python -m pip install graphifyy` (two y's: that is the real package name),
- then ask: "Want me to install it?" Install only on yes, then run `check` again.

If `python` itself is missing, say Python 3.10 or newer is needed (python.org, or the Microsoft Store on Windows) and stop there.

### 2. Name the parts

The map's top level is the app's parts, named the way the owner talks about them. Get the folder picture first:

```
python scripts/build_map.py folders <repo> --include src
```

(`--include` is optional; use it when the code lives under one folder such as `src` or `app`.) Read the product's own README or product doc for its words. Then write `docs/code-map/parts.json`:

```json
{
  "project": "my-app",
  "include": ["src"],
  "parts": [
    {"id": "book", "name": "Book & pay", "desc": "Choosing a time, paying, refunds.", "match": "book|checkout|payment|refund"},
    {"id": "host", "name": "Host dashboard", "desc": "Where an owner sees bookings and earnings.", "match": "/host|payout|earnings"}
  ],
  "shared_desc": "Pieces every part uses: buttons, layout, translations, the database."
}
```

- 5 to 10 parts. Names are the product's words ("Gate pass"), never folder names ("lib/passes").
- `match` is a regular expression tested against each file path, case-insensitive; **the first part that matches wins**, so put specific parts first. Whatever matches none goes to "Shared building blocks".
- Each `desc` is one plain sentence a non-developer understands.
- Optional `layers` overrides the second level (default: Screens, Screen pieces, Behind the scenes, Helpers, matched by common folder names). Override only when the stack's folders don't fit.

If parts.json already exists, reuse it; change it only when the user asks or new features don't fit.

### 3. Build

```
python scripts/build_map.py build <repo>
```

It copies the code files to a temporary folder (so graphify writes nothing into the repo), reads structure and comments, and writes one self-contained page, `docs/code-map/index.html`, plus `docs/code-map/snapshot.json`, which the next build compares against. Check the printout: tokens must be 0.

From the second build on, the page also shows **what changed since the last build** (no git needed; it sees uncommitted work too):
- a recap card at the top of the side panel: parts changed, files and functions changed, added and removed,
- a blue ring on everything that changed, and a "Before" view of each changed function's previous code,
- a "!" badge where a function's code changed but its comment didn't: **comment may be out of date**. The flag stays until the comment is updated.

In a git project the very first build already flags old out-of-date comments: git dates every line, so a function whose code was edited after its comment was last touched gets the same "!" badge, with both dates. The list puts the comments left alone longest first. This check is a hint, not proof (a tidy-up or a list that grew also counts), so present these as "worth reading", never as errors. It adds some seconds on large projects; `--no-history` skips it.

Don't delete `snapshot.json` unless the user wants to start the comparison over. If one part holds more than about a third of all files, its `match` rules are too broad or another part is missing: fix parts.json and build again.

### 4. Show it

- Opening `docs/code-map/index.html` from disk works offline (except the d3 graph library, which loads from cdnjs), and adds "Open in VS Code" links.
- If an artifact or page-hosting tool is available and the user can't open local files, offer to put it on a private page. Say plainly that the page contains their source code, so they should think before sharing the link.

### 5. Tell them what it shows

Keep it short and concrete, in this order:
1. on a rebuild with changes: the recap first, in one line ("3 parts changed: Checkout, Ordering, Shared; 2 comments may be out of date"),
2. on a first build: how to use it (tap a part, then a group, a file, a function; drag; search),
3. the comment share overall and the lowest and highest parts,
4. at most two things worth a look, each tied to something they can click on the map. Out-of-date comments come first: a wrong explanation misleads more than a missing one.

### 6. Offer the commenting rule (optional, once)

If the comment share is under about 60%, offer once, as a choice, a line the owner may add to their AI's instructions (CLAUDE.md, AGENTS.md or similar):

> Give every exported function, component and file a short plain-language comment saying what it does and why, written for someone who doesn't read code.

Don't add it yourself. Rebuilding the map later shows whether the share went up.

## Keeping it current

Run step 3 again after each AI work session; it rebuilds in seconds to a minute, uses no tokens, and the recap shows what that session did. If the user wants this after every session without asking, suggest (don't set up unasked) a Claude Code Stop hook or a habit line in their instructions: "after finishing a task, rebuild the code map". Positions the user dragged are remembered in their browser.

## Not yet built

Plain-language "explain this" on click for uncommented code (would cost tokens, only for what is opened). Don't promise it as available.
