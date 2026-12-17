"""Build the code map: a clickable, self-contained page that opens an app's code level by level.

    python build_map.py check                      # is graphify usable? (exit 0 yes, 3 no)
    python build_map.py folders <repo>             # file counts per folder, to help write parts.json
    python build_map.py build <repo> [--config docs/code-map/parts.json] [--out docs/code-map]

Uses graphify's AST extraction ONLY (`graphify update --no-cluster`): no LLM, no tokens.
Code is copied to a temporary folder first, so nothing is written into the repo except --out.
Descriptions come only from the code's own comments; anything without one says "Not commented".
"""
import argparse, collections, json, os, re, shutil, subprocess, sys, tempfile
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
    i = idx - 1
    while i >= 0 and lines[i].strip().startswith("@"):  # decorators
        i -= 1
    if i < 0:
        return ""
    s, block = lines[i].strip(), []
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
    return clean(block)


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


def cmd_build(repo, cfg_path, out_dir):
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
            d = comment_above(lines, L - 1) or (docstring_below(lines, L - 1) if f.endswith(".py") else "")
            S.append({"f": fid, "n": n["label"], "a": L, "b": end, "d": d})
            sids.append(sid)
        F.append({"p": f, "part": first(part_re, f), "layer": first(layer_re, f), "d": file_comment(lines),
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

    data = {"project": cfg.get("project", repo.name), "root": repo.resolve().as_posix(),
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
    print(f"wrote {out_dir / 'index.html'} ({(out_dir / 'index.html').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "folders", "build"])
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--config")
    ap.add_argument("--out")
    ap.add_argument("--include", nargs="*", default=[])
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
        cmd_build(repo, cfg, out)
