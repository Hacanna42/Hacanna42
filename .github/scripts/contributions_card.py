"""Draws the "Contributed to" card from live GitHub data.

Usage: contributions_card.py OUT.svg
Lists every public repo outside my own account with a merged PR of mine.
Any failed request stops the script before it writes, so the last good card stays up.
"""
import base64
import html
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

USER = "Hacanna42"
SKIP_OWNERS = {"woowacourse", "7-study-algorithm"}  # coursework
MIN_STARS = 10
MAX_REPOS = 6
SECONDS = 4.5  # per repo
MAX_DESC = 76

# Wording for the card. Other repos use their GitHub description.
DESCRIPTIONS = {
    "milind-soni/OpenMausBot": "Open-source agent platform where each bot gets its own computer",
    "agentes-chat/agentes-chat": "Self-hosted Slack alternative where your team and AI agents work together",
    "fundotinc/joyride": "Skydive foreground prototype for stock Android",
    "woowacourse-teams/2025-PhotoGather": "ForGather: gathers everyone's photos of a special day in one place",
}
COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Kotlin": "#A97BFF", "Java": "#b07219",
    "Python": "#3572A5", "Dart": "#00B4AB", "Swift": "#F05138", "Go": "#00ADD8", "Rust": "#dea584",
    "C": "#555555", "C++": "#f34b7d", "C#": "#178600", "Ruby": "#701516", "Shell": "#89e051",
}
SANS = "'Inter','Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono','SFMono-Regular',Menlo,Consolas,monospace"


def fetch(url, api=True):
    headers = {"User-Agent": "profile-card"}
    token = os.environ.get("GITHUB_TOKEN")
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def merged_prs():
    query = urllib.parse.quote(f"author:{USER} type:pr is:merged is:public -user:{USER}")
    counts, seen, page = {}, 0, 1
    while True:
        data = json.loads(fetch(f"https://api.github.com/search/issues?q={query}&per_page=100&page={page}"))
        if data["incomplete_results"]:
            raise SystemExit("GitHub returned a partial search result; keeping the last card")
        for item in data["items"]:
            repo = item["repository_url"].split("/repos/")[1]
            counts[repo] = counts.get(repo, 0) + 1
        seen += len(data["items"])
        if not data["items"] or seen >= min(data["total_count"], 1000):
            return counts
        page += 1


def short(n):
    for size, unit in ((1_000_000, "m"), (1_000, "k")):
        if n >= size * 0.99995:
            return f"{n / size:.1f}".removesuffix(".0") + unit
    return str(n)


def clip(text):
    return text if len(text) <= MAX_DESC else text[: MAX_DESC - 1].rstrip() + "…"


def load_repos():
    repos = []
    for full, prs in merged_prs().items():
        if full.split("/")[0] in SKIP_OWNERS:
            continue
        r = json.loads(fetch(f"https://api.github.com/repos/{full}"))
        if r["private"] or r["stargazers_count"] < MIN_STARS:
            continue
        avatar = r["owner"]["avatar_url"]
        repos.append({
            "full": r["full_name"], "name": r["name"], "owner": r["owner"]["login"],
            "avatar": avatar + ("&" if "?" in avatar else "?") + "s=96",
            "desc": clip(DESCRIPTIONS.get(r["full_name"]) or r["description"] or ""),
            "lang": r["language"] or "Other", "stars": r["stargazers_count"],
            "forks": r["forks_count"], "prs": prs,
        })
    if not repos:
        raise SystemExit("No repos found; keeping the last card")
    repos.sort(key=lambda r: (-r["stars"], r["full"]))
    return repos[:MAX_REPOS]


def star(cx, cy, outer, inner):
    points = []
    for k in range(10):
        radius, angle = (inner if k % 2 else outer), -math.pi / 2 + k * math.pi / 5
        points.append(f"{cx + radius * math.cos(angle):.2f},{cy + radius * math.sin(angle):.2f}")
    return " ".join(points)


