"""Build the code map: a clickable, self-contained page that opens an app's code level by level.

    python build_map.py check                      # is graphify usable? (exit 0 yes, 3 no)
    python build_map.py folders <repo>             # file counts per folder, to help write parts.json
    python build_map.py build <repo> [--config docs/code-map/parts.json] [--out docs/code-map]

Uses graphify's AST extraction ONLY (`graphify update --no-cluster`): no LLM, no tokens.
Code is copied to a temporary folder first, so nothing is written into the repo except --out.
Descriptions come only from the code's own comments; anything without one says "Not commented".
"""
import argparse, collections, concurrent.futures, datetime, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "map-template.html"
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".go", ".rb", ".php", ".java", ".kt",
            ".swift", ".rs", ".cs", ".vue", ".svelte", ".dart", ".scala", ".c", ".cpp", ".h", ".hpp", ".lua"}
SKIP_DIRS = {"node_modules", ".git", ".next", "dist", "build", "out", "coverage", ".venv", "venv", "env",
             "__pycache__", ".turbo", ".cache", "vendor", "target", "graphify-out", ".svelte-kit", ".nuxt",
             "test-results", "playwright-report"}
TEST_RE = re.compile(r"(\.|_)(test|spec)\.|(^|/)(tests?|__tests__|e2e|stubs|fixtures|mocks?)/")
# Every LLM key graphify could read is blanked for the run. --no-cluster also skips community naming.
NO_LLM_ENV = {k: "" for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY",
                               "GRAPHIFY_BACKEND", "GRAPHIFY_CLAUDE_CLI_MODEL")}

DEFAULT_LAYERS = [
    {"id": "screens", "name": "Screens", "desc": "The pages people open. One file is usually one page.",
     "match": r"(^|/)(app|pages|routes|views|screens|templates)/(?!api/)"},
    {"id": "server", "name": "Behind the scenes",
     "desc": "Work the server does that nobody sees: saving, checking, paying, sending.",
     "match": r"(^|/)(server|api|backend|services|db|database|models|controllers|handlers|jobs|workers|migrations)/"},
    {"id": "pieces", "name": "Screen pieces", "desc": "The building blocks pages are made of: forms, cards, lists, buttons.",
     "match": r"(^|/)(components|widgets|ui|partials|layouts?)/"},
    {"id": "helpers", "name": "Helpers", "desc": "Small shared tools: dates, translations, checks.", "match": r"."},
]


def graphify_cmd():
    """A working graphify command, or None. Tries the CLI, then `python -m graphify`."""
    cands = []
    if shutil.which("graphify"):
        cands.append([shutil.which("graphify")])
    cands.append([sys.executable, "-m", "graphify"])
    for c in cands:
        try:
            r = subprocess.run(c + ["--help"], capture_output=True, text=True, timeout=60)
            if r.returncode == 0 and "update" in r.stdout:
                return c
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def code_files(repo, include):
    roots = [repo / i for i in include] if include else [repo]
    for root in roots:
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
            for fn in fns:
                p = Path(dp) / fn
                rel = p.relative_to(repo).as_posix()
                if p.suffix in CODE_EXT and not TEST_RE.search(rel) and ".min." not in fn:
                    yield rel


def cmd_folders(repo, include):
    c = collections.Counter()
    for rel in code_files(repo, include):
        parts = rel.split("/")
        c["/".join(parts[:min(len(parts) - 1, 3)]) or "."] += 1
    for k, v in sorted(c.items()):
        print(f"{v:5}  {k}")
    print(f"total code files (tests excluded): {sum(c.values())}")


def line_no(n):
    m = re.match(r"L(\d+)", n.get("source_location") or "")
    return int(m.group(1)) if m else 1


NOISE = re.compile(r"eslint-|@ts-|prettier-ignore|biome-ignore|noqa|type: ?ignore|^#region|^#endregion|^-\*-")


