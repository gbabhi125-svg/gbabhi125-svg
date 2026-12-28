"""Draws the commit graph and the numbers in the profile README from live GitHub data.

    GITHUB_TOKEN=... python tools/graph.py     ask GitHub, then draw
    python tools/graph.py --offline            draw again from the last answer (graph/data.json)

Standard library only. If GitHub doesn't answer, nothing is overwritten.
"""
import json, os, sys, urllib.request
from datetime import datetime
from html import escape
from pathlib import Path

LOGIN = "gbabhi125-svg"
OUT = Path(__file__).resolve().parent.parent / "graph"

# branch, repository, colour on dark, colour on light, what it does, proof
PROJECTS = [
    ("aase", "aase", "#4fd0b0", "#12977a", "Finds why an AI agent failed, then repairs it.", "Recovery on unseen tasks: 33% to 100%."),
    ("unknot", "unknot", "#ff6b4d", "#e5421f", "Rewind an AI agent, change a step, run it again.", "Try it in one line: uvx unknot demo"),
    ("streamsplice", "streamsplice", "#ffc400", "#b98700", "Finishes the answer when the AI writing it dies.", "5,000 of 5,000 answers saved. Without it: 771."),
    ("telemastream", "Project-TelemaStream", "#6f9bff", "#2f62e0", "Takes a flood of sensor data without falling over.", "72,000 readings in 8 seconds, memory flat."),
    ("zerol7", "ZeroL7", "#d8d2c2", "#7d7666", "A web proxy and firewall written by hand.", "Inspection budget: under 3 ms per request."),
    ("agrosentinel", "agro-sentinel-india", "#4cc168", "#1f8a3b", "Crop-risk advice in six Indian languages.", "236,449 records, 105 crops, 33 states."),
    ("agrivein", "AgriVein", "#f08048", "#c4571d", "Drop a pin, see if a borewell will find water.", "Runs on free satellite and weather data."),
    ("x-uba", "x-uba", "#a78dff", "#6d4be0", "Spots insider threats and explains each one.", "F1 of 0.882 on 10,000 synthetic identities."),
    ("sini", "hotel-receptionist-voice-agent", "#ff7aa2", "#d63a6b", "A hotel receptionist that answers real calls.", "English and Hindi, about 1.1 s to reply."),
    ("taskforge", "task-forge", "#ff9a3a", "#c26508", "Keeps only the coding tasks that a model fails.", "Every reference solution is checked first."),
]
THEMES = {
    "dark": dict(fg="#f0f6fc", dim="#9198a1", line="#6e7681", bg="#0d1117", ink="#0d1117", plus="#3fb950", off="#21262d"),
    "light": dict(fg="#1f2328", dim="#59636e", line="#8c959f", bg="#ffffff", ink="#ffffff", plus="#1a7f37", off="#e6eaef"),
}
W, X0, X1, X2, TX = 760, 30, 76, 122, 168  # main line, two branch lanes, text
CSS = """<style>
text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Roboto,Helvetica,Arial,sans-serif}
.m{font-family:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,"Roboto Mono","Liberation Mono",monospace}
.go{opacity:0}
@media (prefers-reduced-motion:no-preference){
.ring{animation:r 2.6s ease-out infinite;transform-box:fill-box;transform-origin:center}
.go{animation:g 4.2s linear infinite}
}
@keyframes r{0%{transform:scale(.6);opacity:.9}70%,100%{transform:scale(2.3);opacity:0}}
@keyframes g{0%{offset-distance:0%;opacity:0}8%,80%{opacity:1}90%,100%{offset-distance:100%;opacity:0}}
</style>"""


