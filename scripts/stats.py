"""Draws neon stat cards from real GitHub data. Run by the workflow; no dependencies."""
import json, os, sys, urllib.request
from datetime import date
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "git-Nishita")
BG, W, CY, PK, YL, GR = "#05010f", "#ffffff", "#22e8ff", "#ff2bd6", "#ffe93b", "#39ff88"
QUERY = """query($u:String!){user(login:$u){
 contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
  nodes{name languages(first:10){edges{size node{name}}}}}}}"""

def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if out.get("errors"): sys.exit(str(out["errors"]))
    return out["data"]["user"]

def streaks(days):
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    past = list(days)
    if past and not past[-1]["contributionCount"]: past.pop()  # today isn't over yet
    cur = 0
    for d in reversed(past):
        if not d["contributionCount"]: break
        cur += 1
    return cur, best

def t(x, y, s, size=14, fill=W, extra=""):
    return f"<text x='{x}' y='{y}' font-family='Menlo,Consolas,monospace' font-weight='700' font-size='{size}' fill='{fill}' {extra}>{escape(str(s))}</text>"

def svg(path, h, edge, body):
    css = "<style>.up{animation:up .9s ease-out both;transform-box:fill-box;transform-origin:bottom}@keyframes up{from{transform:scaleY(0)}}</style>"
    open(path, "w").write(f"<svg xmlns='http://www.w3.org/2000/svg' width='846' height='{h}' viewBox='0 0 846 {h}'>{css}"
        f"<rect x='2' y='2' width='842' height='{h-4}' rx='16' fill='{BG}' stroke='{edge}' stroke-width='2.5'/>{body}</svg>")

def draw(user, out):
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    cur, best = streaks(days)
    # score boxes
    body = t(30, 36, "▶ HIGH SCORES", 18, YL)
    boxes = [(cal["totalContributions"], "CONTRIBUTIONS / YEAR", CY), (cur, "CURRENT STREAK (DAYS)", PK),
             (best, "LONGEST STREAK (DAYS)", YL), (user["repositories"]["totalCount"], "PUBLIC REPOS", GR)]
    for i, (n, label, col) in enumerate(boxes):
        x = 30 + i * 200
        body += f"<rect x='{x}' y='52' width='186' height='92' rx='12' fill='#120726' stroke='{col}' stroke-width='2'/>"
        body += t(x + 93, 100, n, 36, col, "text-anchor='middle'") + t(x + 93, 127, label, 11, W, "text-anchor='middle'")
    svg(f"{out}/scores.svg", 166, PK, body)
    # weekly skyline plus daily heatmap
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    top = max(totals + [1])
    dmax = max([d["contributionCount"] for d in days] + [1])
    step = 786 / max(len(weeks), 1)
    body = t(30, 36, "▶ CONTRIBUTION CITY", 18, YL) + t(816, 36, "last 12 months", 12, CY, "text-anchor='end'")
    for i, n in enumerate(totals):
        h = 4 + 100 * n / top
        col = PK if n == top and n else CY if n else "#2b1850"
        body += f"<rect class='up' style='animation-delay:{i*.02:.2f}s' x='{30+i*step:.1f}' y='{160-h:.1f}' width='{step-3:.1f}' height='{h:.1f}' rx='2' fill='{col}'/>"
    shades = ["#1a1030", "#4c1d95", "#9333ea", PK, YL]
    for i, w in enumerate(weeks):
        for d in w["contributionDays"]:
            n = d["contributionCount"]
            level = 0 if not n else min(4, 1 + int(3.99 * n / dmax))
            row = date.fromisoformat(d["date"]).isoweekday() % 7
            body += f"<rect x='{30+i*step:.1f}' y='{174+row*14}' width='{step-3:.1f}' height='11' rx='2' fill='{shades[level]}'/>"
    svg(f"{out}/city.svg", 290, CY, body)
    # languages
    size = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            size[e["node"]["name"]] = size.get(e["node"]["name"], 0) + e["size"]
    total = sum(size.values()) or 1
    ranked = sorted(size.items(), key=lambda kv: -kv[1])[:5]
    body = t(30, 36, "▶ POWER LEVELS", 18, YL) + t(816, 36, "share of code in public repos", 12, CY, "text-anchor='end'")
    for i, (name, n) in enumerate(ranked):
        y, col, pct = 56 + i * 32, [CY, PK, YL, GR, "#c4a7ff"][i], 100 * n / total
        body += t(30, y + 14, name, 13)
        for k in range(30):
            body += f"<rect x='{180+k*19}' y='{y}' width='15' height='18' rx='2' fill='{col if k < max(1, round(pct*.3)) else '#1a1030'}'/>"
        body += t(816, y + 14, f"{pct:.0f}%", 13, col, "text-anchor='end'")
    svg(f"{out}/languages.svg", 66 + 32 * max(len(ranked), 1), GR, body)

if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    draw(fetch(), out)