def clean(lines):
    out = []
    for l in lines:
        l = re.sub(r'^\s*(/\*\*?|\*/|\*|//+|#+|"""|\'\'\')', "", l).strip()
        l = re.sub(r'(\*/|"""|\'\'\')$', "", l).strip()
        if not NOISE.search(l):
            out.append(l)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def comment_above(lines, idx):
    return comment_above_span(lines, idx)[0]


def comment_above_span(lines, idx):
    """(comment text, [1-based line numbers of the comment]) for the block right above line idx (0-based)."""
    i = idx - 1
    while i >= 0 and lines[i].strip().startswith("@"):  # decorators
        i -= 1
    if i < 0:
        return "", []
    s, block, last = lines[i].strip(), [], i
    if s.endswith("*/"):
        while i >= 0:
            block.insert(0, lines[i])
            if lines[i].strip().startswith("/*"):
                break
            i -= 1
    elif s.startswith(("//", "#")) and not s.startswith("#!"):
        lead = "//" if s.startswith("//") else "#"
        while i >= 0 and lines[i].strip().startswith(lead):
            block.insert(0, lines[i]); i -= 1
        i += 1
    if not block:
        return "", []
    return clean(block), list(range(max(i, 0) + 1, last + 2))


def docstring_below(lines, idx):
    """Python-style docstring on the line after a def/class."""
    if idx + 1 >= len(lines):
        return ""
    s = lines[idx + 1].strip()
    for q in ('"""', "'''"):
        if s.startswith(q):
            block, j = [lines[idx + 1]], idx + 1
            if s.count(q) < 2 or s == q:
                j += 1
                while j < len(lines):
                    block.append(lines[j])
                    if q in lines[j]:
                        break
                    j += 1
            return clean(block)
    return ""


def file_comment(lines):
    i = 0
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith("#!") or
                              re.match(r"""^['"]use (client|server|strict)['"];?$""", lines[i].strip())):
        i += 1
    if i >= len(lines):
        return ""
    s, block = lines[i].strip(), []
    if s.startswith("/*"):
        while i < len(lines):
            block.append(lines[i])
            if lines[i].strip().endswith("*/"):
                break
            i += 1
    elif s.startswith(('"""', "'''")):
        return docstring_below(["", *lines[i:]], 0)
    elif s.startswith(("//", "#")):
        lead = "//" if s.startswith("//") else "#"
        while i < len(lines) and lines[i].strip().startswith(lead):
            block.append(lines[i]); i += 1
    else:
        return ""
    return clean(block)


def norm(code):
    return "\n".join(l.strip() for l in code.split("\n") if l.strip())


def h(text):
    return hashlib.sha1(text.encode("utf8")).hexdigest()[:16]