def call(path, token, body=None):
    req = urllib.request.Request(f"https://api.github.com/{path}", json.dumps(body).encode() if body else None,
                                 {"Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": LOGIN})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def ask(token):
    repos = "\n".join(
        f'r{i}: repository(owner:"{LOGIN}", name:"{p[1]}") {{ '
        "defaultBranchRef { target { ... on Commit { history(first:1) { totalCount nodes { oid abbreviatedOid messageHeadline committedDate } } } } } }"
        for i, p in enumerate(PROJECTS))
    query = (f'{{ user(login:"{LOGIN}") {{ contributionsCollection {{ contributionCalendar {{ totalContributions }} }} '
             f"repositories(ownerAffiliations:OWNER, privacy:PUBLIC) {{ totalCount }} }} {repos} }}")
    got = call("graphql", token, {"query": query})
    if got.get("errors"):
        raise SystemExit(f"GitHub said: {got['errors']}")
    d = got["data"]
    data = {"contributions": d["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"],
            "repositories": d["user"]["repositories"]["totalCount"], "projects": {}}
    for i, p in enumerate(PROJECTS):
        h = d[f"r{i}"]["defaultBranchRef"]["target"]["history"]
        last = h["nodes"][0]
        tree = call(f"repos/{LOGIN}/{p[1]}/git/trees/{last['oid']}?recursive=1", token)["tree"]
        data["projects"][p[0]] = {
            "commits": h["totalCount"], "hash": last["abbreviatedOid"], "message": last["messageHeadline"], "date": last["committedDate"][:10],
            "languages": count((f["path"], f.get("size", 0)) for f in tree if f["type"] == "blob")}
    return data


# GitHub's own language numbers count committed libraries and notebook output, so count the source files instead.
LANGUAGES = {"py": ("Python", "#3572A5"), "go": ("Go", "#00ADD8"), "ts": ("TypeScript", "#3178c6"), "tsx": ("TypeScript", "#3178c6"),
             "js": ("JavaScript", "#f1e05a"), "jsx": ("JavaScript", "#f1e05a"), "mjs": ("JavaScript", "#f1e05a"), "java": ("Java", "#b07219"),
             "tf": ("HCL", "#844FBA"), "sql": ("SQL", "#e38c00"), "html": ("HTML", "#e34c26"), "css": ("CSS", "#663399")}
NOT_MINE = ("node_modules/", "vendor/", "dist/", "build/", "site-packages/", "fresh_env/", "venv/", ".min.", "docs/", "static/board.js")


def count(files):
    total = {}
    for path, size in files:
        kind = LANGUAGES.get(path.rsplit(".", 1)[-1].lower())
        if kind and not any(x in path for x in NOT_MINE):
            total[kind] = total.get(kind, 0) + size
    return [[n, c, s] for (n, c), s in sorted(total.items(), key=lambda kv: -kv[1])]


def main_language(langs):
    return (next((l for l in langs if l[0] not in ("HTML", "CSS")), None) or (langs or [["", "#8b949e", 0]])[0])


def cut(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + "\u2026"


def day(iso):
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.day} {d:%b %Y}"


def svg(h, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-label="{escape(label)}">'
            f"<title>{escape(label)}</title>{CSS}{body}</svg>\n")


def lane(x, colour, y0, y1, w=5):
    return f'<path d="M{x} {y0}V{y1}" stroke="{colour}" stroke-width="{w}" fill="none"/>'


def tag(x, y, text, fill, ink, size=25):
    w = round(len(text) * size * 0.605 + 30)
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{size + 17}" rx="{(size + 17) / 2}" fill="{fill}"/>'
            f'<text class="m" x="{x + w / 2}" y="{y + size + 2.5}" font-size="{size}" font-weight="700" fill="{ink}" text-anchor="middle" textLength="{w - 30}" lengthAdjust="spacingAndGlyphs">{escape(text)}</text>'), w


