# code-map

A skill for Claude Code that turns your app's code into a **map you can click through**, built for people who
**don't read code**.

You built an app with AI. You can see if the screens look right, but you can't see what the AI wrote underneath.
`code-map` gives you a way in: your app shown as its parts, in your own words ("Checkout", "Admin", "Student
profile"). Tap a part and it grows into its screens, the pieces those screens are made of, and the work done
behind the scenes. Keep tapping until you're reading real code, with its explanation beside it.

It reads your code. It never changes it.

![The parts of a demo bakery app, each showing how much of it is commented](docs/map-overview.png)

*Your app as its parts. The lines show which parts depend on each other.*

![Tapping down to one function: its comment, what it calls, what calls it, and its code](docs/map-function.png)

*Tap down to a single function to see its explanation next to the real code.*

## Why

Sloppy code is invisible until a bug bites. The most common kind is code nobody explained: functions with no
comment saying what they do or why. On the map you can't miss it:

- every function shows a **green dot** (it has a comment) or an **orange ring** ("Not commented"),
- every part of your app shows **what share of it is commented**, e.g. "Admin · 31% commented".

![A function with no comment, marked Not commented](docs/map-not-commented.png)

Nobody tells you how your AI must write code. But once you've seen a field of orange rings, you'll probably ask it
to explain itself better, and the next map will show whether it did.

## What you get

One page, `docs/code-map/index.html`, in your project:

| Level | What you see |
|---|---|
| Parts | 5 to 10 boxes named the way you talk about your app, with lines showing which parts depend on each other |
| Groups | Each part splits into **Screens**, **Screen pieces**, **Behind the scenes** and **Helpers** |
| Files | The files in that group. Tap one to read its comment and code |
| Functions | Each function's comment, or "Not commented", what it calls and what calls it, and its code |

**After each AI work session, rebuild it and it shows what changed:** a recap of which parts, files and functions
the AI touched, a blue ring on each of them, the code **before and after**, and a **"comment may be out of date"**
flag wherever the code changed but its explanation didn't. No git needed, and it sees work that isn't committed yet.

If your project uses git, even the **first** map flags old explanations: git knows when every line was last
changed, so a function whose code was edited after its comment was written gets the same flag, oldest first.
It's a hint, not proof (a small tidy-up counts too), so read both before you trust or fix the comment.

You can drag things around (the map remembers), zoom, and search for any file or function. Opened from your own
computer, every file and function also gets an **Open in VS Code** link.

## Costs nothing to build

The map is built by [graphify](https://github.com/Graphify-Labs/graphify) in its **free, code-only mode**: it reads
your code's structure on your computer, with no AI model and no tokens. The skill blanks every AI key while it
runs and stops if graphify ever reports tokens used.

The only AI work is Claude naming your app's parts the first time: it reads your folder list and README, which
is a small, one-off cost. Rebuilding later costs nothing.

## Install

**As a Claude Code plugin** (recommended):

```
/plugin marketplace add SSRahman083/code-map
/plugin install code-map@code-map
```

**Or copy the skill** into your personal skills folder (available in every project):

```bash
git clone https://github.com/SSRahman083/code-map.git
cp -r code-map/skills/code-map ~/.claude/skills/        # macOS / Linux / Git Bash on Windows
```

Restart Claude Code after installing.

### Requirements

- **Python 3.10+.** On Windows, get it from python.org or the Microsoft Store.
- **graphify** (`graphifyy` on pip, with two y's). You don't need to install it first: the skill checks, explains
  what it is, and asks before installing it for you.
- An internet connection when opening the map (it loads one drawing library, d3, from a public CDN).

## Quick start

Open Claude Code in your project and say:

- "Make a code map of this project."
- "I don't code. Show me how my app is built."
- "How well is my code commented?"

Want to try it before pointing it at your own project? `examples/bakery` is a tiny made-up app (the one in the
pictures above). Ask Claude to "make a code map of examples/bakery".

The first time, Claude proposes names for your app's parts and writes them to `docs/code-map/parts.json`. Change
any name you don't like; the map uses your words. After that, say "rebuild the code map" after any work session.

## Good to know

- **Your code stays put.** The skill copies your code files to a temporary folder for graphify, and writes only
  inside `docs/code-map/` (the page, and a `snapshot.json` it compares the next build against). It never edits code, never adds comments for you, and never commits.
- **The map page contains your source code.** Treat it like your code: think before sharing it or putting it in
  a public place.
- **Explanations come only from your code's own comments.** Where there are none, it says "Not commented". It does
  not make explanations up.
- **Tested so far on one production app** (Next.js + TypeScript, about 530 files). graphify reads about 30
  languages, so other stacks should work, but the "Screens / Behind the scenes" grouping is tuned for common web
  folder names. You can rename or regroup them in `parts.json`.
- **Commenting rule (optional).** If less than about 60% of your functions are commented, the skill offers one
  line you can add to your AI's instructions. It's your choice; it never adds it for you.

## Coming later

- "Explain this" on uncommented code, in plain words, paid for only when you open something.

## Help test it

This is an early release. The most useful thing you can do is build a map of your own project and
[open an issue](https://github.com/SSRahman083/code-map/issues/new/choose): your stack, whether graphify installed
cleanly, whether the parts made sense, and what helped or confused you.

## Credits

- [graphify](https://github.com/Graphify-Labs/graphify) (Apache-2.0) reads the code structure. It is installed
  separately, with your permission; it is not bundled here.
- [d3](https://d3js.org) (ISC) draws the map.

## License

MIT. See [LICENSE](LICENSE).