def compare_with_last_build(out_dir, F, S):
    """Compare this build with the snapshot the last build saved; mark changes and stale comments.

    Works without git, and sees uncommitted work. Marks, in place:
      file["c"] / sym["c"] = "added" | "changed"
      sym["old"] = the function's previous code (changed functions only)
      sym["st"]  = date since its code changed while its comment did not ("comment may be out of date")
    Returns the recap summary, or None on the first build. Always writes the new snapshot.
    """
    snap_path = out_dir / "snapshot.json"
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        prev = json.loads(snap_path.read_text(encoding="utf8"))
    except (OSError, ValueError):
        prev = None

    seen, keys = collections.Counter(), []
    for s in S:
        base = F[s["f"]]["p"] + "::" + s["n"]
        keys.append(base + "#" + str(seen[base])); seen[base] += 1

    new_files = {f["p"]: f["_h"] for f in F}
    new_syms = {}
    for k, s in zip(keys, S):
        new_syms[k] = {"b": h(norm(s["_body"])), "c": h(s["d"]), "code": s["_body"]}

    recap = None
    stale_prev = (prev or {}).get("stale", {})
    stale = {}
    if prev:
        pf, ps = prev["files"], prev["syms"]
        for f in F:
            if f["p"] not in pf:
                f["c"] = "added"
            elif pf[f["p"]] != f["_h"]:
                f["c"] = "changed"
        for k, s in zip(keys, S):
            old = ps.get(k)
            if old is None:
                if F[s["f"]]["p"] in pf:
                    s["c"] = "added"
                continue
            body_changed = old["b"] != new_syms[k]["b"]
            comment_changed = old["c"] != new_syms[k]["c"]
            if body_changed or comment_changed:
                s["c"] = "changed"
                s["old"] = old.get("code", "")
            if s["d"] and body_changed and not comment_changed:
                stale[k] = stale_prev.get(k, now)
            elif s["d"] and not comment_changed and k in stale_prev:
                stale[k] = stale_prev[k]   # still not updated since it went stale
        part_changes = collections.Counter(f["part"] for f in F if f.get("c"))
        recap = {"since": prev.get("built", "?"), "now": now,
                 "parts": dict(part_changes),
                 "files": {"changed": sum(f.get("c") == "changed" for f in F), "added": sum(f.get("c") == "added" for f in F)},
                 "removedFiles": sorted(set(pf) - set(new_files)),
                 "syms": {"changed": sum(s.get("c") == "changed" for s in S), "added": sum(s.get("c") == "added" for s in S)},
                 "removedSyms": sorted(k.split("#")[0] for k in set(ps) - set(new_syms)
                                       if k.split("::")[0] in new_files)[:50],
                 "stale": len(stale)}
    for k, s in zip(keys, S):
        if k in stale:
            s["st"] = stale[k]

    out_dir.mkdir(parents=True, exist_ok=True)
    snap_path.write_text(json.dumps({"built": now, "files": new_files, "syms": new_syms, "stale": stale},
                                    ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    for f in F:
        f.pop("_h", None)
    for s in S:
        s.pop("_body", None); s.pop("_cs", None)
    return recap


def blame_times(repo, path):
    """{line number: unix time it was last changed} from git blame; uncommitted lines count as now."""
    r = subprocess.run(["git", "blame", "--line-porcelain", "-w", "--", path], cwd=repo,
                       capture_output=True, text=True, encoding="utf8", errors="replace")
    if r.returncode != 0:
        return None
    times, cur, t = {}, None, None
    for line in r.stdout.split("\n"):
        m = re.match(r"^[0-9a-f]{40} \d+ (\d+)", line)
        if m:
            cur = int(m.group(1)); continue
        if line.startswith("author-time "):
            t = int(line.split()[1])
        elif line.startswith("\t") and cur is not None:
            times[cur] = t
    return times


def flag_from_git_history(repo, F, S):
    """Flag comments that are older than the code they describe, using git's date for every line.

    Free (no tokens) and works on the very first build. A hint, not proof: tidy-ups also count as changes.
    Marks sym["gs"] = {"c": comment date, "k": code date, "n": lines changed after the comment,
    "g": days between the comment's last edit and the latest code change}. The map lists the longest gaps first:
    growing lists (many changed lines) are usually harmless, while a comment left alone for weeks across a
    rewrite is the likeliest to be wrong.
    """
    try:
        ok = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=repo,
                            capture_output=True, text=True).stdout.strip() == "true"
    except OSError:
        ok = False
    if not ok:
        return None
    want = sorted({s["f"] for s in S if s["d"] and s["_cs"]})
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        blames = dict(zip(want, ex.map(lambda i: blame_times(repo, F[i]["p"]), want)))
    day = lambda t: datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d")
    flagged = 0
    for s in S:
        bt = blames.get(s["f"])
        if not bt or not s["d"] or not s["_cs"]:
            continue
        ct = max((bt.get(n, 0) for n in s["_cs"]), default=0)
        body = [n for n in range(s["a"], s["b"] + 1) if n in bt]
        later = [bt[n] for n in body if bt[n] > ct + 60]
        # one changed line in a long function is usually a tidy-up; in a short one it can change the meaning
        if len(later) >= 2 or (later and len(body) <= 6):
            s["gs"] = {"c": day(ct), "k": day(max(later)), "n": len(later), "g": round((max(later) - ct) / 86400, 1)}
            flagged += 1
    return flagged


def cmd_build(repo, cfg_path, out_dir, use_history=True):
    cfg = json.loads(cfg_path.read_text(encoding="utf8"))
    gcmd = graphify_cmd()
    if not gcmd:
        print("graphify is not installed. Ask the user, then: python -m pip install graphifyy", file=sys.stderr)
        sys.exit(3)
    include = cfg.get("include") or []
    files = sorted(code_files(repo, include))
    if not files:
        sys.exit("No code files found. Check 'include' in parts.json.")

    with tempfile.TemporaryDirectory(prefix="codemap-") as tmp:
        tmp = Path(tmp)
        for rel in files:
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo / rel, dst)
        env = {**os.environ, **NO_LLM_ENV}
        r = subprocess.run(gcmd + ["update", ".", "--no-cluster"], cwd=tmp, env=env,
                           capture_output=True, text=True, encoding="utf8", errors="replace")
        gpath = tmp / "graphify-out" / "graph.json"
        if r.returncode != 0 or not gpath.exists():
            sys.exit("graphify failed:\n" + (r.stderr or r.stdout)[-2000:])
        g = json.loads(gpath.read_text(encoding="utf8"))
    tokens = (g.get("input_tokens") or 0) + (g.get("output_tokens") or 0)

    parts_cfg = cfg["parts"] + [{"id": "shared", "name": cfg.get("shared_name", "Shared building blocks"),
                                 "desc": cfg.get("shared_desc", "Pieces every part uses."), "match": "."}]
    part_re = [(p["id"], re.compile(p["match"], re.I)) for p in parts_cfg]
    layers = cfg.get("layers") or DEFAULT_LAYERS
    layer_re = [(l["id"], re.compile(l["match"], re.I)) for l in layers]
    first = lambda rules, path: next(pid for pid, rx in rules if rx.search(path))

    by_file = collections.defaultdict(list)
    fileset = set(files)
    for n in g["nodes"]:
        if n.get("file_type") == "code" and n.get("source_file") in fileset:
            by_file[n["source_file"]].append(n)

    max_lines = int(cfg.get("max_file_lines", 400))
    F, S, owner = [], [], {}
    for f in files:
        text = (repo / f).read_text(encoding="utf8", errors="replace").replace("\r\n", "\n")
        lines = text.split("\n")
        fid = len(F)
        nodes = by_file.get(f, [])
        fnodes = [n for n in nodes if line_no(n) == 1 and not n.get("_callable") and "(" not in n["label"]]
        snodes = sorted([n for n in nodes if n not in fnodes and n.get("_origin") == "ast"], key=line_no)
        for n in fnodes:
            owner[n["id"]] = ("f", fid)
        starts = sorted({line_no(n) for n in snodes})
        sids = []
        for n in snodes:
            L = line_no(n)
            nxt = [s for s in starts if s > L]
            end = min((nxt[0] - 1) if nxt else len(lines), L + 79, len(lines))
            while end > L and (not lines[end - 1].strip() or lines[end - 1].strip().startswith(("//", "*", "/*", "#"))):
                end -= 1
            if not n.get("_callable") and end - L < 2:
                continue  # one-line constants and the like: noise for a reader
            sid = len(S)
            owner[n["id"]] = ("s", sid)
            d, cspan = comment_above_span(lines, L - 1)
            if not d and f.endswith(".py"):
                d = docstring_below(lines, L - 1)
                cspan = list(range(L + 1, L + 1 + max(1, d.count("\n") + 1))) if d else []
            S.append({"f": fid, "n": n["label"], "a": L, "b": end, "d": d, "_body": "\n".join(lines[L - 1:end]), "_cs": cspan})
            sids.append(sid)
        F.append({"_h": hashlib.sha1(text.encode("utf8")).hexdigest(),
                  "p": f, "part": first(part_re, f), "layer": first(layer_re, f), "d": file_comment(lines),
                  "s": sids, "code": "\n".join(lines[:max_lines]), "lines": len(lines)})

    REL = {"calls", "imports", "imports_from", "references", "indirect_call", "dynamic_import", "re_exports",
           "inherits", "implements"}
    fe, se = collections.Counter(), set()
    for e in g["links"]:
        if e.get("relation") not in REL:
            continue
        a, b = owner.get(e["source"]), owner.get(e["target"])
        if not a or not b:
            continue
        fa = a[1] if a[0] == "f" else S[a[1]]["f"]
        fb = b[1] if b[0] == "f" else S[b[1]]["f"]
        if fa != fb:
            fe[(fa, fb)] += 1
        if a[0] == "s" and b[0] == "s" and a[1] != b[1] and e["relation"] in ("calls", "indirect_call"):
            se.add((a[1], b[1]))

    parts = []
    for p in parts_cfg:
        fl = [i for i, x in enumerate(F) if x["part"] == p["id"]]
        if not fl:
            continue
        ss = [s for i in fl for s in F[i]["s"]]
        parts.append({"id": p["id"], "name": p["name"], "d": p.get("desc", ""), "files": fl,
                      "syms": len(ss), "commented": sum(1 for s in ss if S[s]["d"])})

    hist = flag_from_git_history(repo, F, S) if use_history else None
    recap = compare_with_last_build(out_dir, F, S)

    data = {"project": cfg.get("project", repo.name), "root": repo.resolve().as_posix(), "recap": recap,
            "layers": [[l["id"], l["name"], l["desc"]] for l in layers],
            "parts": parts, "files": F, "syms": S,
            "fe": [[a, b, w] for (a, b), w in fe.items()], "se": sorted(se)}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf8")
    html = html.replace("__PROJECT__", data["project"].replace("<", "&lt;")).replace("/*__DATA__*/null", blob)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(html, encoding="utf8")

    tot = len(S); com = sum(1 for s in S if s["d"])
    print(f"tokens used by graphify: {tokens}")
    print(f"files {len(F)}  functions {tot}  commented {round(100 * com / max(tot, 1))}%  "
          f"file links {len(fe)}  call links {len(se)}")
    for p in parts:
        print(f"  {p['name'][:28]:28} files {len(p['files']):4}  functions {p['syms']:5}  "
              f"commented {round(100 * p['commented'] / max(p['syms'], 1))}%")
    if recap:
        r = recap
        print(f"since last build ({r['since']}): {len(r['parts'])} parts changed, {r['files']['changed']} files changed, "
              f"{r['files']['added']} added, {len(r['removedFiles'])} removed; functions {r['syms']['changed']} changed, "
              f"{r['syms']['added']} added, {len(r['removedSyms'])} removed; comments maybe out of date: {r['stale']}")
    else:
        print("first build: no recap yet (the next build will show what changed)")
    if hist is None:
        print("git history: not a git repo (or --no-history), so no history-based comment flags")
    else:
        print(f"git history: {hist} comments are older than code changed after them (may be out of date)")
    print(f"wrote {out_dir / 'index.html'} ({(out_dir / 'index.html').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "folders", "build"])
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--config")
    ap.add_argument("--out")
    ap.add_argument("--include", nargs="*", default=[])
    ap.add_argument("--no-history", action="store_true", help="skip the git-history check for out-of-date comments")
    a = ap.parse_args()
    if a.cmd == "check":
        c = graphify_cmd()
        print("graphify ok: " + " ".join(c) if c else "graphify not found")
        sys.exit(0 if c else 3)
    repo = Path(a.repo).resolve()
    if a.cmd == "folders":
        cmd_folders(repo, a.include)
    else:
        cfg = Path(a.config) if a.config else repo / "docs" / "code-map" / "parts.json"
        out = Path(a.out) if a.out else repo / "docs" / "code-map"
        cmd_build(repo, cfg, out, use_history=not a.no_history)