def branch(i, theme, data, last):
    name, repo, dark, light, what, proof = PROJECTS[i]
    p, t = data["projects"][name], THEMES[theme]
    colour = dark if theme == "dark" else light
    H, x = 226, (X1, X2)[i % 2]
    prev = PROJECTS[i - 1][2 if theme == "dark" else 3] if i else None
    px = (X1, X2)[(i - 1) % 2]
    b = [lane(X0, t["line"], -2, H + 2)]
    # the branch above still runs through the top of this slice, and leaves main here
    if prev:
        b.append(f'<path d="M{px} -2V92C{px} 142 {X0} 132 {X0} 178" stroke="{prev}" stroke-width="5" fill="none"/><circle cx="{X0}" cy="178" r="7" fill="{t["bg"]}" stroke="{prev}" stroke-width="4"/>')
    # this branch: merged into main at the top, running on into the next slice
    merge = f"M{x} 46C{x} 18 {X0} 32 {X0} 10"
    b.append(f'<path d="{merge}" stroke="{colour}" stroke-width="5" fill="none"/>' + lane(x, colour, 45, H + 2 if not last else 120))
    if last:
        b.append(f'<path d="M{x} 119C{x} 180 {X0} 160 {X0} 210" stroke="{colour}" stroke-width="5" fill="none"/><circle cx="{X0}" cy="210" r="7" fill="{t["bg"]}" stroke="{colour}" stroke-width="4"/>')
    b.append(f'<circle cx="{X0}" cy="10" r="7" fill="{t["bg"]}" stroke="{colour}" stroke-width="4"/>')
    b.append(f'<circle class="go" r="5" fill="{t["fg"]}" style="offset-path:path(\'M{x} 200V46C{x} 18 {X0} 32 {X0} 10V-2\');animation-delay:{(i * 0.7) % 4.2:.1f}s"/>')
    b.append(f'<circle class="ring" cx="{x}" cy="46" r="12" fill="none" stroke="{colour}" stroke-width="4" style="animation-delay:{i * 0.26:.2f}s"/><circle cx="{x}" cy="46" r="12" fill="{colour}" stroke="{t["bg"]}" stroke-width="4"/>')
    n = p["commits"]
    if n > 1:
        for y in (102, 150)[:n - 1] if not last else (92,)[:n - 1]:
            b.append(f'<circle cx="{x}" cy="{y}" r="8" fill="{colour}" stroke="{t["bg"]}" stroke-width="3"/>')
    pill, w = tag(TX, 24, name, colour, "#0d1117" if theme == "dark" else "#ffffff")
    b.append(pill)
    lang = main_language(p["languages"])
    b.append(f'<circle cx="{TX + w + 26}" cy="45" r="8" fill="{lang[1]}"/><text x="{TX + w + 42}" y="52" font-size="21" fill="{t["dim"]}">{escape(lang[0])}</text>')
    b.append(f'<text x="{TX}" y="102" font-size="24.5" font-weight="600" fill="{t["fg"]}">{escape(what)}</text>')
    b.append(f'<text x="{TX}" y="132" font-size="22" fill="{t["dim"]}">{escape(proof)}</text>')
    # one dot for every commit
    shown = min(n, 90); step = min(15, 400 / shown); r = min(5, step * 0.4)
    b.append("".join(f'<circle cx="{TX + r + k * step:.1f}" cy="158" r="{r:.1f}" fill="{colour}" opacity="{0.4 + 0.6 * (k + 1) / shown:.2f}"/>' for k in range(shown)))
    b.append(f'<text x="{TX + shown * step + 14:.0f}" y="165" font-size="20" fill="{t["fg"]}">{n} commit{"s" if n != 1 else ""}</text>')
    b.append(f'<text class="m" x="{TX}" y="197" font-size="18" fill="{t["dim"]}"><tspan fill="{colour}" font-weight="700">{p["hash"]}</tspan> {escape(cut(p["message"], 43))}</text>')
    return svg(H, f"{name}. {what} {proof} {n} commits, latest {day(p['date'])}: {p['message']}", "".join(b))


def head(theme, data):
    t = THEMES[theme]
    pill, w = tag(TX - 100, 20, "HEAD", t["fg"], t["bg"], 23)
    pill2, _ = tag(TX - 100 + w + 10, 20, "main", t["plus"], "#ffffff" if theme == "light" else "#0d1117", 23)
    b = (lane(X0, t["line"], 40, 140) + f'<circle class="ring" cx="{X0}" cy="40" r="13" fill="none" stroke="{t["plus"]}" stroke-width="4"/><circle cx="{X0}" cy="40" r="13" fill="{t["plus"]}"/>' + pill + pill2
         + f'<text x="{TX - 100}" y="100" font-size="24.5" font-weight="600" fill="{t["fg"]}">Final-year MCA at PES University, Bengaluru</text>')
    return svg(138, "HEAD, main: final-year MCA at PES University, Bengaluru", b)