def draw(repos):
    n = len(repos)
    total, share = n * SECONDS, 100 / n
    dot = '<tspan dx="10" fill="#334155">·</tspan>'
    frames, bars, slides = [], [], []
    for i, r in enumerate(repos):
        start, end, x = i * share, (i + 1) * share, 806 - (n - i) * 26
        hold = f"{start:.3f}%{{transform:scaleX(0)}}" if i else ""
        frames.append(f"@keyframes g{i}{{0%{{transform:scaleX(0)}}{hold}{end:.3f}%,100%{{transform:scaleX(1)}}}}")
        bar = f'x="{x}" y="40" width="22" height="2" rx="1"'
        bars.append(f'<rect {bar} fill="#1e293b"/>'
                    f'<rect class="seg" style="animation:g{i} {total}s linear infinite" {bar} fill="#a78bfa"/>')
        image = fetch(r["avatar"], api=False)
        kind = "jpeg" if image[:2] == b"\xff\xd8" else "png"
        t = {k: html.escape(str(v)) for k, v in r.items()}
        slides.append(f'''<g class="slide i{i}" style="animation-delay:{-((n - i) % n) * SECONDS}s">
  <circle cx="58" cy="96" r="22" fill="#e2e8f0"/>
  <image href="data:image/{kind};base64,{base64.b64encode(image).decode()}" x="36" y="74" width="44" height="44" clip-path="url(#av)"/>
  <circle cx="58" cy="96" r="22" fill="none" stroke="#fff" stroke-opacity=".12"/>
  <text x="94" y="94" class="nm">{t["name"]}</text>
  <text x="95" y="115" class="ow">{t["owner"]}</text>
  <text x="36" y="152" class="ds">{t["desc"]}</text>
  <circle cx="41" cy="178" r="4.5" fill="{COLORS.get(r["lang"], "#94a3b8")}"/>
  <text x="52" y="182" class="mt">{t["lang"]}{dot}<tspan dx="10">{short(r["forks"])} fork{"" if r["forks"] == 1 else "s"}</tspan>{dot}<tspan dx="10" class="mp">{r["prs"]} merged PR{"" if r["prs"] == 1 else "s"}</tspan></text>
  <text x="642" y="154" class="num">{short(r["stars"])}</text>
</g>''')
    fade_out = (f"{share:.3f}%,100%{{opacity:0;transform:translateY(-6px)}}")
    fade = "" if n == 1 else (
        f"@keyframes fade{{0%{{opacity:0;transform:translateY(6px)}}"
        f"{share * 0.12:.3f}%,{share * 0.9:.3f}%{{opacity:1;transform:translateY(0)}}{fade_out}}}")
    names = html.escape(", ".join(r["full"] for r in repos))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="208" viewBox="0 0 840 208">
<title>Open source contributions: {names}</title>
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#0f172a"/><stop offset="1" stop-color="#16153a"/></linearGradient>
<linearGradient id="hl" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7c3aed" stop-opacity="0"/><stop offset=".5" stop-color="#a78bfa" stop-opacity=".55"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></linearGradient>
<clipPath id="av"><circle cx="58" cy="96" r="22"/></clipPath>
<style>
.lbl{{font:500 11px {MONO};fill:#a78bfa;letter-spacing:2.5px}}
.nm{{font:600 23px {SANS};fill:#f1f5f9;letter-spacing:-.2px}}
.ow{{font:400 12px {MONO};fill:#64748b}}
.ds{{font:400 14px {SANS};fill:#94a3b8}}
.mt{{font:400 12px {MONO};fill:#64748b}}
.mp{{font:500 12px {MONO};fill:#a78bfa}}
.sc{{font:500 11px {MONO};fill:#64748b;letter-spacing:2.5px}}
.num{{font:600 54px {SANS};fill:#f8fafc;letter-spacing:-1.5px}}
.slide{{opacity:0;animation:fade {total}s ease-in-out infinite}}
.slide.i0{{opacity:1}}
.seg{{transform-box:fill-box;transform-origin:left center}}
{fade}
{"".join(frames)}
</style>
</defs>
<rect x=".5" y=".5" width="839" height="207" rx="14" fill="url(#bg)" stroke="#a78bfa" stroke-opacity=".16"/>
<rect x="120" y=".5" width="600" height="1" fill="url(#hl)"/>
<text x="36" y="45" class="lbl">CONTRIBUTED TO</text>
{"".join(bars)}
<line x1="604" y1="72" x2="604" y2="184" stroke="#94a3b8" stroke-opacity=".12"/>
<polygon points="{star(647.5, 94, 6, 2.6)}" fill="#e3b341"/>
<text x="660" y="98" class="sc">GITHUB STARS</text>
{"".join(slides)}
</svg>
'''


if __name__ == "__main__":
    found = load_repos()
    svg = draw(found)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write(svg)
    for r in found:
        print(r["full"], short(r["stars"]), short(r["forks"]), r["prs"])