def release(theme, data):
    t = THEMES[theme]; c = "#58a6ff" if theme == "dark" else "#0969da"
    pill, _ = tag(TX - 100, 22, "tag: paper-2025", c, "#0d1117" if theme == "dark" else "#ffffff", 23)
    b = (lane(X0, t["line"], -2, 160) + f'<path d="M{X0} 28l15 15l-15 15l-15 -15z" fill="{c}" stroke="{t["bg"]}" stroke-width="3"/>' + pill
         + f'<text x="{TX - 100}" y="98" font-size="24.5" font-weight="600" fill="{t["fg"]}">Parkinson\u2019s detection paper, published by Elsevier</text>'
         + f'<text x="{TX - 100}" y="128" font-size="22" fill="{t["dim"]}">MethodsX, peer-reviewed, on PubMed. Tap to read it.</text>')
    return svg(158, "Tag paper-2025: Parkinson's detection paper, published in MethodsX by Elsevier", b)


def root(theme, data):
    t = THEMES[theme]
    b = (lane(X0, t["line"], -2, 36) + f'<circle cx="{X0}" cy="36" r="11" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="5"/>'
         + f'<text x="{TX - 100}" y="44" font-size="24.5" font-weight="600" fill="{t["fg"]}">Initial commit: BCA at Amrita, Mysuru</text>'
         + f'<text x="{TX - 100}" y="74" font-size="22" fill="{t["dim"]}">Amrita Vishwa Vidyapeetham, 2022 to 2025</text>')
    return svg(90, "Initial commit: BCA at Amrita Vishwa Vidyapeetham, Mysuru, 2022 to 2025", b)


def stat(theme, data):
    t = THEMES[theme]; total = {}
    for p in data["projects"].values():
        for n, c, s in p["languages"]:
            if n not in ("HTML", "CSS"):
                total.setdefault(n, [c, 0])[1] += s
    whole = sum(v[1] for v in total.values()); rows = sorted(total.items(), key=lambda kv: -kv[1][1])
    rows = [r for r in rows if r[1][1] / whole >= 0.01][:5]
    commits = sum(p["commits"] for p in data["projects"].values())
    b, y = [], 30
    big = [(f'{data["contributions"]:,}', "contributions", "in the last year"), (f"{commits:,}", "commits", "in these ten projects"), (str(data["repositories"]), "repositories", "open to read")]
    for (n, a, c), x in zip(big, (4, 268, 540)):
        b.append(f'<text x="{x}" y="58" font-size="56" font-weight="700" fill="{t["fg"]}">{n}</text><text x="{x}" y="92" font-size="22" font-weight="600" fill="{t["plus"]}">{a}</text><text x="{x}" y="118" font-size="20" fill="{t["dim"]}">{c}</text>')
    top = rows[0][1][1]; cells = 26; y = 176
    for name, (colour, size) in rows:
        share = 100 * size / whole; on = max(1, round(cells * size / top))
        b.append(f'<circle cx="12" cy="{y - 7}" r="8" fill="{colour}"/><text class="m" x="32" y="{y}" font-size="21" fill="{t["fg"]}">{escape(name)}</text>'
                 f'<text class="m" x="246" y="{y}" font-size="21" fill="{t["dim"]}" text-anchor="end">{share:.0f}%</text>'
                 + "".join(f'<path d="M{272 + k * 18.4:.1f} {y - 7}h12M{278 + k * 18.4:.1f} {y - 13}v12" stroke="{t["plus"] if k < on else t["off"]}" stroke-width="3.6"/>' for k in range(cells)))
        y += 38
    words = ", ".join(f"{n} {100 * v[1] / whole:.0f}%" for n, v in rows)
    return svg(y - 14, f"{data['contributions']} contributions in the last year, {commits} commits in these ten projects, {data['repositories']} repositories. Code: {words}", "".join(b))


def draw(data):
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        for i, p in enumerate(PROJECTS):
            (OUT / f"{i + 1:02d}-{p[0]}-{theme}.svg").write_text(branch(i, theme, data, i == len(PROJECTS) - 1), encoding="utf-8")
        for name, f in (("00-head", head), ("11-paper", release), ("12-root", root), ("stat", stat)):
            (OUT / f"{name}-{theme}.svg").write_text(f(theme, data), encoding="utf-8")


if __name__ == "__main__":
    saved = OUT / "data.json"
    if "--offline" in sys.argv:
        draw(json.loads(saved.read_text(encoding="utf-8")))
    else:
        fresh = ask(os.environ["GITHUB_TOKEN"])
        draw(fresh)
        saved.write_text(json.dumps(fresh, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
