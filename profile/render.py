#!/usr/bin/env python3
"""Animated SVG profile cards for the GitHub profile README.

Usage:  python profile/render.py            (writes profile/cards/*.svg and README.md)
        STATIC=1 python profile/render.py   (renders the final frame, no animation)
Edit CONFIG below to change the content. Everything else is generated.
"""
import os, sys, io, re, json, math, base64, random, tarfile, urllib.request, urllib.error
import datetime as dt
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
OUT = ROOT / "cards"
CACHE = ROOT / ".cache"
STATIC = os.environ.get("STATIC") == "1"
TOKEN = os.environ.get("GITHUB_TOKEN", "")

# ----------------------------------------------------------------------------- CONFIG
CONFIG = {
    "username": os.environ.get("GITHUB_REPOSITORY_OWNER") or "cabrelngamaleu",
    "name": "Cabrel Ngamaleu Kakanou",
    "roles": ["Senior Full-Stack Developer", "Backend · DevOps & DevSecOps",
              "Data Governance Consultant", "IT Auditor · CISA · CISSP"],
    "location": "Yaoundé, Cameroon · remote",
    "college": "UPAC · Computer Engineering · 2017",
    "learning": "Learning Microsoft Fabric (DP-600) & Power BI (PL-300)",
    "status": "open to missions",
    "orbit": ["openjdk", "python", "typescript", "docker", "kubernetes", "spring", "githubactions", "linux"],
    "rings": [
        ("// languages & frontend", "FF8A3D", ["openjdk", "python", "typescript", "javascript", "php", "dart",
                                              "react", "angular", "nextdotjs", "flutter", "tailwindcss", "html5"]),
        ("// backend, data & ai", "FFD45C", ["spring", "nodedotjs", "fastapi", "laravel", "postgresql", "mysql",
                                             "mongodb", "redis", "langchain", "nginx", "git", "github"]),
        ("// infrastructure & devsecops", "8FD694", ["docker", "kubernetes", "githubactions", "jenkins", "terraform",
                                                      "ansible", "linux", "vmware", "keycloak", "fortinet", "grafana", "prometheus"]),
    ],
    "about": [
        ("Hey! Who are you and what do you do?",
         "I’m Cabrel, a senior full-stack developer from Yaoundé. I build robust, secure platforms driven by data."),
        ("Nice. What’s your stack?",
         "Java/Spring Boot, Node.js and Python/FastAPI on the backend; React, Angular and Next.js on the front; Docker, Kubernetes and GitHub Actions to ship."),
        ("Any credentials to back that up?",
         "CISA, CISSP, ISO 27001 Lead Implementer and PMO Professional, on top of an engineering degree (top of my class, UPAC 2017)."),
        ("What are you working on right now?",
         "Data governance for Activa Group with NTI Advisory, and backend & DevSecOps work at Amara Tech. More on cabrel-ngamaleu.tech."),
    ],
    # repo, display title, description, language, language colour, tech slugs  (repo URL = github.com/<user>/<repo>)
    "projects": [
        ("agent-guard", "Agent Guard", "Control gateway for AI agents: rules decide, a human approves sensitive actions, every decision leaves a verifiable trail.",
         "Python", "3572A5", ["fastapi", "nextdotjs", "keycloak"]),
        ("TransAfrikMob", "CrossPay Africa", "Cross-border payments for Africa: mobile app, API, KYC and Orange Money / MTN MoMo adapters.",
         "TypeScript", "3178C6", ["nodedotjs", "react"]),
        ("kyc-document-upload-system", "KYC Document Upload", "Secure KYC document handling: direct S3 upload through pre-signed URLs, JWT, CSRF and XSS protection.",
         "Java", "B07219", ["spring", "angular", "docker"]),
        ("quizbattle-frontend", "QuizBattle", "Multiplayer trivia game with join-by-code sessions and live leaderboards, deployed on Vercel.",
         "TypeScript", "3178C6", ["nextdotjs", "tailwindcss", "laravel"]),
    ],
    # handles and solved counts; leave empty to hide the Competitive Programming card
    # ("LeetCode", "leetcode", "<handle>", <solved>, <target>, False, "https://leetcode.com/u/<handle>/"),
    "platforms": [],
    "links": [  # label, kind, url
        ("Email", "email", "mailto:ncabrel@yahoo.fr"),
        ("LinkedIn", "linkedin", "https://cm.linkedin.com/in/cabrel-ngamaleu-kakanou-26b56a7a"),
        ("Website", "web", "https://cabrel-ngamaleu.tech/"),
        ("Book a call", "call", "https://cal.com/cabrel-ngamaleu/30min"),
        ("WhatsApp", "whatsapp", "https://wa.me/237695669921"),
    ],
    "footer": "Thanks for stopping by — let’s build something that scales.",
}
USER = CONFIG["username"]

# ----------------------------------------------------------------------------- palette
W, HW = 1280, 630
BG, BORDER, TEXT, MUTED = "#0F1012", "#26292E", "#F3EEE6", "#A29C94"
TANG, BUTTER, SAGE, BLUSH = "#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
DARK = "#0F1012"


def esc(s):
    return escape(str(s), quote=True)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_hex(c):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in c)


def mix(a, b, t):
    A, B = hex_rgb(a), hex_rgb(b)
    return rgb_hex([A[i] + (B[i] - A[i]) * t for i in range(3)])


def lum(h):
    r, g, b = hex_rgb(h)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def fit_brand(h):
    """Darken very light brand colours so they stay readable on the cream balls."""
    h = h.lstrip("#")
    if lum(h) > 0.68:
        h = mix("#" + h, "#000000", 0.45)[1:]
    return "#" + h.upper()


def f1(v):
    return ("%.1f" % v).rstrip("0").rstrip(".")


def fmt_n(n):
    return f"{int(n):,}".replace(",", " ") if n >= 10000 else f"{int(n):,}"


# ----------------------------------------------------------------------------- fonts
FONT_SPECS = {
    "b5": ("@fontsource/bricolage-grotesque", "bricolage-grotesque-latin-500-normal.woff", "Bricolage", 500),
    "b7": ("@fontsource/bricolage-grotesque", "bricolage-grotesque-latin-700-normal.woff", "Bricolage", 700),
    "b8": ("@fontsource/bricolage-grotesque", "bricolage-grotesque-latin-800-normal.woff", "Bricolage", 800),
    "m4": ("@fontsource/fragment-mono", "fragment-mono-latin-400-normal.woff", "Frag", 400),
}


class Fonts:
    _ttf = {}

    @classmethod
    def path(cls, key):
        pkg, fn = FONT_SPECS[key][0], FONT_SPECS[key][1]
        p = CACHE / "fonts" / fn
        if not p.exists():
            cls._fetch(pkg)
        return p

    @staticmethod
    def _fetch(pkg):
        (CACHE / "fonts").mkdir(parents=True, exist_ok=True)
        meta = json.load(urllib.request.urlopen(f"https://registry.npmjs.org/{pkg}/latest", timeout=60))
        data = urllib.request.urlopen(meta["dist"]["tarball"], timeout=120).read()
        wanted = {v[1] for v in FONT_SPECS.values() if v[0] == pkg}
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for m in t.getmembers():
                base = m.name.rsplit("/", 1)[-1]
                if base in wanted:
                    (CACHE / "fonts" / base).write_bytes(t.extractfile(m).read())

    @classmethod
    def ttf(cls, key):
        from fontTools.ttLib import TTFont
        if key not in cls._ttf:
            f = TTFont(str(cls.path(key)))
            cls._ttf[key] = (f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)
        return cls._ttf[key]

    @classmethod
    def width(cls, key, s, size):
        cmap, hmtx, upm = cls.ttf(key)
        tot = 0
        for ch in s:
            g = cmap.get(ord(ch))
            tot += hmtx[g][0] if g else upm * 0.5
        return tot / upm * size

    @classmethod
    def subset_b64(cls, key, chars):
        from fontTools.ttLib import TTFont
        from fontTools import subset
        o = subset.Options()
        o.layout_features = ["kern"]
        o.name_IDs = []
        o.hinting = False
        o.notdef_outline = False
        f = TTFont(str(cls.path(key)))
        s = subset.Subsetter(o)
        s.populate(text="".join(sorted(chars)))
        s.subset(f)
        f.flavor = "woff"
        buf = io.BytesIO()
        f.save(buf)
        return base64.b64encode(buf.getvalue()).decode()


def wrap(key, text, size, maxw):
    lines, cur = [], ""
    for word in text.split(" "):
        t = (cur + " " + word).strip()
        if Fonts.width(key, t, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------------------- icons
ICONS = json.loads((ROOT / "icons.json").read_text())
ICONS["linkedin"] = {"title": "LinkedIn", "hex": "0A66C2", "path":
    "M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433c-1.144 0-2.063-.926-2.063-2.065 0-1.138.92-2.063 2.063-2.063 1.14 0 2.064.925 2.064 2.063 0 1.139-.925 2.065-2.064 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"}


def icon(slug, x, y, size, fill=None):
    """simple-icons glyph (24x24 grid) centred on x,y."""
    ic = ICONS[slug]
    k = size / 24.0
    col = fill or fit_brand(ic["hex"])
    return (f'<path transform="translate({f1(x - size / 2)} {f1(y - size / 2)}) scale({k:.4f})" '
            f'd="{ic["path"]}" fill="{col}"/>')


# ----------------------------------------------------------------------------- card
class Card:
    def __init__(self, name, w, h, label, frame=True, bg=BG):
        self.name, self.w, self.h, self.label, self.frame, self.bg = name, w, h, label, frame, bg
        self.defs, self.cssl, self.body = [], [], []
        self.used = {k: set() for k in FONT_SPECS}
        self._n = 0

    def uid(self, p="g"):
        self._n += 1
        return f"{p}{self._n}"

    def add(self, s):
        self.body.append(s)

    def d(self, s):
        self.defs.append(s)

    def css(self, s):
        """Plain CSS (always emitted)."""
        self.cssl.append(s)

    def anim(self, s):
        """Animation CSS (skipped in STATIC mode)."""
        if not STATIC:
            self.cssl.append(s)

    def motion(self, fn):
        """fn(animated, sfx) -> markup. Animated copy hidden under prefers-reduced-motion; static copy shown instead."""
        if STATIC:
            return fn(False, "s")
        return f'<g class="mo">{fn(True, "a")}</g><g class="rm">{fn(False, "s")}</g>'

    def text(self, x, y, s, font="b5", size=16, fill=TEXT, anchor="start", extra=""):
        self.used[font].update(s)
        fam, wt = FONT_SPECS[font][2], FONT_SPECS[font][3]
        t = (f'<text x="{f1(x)}" y="{f1(y)}" font-family="{fam}, sans-serif" font-weight="{wt}" '
             f'font-size="{f1(size)}" fill="{fill}"')
        if anchor != "start":
            t += f' text-anchor="{anchor}"'
        t += f'{(" " + extra) if extra else ""}>{esc(s)}</text>'
        return t

    def tw(self, font, s, size):
        return Fonts.width(font, s, size)

    def render(self):
        fonts = ""
        for k, chars in self.used.items():
            if chars:
                _, _, fam, wt = FONT_SPECS[k]
                fonts += (f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                          f"src:url(data:font/woff;base64,{Fonts.subset_b64(k, chars)}) format('woff')}}")
        base = (".rm{display:none}@media (prefers-reduced-motion:reduce){*{animation:none!important}"
                ".mo{display:none}.rm{display:inline}}")
        if STATIC:
            base += "*{animation:none!important}"
        style = f"<style>{fonts}{base}{''.join(self.cssl)}</style>"
        frame = ""
        if self.frame:
            frame = (f'<rect x=".5" y=".5" width="{self.w - 1}" height="{self.h - 1}" rx="18" fill="{self.bg}" stroke="{BORDER}"/>')
        else:
            frame = f'<rect width="{self.w}" height="{self.h}" rx="18" fill="{self.bg}"/>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.label)}">'
                f'<title>{esc(self.label)}</title>{style}'
                f'<defs><clipPath id="frameclip"><rect width="{self.w}" height="{self.h}" rx="18"/></clipPath>{"".join(self.defs)}</defs>'
                f'{frame}<g clip-path="url(#frameclip)">{"".join(self.body)}</g></svg>')


def sample_tag(c, x, y, anchor="end"):
    return c.text(x, y, "sample data", "m4", 11, MUTED, anchor, 'opacity=".7"')


# ----------------------------------------------------------------------------- data
def gql(query):
    req = urllib.request.Request("https://api.github.com/graphql", data=json.dumps({"query": query}).encode(),
                                 headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
                                          "User-Agent": "profile-cards"})
    r = json.load(urllib.request.urlopen(req, timeout=60))
    if "errors" in r and not r.get("data"):
        raise RuntimeError(r["errors"])
    return r["data"]


def today():
    return dt.date.today()


def sample_data():
    rnd = random.Random(7)
    t = today()
    days = []
    for i in range(400, -1, -1):
        d = t - dt.timedelta(days=i)
        wd = d.weekday()
        base = 0 if rnd.random() < (0.42 if wd >= 5 else 0.22) else rnd.choice([1, 1, 2, 3, 4, 5, 7, 9])
        if (i // 30) % 5 == 2:
            base = int(base * 2.2)
        if 40 < i < 52:
            base = 0
        days.append((d, base))
    days[-1] = (days[-1][0], 4)
    return dict(sample=True, name=CONFIG["name"], login=USER, created=dt.date(2018, 10, 1), followers=28, stars=41,
                repos=17, commits=1260, prs=64, issues=22, reviews=9, contributed=9,
                languages=[("Python", "#3572A5", 420000), ("JavaScript", "#F1E05A", 300000), ("PHP", "#4F5D95", 210000),
                           ("Java", "#B07219", 140000), ("Dart", "#00B4AB", 90000), ("Shell", "#89E051", 40000)],
                days=days)


def fetch_data():
    if not TOKEN:
        print("! GITHUB_TOKEN missing: using SAMPLE data")
        return sample_data()
    try:
        q = ('{ user(login:"%s"){ name login createdAt followers{totalCount} '
             'repositories(ownerAffiliations:OWNER,isFork:false,first:100,orderBy:{field:STARGAZERS,direction:DESC}){totalCount '
             'nodes{stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}} '
             'repositoriesContributedTo(first:1,contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,REPOSITORY]){totalCount} '
             'pullRequests{totalCount} issues{totalCount} '
             'contributionsCollection{totalPullRequestReviewContributions}}}' % USER)
        u = gql(q)["user"]
        created = dt.datetime.strptime(u["createdAt"][:10], "%Y-%m-%d").date()
        t = today()
        parts = []
        for y in range(created.year, t.year + 1):
            to = min(dt.datetime(y, 12, 31, 23, 59, 59), dt.datetime.utcnow()).strftime("%Y-%m-%dT%H:%M:%SZ")
            parts.append(f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{to}")'
                         '{totalCommitContributions restrictedContributionsCount '
                         'contributionCalendar{weeks{contributionDays{date contributionCount}}}}')
        cc = gql('{ user(login:"%s"){ %s }}' % (USER, " ".join(parts)))["user"]
        days, commits = {}, 0
        for v in cc.values():
            commits += v["totalCommitContributions"] + v["restrictedContributionsCount"]
            for w in v["contributionCalendar"]["weeks"]:
                for d in w["contributionDays"]:
                    days[d["date"]] = d["contributionCount"]
        daylist = sorted((dt.datetime.strptime(k, "%Y-%m-%d").date(), v) for k, v in days.items())
        langs = {}
        stars = 0
        for r in u["repositories"]["nodes"]:
            stars += r["stargazerCount"]
            for e in r["languages"]["edges"]:
                n = e["node"]
                cur = langs.get(n["name"], [n["color"] or "#A29C94", 0])
                cur[1] += e["size"]
                langs[n["name"]] = cur
        languages = sorted(((k, v[0], v[1]) for k, v in langs.items()), key=lambda x: -x[2])
        return dict(sample=False, name=u["name"] or CONFIG["name"], login=u["login"], created=created,
                    followers=u["followers"]["totalCount"], stars=stars, repos=u["repositories"]["totalCount"],
                    commits=commits, prs=u["pullRequests"]["totalCount"], issues=u["issues"]["totalCount"],
                    reviews=u["contributionsCollection"]["totalPullRequestReviewContributions"],
                    contributed=u["repositoriesContributedTo"]["totalCount"], languages=languages or sample_data()["languages"],
                    days=daylist)
    except Exception as e:  # noqa
        print("! GraphQL failed (%s): using SAMPLE data" % e)
        return sample_data()


def get_avatar():
    from PIL import Image, ImageDraw
    try:
        raw = urllib.request.urlopen(urllib.request.Request(f"https://avatars.githubusercontent.com/{USER}?s=440",
                                                            headers={"User-Agent": "profile-cards"}), timeout=30).read()
        return Image.open(io.BytesIO(raw)).convert("RGB").resize((240, 240)), False
    except Exception as e:  # noqa
        print("! avatar fallback (%s)" % e)
    im = Image.new("RGB", (240, 240))
    px = im.load()
    for y in range(240):
        for x in range(240):
            t = (x + y) / 480
            px[x, y] = tuple(int(a + (b - a) * t) for a, b in zip(hex_rgb("#FF8A3D"), hex_rgb("#FFD45C")))
    dr = ImageDraw.Draw(im)
    dr.ellipse((70, 40, 170, 140), fill="#0F1012")
    dr.ellipse((30, 150, 210, 330), fill="#0F1012")
    return im, True


def scrape_achievements():
    """[(slug, name, tier)] from github.com/USER?tab=achievements, or sample list."""
    sample = [("pull-shark", "Pull Shark", 2), ("starstruck", "Starstruck", 1), ("quickdraw", "Quickdraw", 1),
              ("yolo", "YOLO", 1), ("galaxy-brain", "Galaxy Brain", 2), ("pair-extraordinaire", "Pair Extraordinaire", 3),
              ("arctic-code-vault-contributor", "Arctic Code Vault", 1), ("open-sourcerer", "Open Sourcerer", 1)]
    try:
        req = urllib.request.Request(f"https://github.com/{USER}?tab=achievements",
                                     headers={"User-Agent": "Mozilla/5.0 profile-cards"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf8", "ignore")
        out, seen = [], set()
        for m in re.finditer(r'achievement=([a-z0-9-]+)', html):
            slug = m.group(1)
            if slug in seen:
                continue
            seen.add(slug)
            chunk = html[m.end():m.end() + 1800]
            nm = re.search(r'<h3[^>]*>\s*([^<]+?)\s*</h3>', chunk)
            tr = re.search(r'>\s*x(\d+)\s*<', chunk)
            name = (nm.group(1) if nm else slug.replace("-", " ").title())
            out.append((slug, name.replace("&#39;", "’"), int(tr.group(1)) if tr else 1))
        if out:
            return out, False
    except Exception as e:  # noqa
        print("! achievements fallback (%s)" % e)
    return sample, True


# ----------------------------------------------------------------------------- derived stats
def level(count, mx):
    if count <= 0:
        return 0
    return max(1, min(5, math.ceil(count / mx * 5)))


def grid53(days):
    """53 columns x 7 rows ending on today's column. cell = (date, count) or None."""
    t = today()
    wd = (t.weekday() + 1) % 7  # sunday=0
    start = t - dt.timedelta(days=52 * 7 + wd)
    m = {d: c for d, c in days}
    cols = []
    for c in range(53):
        col = []
        for r in range(7):
            d = start + dt.timedelta(days=c * 7 + r)
            col.append((d, m.get(d, 0)) if d <= t else None)
        cols.append(col)
    return cols


def streaks(days):
    t = today()
    m = {d: c for d, c in days}
    best, best_rng, run, run_start = 0, None, 0, None
    d = min(m)
    while d <= t:
        if m.get(d, 0) > 0:
            if run == 0:
                run_start = d
            run += 1
            if run > best:
                best, best_rng = run, (run_start, d)
        else:
            run = 0
        d += dt.timedelta(days=1)
    cur, cur_rng = 0, None
    d = t if m.get(t, 0) > 0 else t - dt.timedelta(days=1)
    end = d
    while m.get(d, 0) > 0:
        cur += 1
        d -= dt.timedelta(days=1)
    if cur:
        cur_rng = (d + dt.timedelta(days=1), end)
    return cur, cur_rng, best, best_rng


def rank_of(s):
    def expc(x): return 1 - 2 ** (-x)
    def logc(x): return x / (1 + x)
    wts = [(2, expc(s["commits"] / 250)), (3, expc(s["prs"] / 50)), (1, expc(s["issues"] / 25)),
           (1, expc(s["reviews"] / 2)), (4, logc(s["stars"] / 50)), (1, logc(s["followers"] / 10))]
    tot = sum(w for w, _ in wts)
    pct = (1 - sum(w * v for w, v in wts) / tot) * 100
    for thr, lab in [(1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+")]:
        if pct <= thr:
            return lab, pct
    return "B", pct


def dfmt(d):
    return d.strftime("%b ") + str(d.day) + d.strftime(", %Y")


# ============================================================================= CARDS
def pct(t, total):
    return "%.2f%%" % (t / total * 100)


def photo_b64(img):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


STROKE_ICONS = {
    "pin": ["M8 1.5a4.8 4.8 0 0 0-4.8 4.8C3.2 9.8 8 14.5 8 14.5s4.8-4.7 4.8-8.2A4.8 4.8 0 0 0 8 1.5z",
            "M8 4.6a1.7 1.7 0 1 0 0 3.4 1.7 1.7 0 0 0 0-3.4z"],
    "cap": ["M1 6l7-3.5L15 6l-7 3.5z", "M4 7.8v3.2c0 1 1.8 2 4 2s4-1 4-2V7.8"],
    "book": ["M2 3h4.2A1.8 1.8 0 0 1 8 4.8V13a1.4 1.4 0 0 0-1.4-1.4H2z", "M14 3H9.8A1.8 1.8 0 0 0 8 4.8V13a1.4 1.4 0 0 1 1.4-1.4H14z"],
}


def stroke_icon(name, x, y, col, delay):
    ps = "".join(f'<path class="dr" pathLength="1" d="{p}" style="animation-delay:{delay}s"/>' for p in STROKE_ICONS[name])
    return (f'<g transform="translate({f1(x)} {f1(y)}) scale(1.25)" fill="none" stroke="{col}" stroke-width="1.3" '
            f'stroke-linecap="round" stroke-linejoin="round">{ps}</g>')


# ----------------------------------------------------------------------------- 1 header
def card_header(D, img, b64, avatar_sample):
    H = 530
    c = Card("header", W, H, f"{CONFIG['name']} - GitHub profile header")
    CX, CY = 250, 250
    # --- tiles
    n = 24
    cell = 200 / n
    small = img.resize((n, n))
    px = small.load()
    rnd = random.Random(3)
    tiles = []
    for ix in range(n):
        for iy in range(n):
            x0, y0 = CX - 100 + ix * cell, CY - 100 + iy * cell
            if math.hypot(x0 + cell / 2 - CX, y0 + cell / 2 - CY) > 100:
                continue
            col = rgb_hex(px[ix, iy])
            tiles.append(f'<rect class="t" x="{f1(x0)}" y="{f1(y0)}" width="{f1(cell + .6)}" height="{f1(cell + .6)}" fill="{col}" '
                         f'style="--dx:{int(rnd.uniform(-430, 430))}px;--dy:{int(rnd.uniform(-430, 430))}px;'
                         f'--r:{int(rnd.uniform(-540, 540))}deg;animation-delay:{rnd.uniform(0, .9):.2f}s"/>')
    c.d(f'<clipPath id="av"><circle cx="{CX}" cy="{CY}" r="100"/></clipPath>')
    c.d(f'<linearGradient id="ring" gradientUnits="userSpaceOnUse" x1="{CX - 115}" y1="{CY}" x2="{CX + 115}" y2="{CY}">'
        f'<stop offset="0" stop-color="{TANG}"/><stop offset=".5" stop-color="{BUTTER}"/><stop offset="1" stop-color="{SAGE}"/></linearGradient>')
    c.d('<linearGradient id="scan" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        '<stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    # --- halo bars (weekly contributions)
    cols = grid53(D["days"])
    weeks = [sum(x[1] for x in col if x) for col in cols[-52:]]
    mx = max(weeks) or 1
    bars = []
    for i, v in enumerate(weeks):
        ang = i * 360 / 52
        ln = 6 + v / mx * 34
        colr = HEAT[max(1, level(v, mx))] if v > 0 else "#2A2D33"
        bars.append(f'<line class="bar" pathLength="1" x1="{CX}" y1="{CY - 126}" x2="{CX}" y2="{f1(CY - 126 - ln)}" stroke="{colr}" '
                    f'stroke-width="4" stroke-linecap="round" transform="rotate({f1(ang)} {CX} {CY})" '
                    f'style="animation-delay:{i * .035:.2f}s,{(i % 13) * .4:.1f}s"/>')
    # --- orbit
    orbit = []
    for i, slug in enumerate(CONFIG["orbit"]):
        a = math.radians(i * 360 / len(CONFIG["orbit"]) - 90)
        ox, oy = CX + 195 * math.cos(a), CY + 195 * math.sin(a)
        orbit.append(f'<g transform="translate({f1(ox)} {f1(oy)})"><g class="unspin"><circle r="20" fill="{TEXT}" stroke="#D9D0C1"/>'
                     f'{icon(slug, 0, 0, 22)}</g></g>')
    # --- avatar group
    c.add(f'<circle cx="{CX}" cy="{CY}" r="195" fill="none" stroke="#3A3E45" stroke-width="1.4" stroke-dasharray="3 8"/>')
    c.add(f'<g class="orb">{"".join(orbit)}</g>')
    c.add("".join(bars))
    c.add(f'<circle class="spin" cx="{CX}" cy="{CY}" r="112" fill="none" stroke="url(#ring)" stroke-width="5" stroke-dasharray="520 190" stroke-linecap="round"/>')
    c.add(f'<circle cx="{CX}" cy="{CY}" r="101" fill="#1C1E22"/>')
    c.add(f'<image class="photo" clip-path="url(#av)" x="{CX - 100}" y="{CY - 100}" width="200" height="200" xlink:href="data:image/jpeg;base64,{b64}"/>')
    c.add(f'<g clip-path="url(#av)">{"".join(tiles)}</g>')
    c.add(f'<g clip-path="url(#av)"><rect class="sweep" x="{CX - 160}" y="{CY - 100}" width="70" height="200" fill="url(#scan)"/></g>')
    # status bubble
    st = CONFIG["status"]
    sw = c.tw("m4", st, 12) + 38
    c.add(f'<g><rect x="{f1(CX - sw / 2)}" y="{CY + 214}" width="{f1(sw)}" height="28" rx="14" fill="#14161A" stroke="{BORDER}"/>'
          f'<circle class="pulse" cx="{f1(CX - sw / 2 + 15)}" cy="{CY + 228}" r="4.5" fill="{SAGE}"/>'
          + c.text(CX - sw / 2 + 27, CY + 232.5, st, "m4", 12, TEXT) + '</g>')
    # --- right column
    X0 = 540
    c.add(c.text(X0, 70, "~/github", "m4", 18, MUTED) + c.text(X0 + c.tw("m4", "~/github ", 18), 70, "$", "m4", 18, TANG)
          + c.text(X0 + c.tw("m4", "~/github $ ", 18), 70, "whoami", "m4", 18, TEXT))
    words = CONFIG["name"].split()
    lines = [CONFIG["name"]]
    if c.tw("b8", CONFIG["name"], 70) > W - X0 - 40:
        lines = [" ".join(words[:-1]), words[-1]]
    y = 148
    for ln in lines:
        c.add(c.text(X0 - 3, y, ln, "b8", 70, TEXT, extra='class="up"'))
        y += 72
    y -= 72
    ty = y + 56
    # typewriter
    fs = 24
    cw = c.tw("m4", "M", fs)
    c.add(c.text(X0, ty, ">", "m4", fs, MUTED))
    tx = X0 + cw * 2
    roles = CONFIG["roles"]
    for i, r in enumerate(roles):
        L = cw * len(r)
        s = i * 100 / len(roles)
        span = 100 / len(roles)
        p = lambda f: f"{s + span * f:.2f}%"
        nst = len(r)
        o = "1" if i == 0 else "0"
        kf_o = (f"@keyframes ro{i}{{0%{{opacity:{1 if i == 0 else 0}}}" + (f"{s:.2f}%{{opacity:0}}{s + .01:.2f}%{{opacity:1}}" if i else "")
                + f"{p(.94)}{{opacity:1}}{s + span * .94 + .01:.2f}%{{opacity:0}}100%{{opacity:{1 if False else 0}}}}}")
        if i == 0:
            kf_o = (f"@keyframes ro0{{0%{{opacity:1}}{p(.94)}{{opacity:1}}{s + span * .94 + .01:.2f}%{{opacity:0}}100%{{opacity:0}}}}")
            kf_o = kf_o.replace("100%{opacity:0}}", "99.9%{opacity:0}100%{opacity:1}}") if len(roles) == 1 else kf_o
        kf_c = (f"@keyframes cv{i}{{0%{{transform:scaleX(1)}}{p(0)}{{transform:scaleX(1);animation-timing-function:steps({nst},end)}}"
                f"{p(.38)}{{transform:scaleX(0)}}{p(.82)}{{transform:scaleX(0);animation-timing-function:steps({nst},end)}}"
                f"{p(.94)}{{transform:scaleX(1)}}100%{{transform:scaleX(1)}}}}")
        kf_u = (f"@keyframes cu{i}{{0%{{transform:translateX(0)}}{p(0)}{{transform:translateX(0);animation-timing-function:steps({nst},end)}}"
                f"{p(.38)}{{transform:translateX({f1(L)}px)}}{p(.82)}{{transform:translateX({f1(L)}px);animation-timing-function:steps({nst},end)}}"
                f"{p(.94)}{{transform:translateX(0)}}100%{{transform:translateX(0)}}}}")
        c.anim(kf_o + kf_c + kf_u)
        c.css(f".ro{i}{{opacity:{o};animation:ro{i} 16s linear infinite}}"
              f".cv{i}{{transform-box:fill-box;transform-origin:100% 50%;transform:scaleX(0);animation:cv{i} 16s linear infinite}}"
              f".cu{i}{{transform:translateX({f1(L)}px);animation:cu{i} 16s linear infinite}}")
        c.add(f'<g class="ro{i}">' + c.text(tx, ty, r, "m4", fs, BUTTER)
              + f'<rect class="cv{i}" x="{f1(tx - 2)}" y="{ty - 24}" width="{f1(L + 6)}" height="34" fill="{BG}"/>'
              + f'<g class="cu{i}"><rect class="blink" x="{f1(tx + 2)}" y="{ty - 21}" width="{f1(cw * .8)}" height="28" fill="{TANG}"/></g></g>')
    # info lines
    iy = ty + 52
    for k, (ic, txt) in enumerate([("pin", CONFIG["location"]), ("cap", CONFIG["college"]), ("book", CONFIG["learning"])]):
        yy = iy + k * 34
        c.add(stroke_icon(ic, X0, yy - 17, TANG if k == 0 else BUTTER if k == 1 else SAGE, .3 + k * .25))
        c.add(c.text(X0 + 30, yy - 2, txt, "b5", 19, TEXT if k == 0 else MUTED, extra='class="up"'))
    # stats
    yearly = sum(v for d, v in D["days"] if d > today() - dt.timedelta(days=365))
    stats = [("followers", D["followers"], TANG), ("stars", D["stars"], BUTTER), ("repos", D["repos"], SAGE),
             ("contributions / yr", yearly, BLUSH)]
    sy = iy + 3 * 34 + 44
    sx = X0
    for k, (lab, v, col) in enumerate(stats):
        c.add(f'<g class="up" style="animation-delay:{.5 + k * .12:.2f}s">' + c.text(sx, sy, fmt_n(v), "b8", 40, col)
              + c.text(sx, sy + 22, lab, "m4", 13, MUTED) + "</g>")
        sx += max(c.tw("b8", fmt_n(v), 40), c.tw("m4", lab, 13)) + 52
    if D["sample"] or avatar_sample:
        c.add(sample_tag(c, W - 24, H - 16))
    # css
    c.css(".t{transform-box:fill-box;transform-origin:center;opacity:0}.photo{opacity:1}.sweep{opacity:0}"
          ".spin{transform-origin:%dpx %dpx}.orb{transform-origin:%dpx %dpx}.unspin{transform-origin:0px 0px}" % (CX, CY, CX, CY))
    c.anim("@keyframes tl{0%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.3)}"
           "12%{opacity:1;transform:none}26%{opacity:1;transform:none}31%{opacity:0;transform:none}80%{opacity:0;transform:none}"
           "81%{opacity:1;transform:none}88%{opacity:1;transform:none}98%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.3)}"
           "100%{opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.3)}}"
           "@keyframes ph{0%{opacity:0}22%{opacity:0}31%{opacity:1}79%{opacity:1}82%{opacity:0}100%{opacity:0}}"
           "@keyframes sw{0%,36%{opacity:0;transform:translateX(0)}37%{opacity:1}46%{opacity:1;transform:translateX(330px)}47%,100%{opacity:0;transform:translateX(330px)}}"
           "@keyframes spin{to{transform:rotate(360deg)}}@keyframes unspin{to{transform:rotate(-360deg)}}"
           "@keyframes grow{from{stroke-dasharray:1;stroke-dashoffset:1}to{stroke-dasharray:1;stroke-dashoffset:0}}"
           "@keyframes breathe{0%,100%{opacity:.7}50%{opacity:1}}@keyframes blink{50%{opacity:0}}"
           "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}"
           "@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}"
           "@keyframes draw{from{stroke-dasharray:1;stroke-dashoffset:1}to{stroke-dasharray:1;stroke-dashoffset:0}}")
    c.css(".t{animation:tl 14s linear infinite both}.photo{animation:ph 14s linear infinite}.sweep{animation:sw 14s linear infinite}"
          ".spin{animation:spin 9s linear infinite}.orb{animation:spin 60s linear infinite}.unspin{animation:unspin 60s linear infinite}"
          ".bar{animation:grow 1.1s ease-out both,breathe 6s ease-in-out infinite}.blink{animation:blink 1s step-end infinite}"
          ".pulse{animation:pulse 2s ease-in-out infinite}.up{animation:up .9s ease-out both}.dr{animation:draw 1.2s ease-out both}")
    return c


# ----------------------------------------------------------------------------- 2 about (chat)
def card_about(D, b64):
    msgs = []
    for q, a in CONFIG["about"]:
        msgs += [(q, "L"), (a, "R")]
    size, lh, px_, py_, maxw = 17, 24, 20, 14, 620
    y = 124
    lay = []
    for k, (t, side) in enumerate(msgs):
        lines = wrap("b5", t, size, maxw - 2 * px_)
        w = max(Fonts.width("b5", l, size) for l in lines) + 2 * px_
        h = len(lines) * lh + 2 * py_
        x = 40 if side == "L" else W - 40 - w
        lay.append((t, side, lines, x, y, w, h))
        y += h + 18
    H = int(y + 24)
    c = Card("about", W, H, "About me as a chat conversation")
    c.d('<clipPath id="mini"><circle cx="72" cy="52" r="24"/></clipPath>')
    c.add(f'<rect x="0" y="0" width="{W}" height="96" fill="#14161A"/><line x1="0" y1="96.5" x2="{W}" y2="96.5" stroke="{BORDER}"/>')
    c.add(f'<circle cx="72" cy="52" r="26" fill="{TANG}"/><image clip-path="url(#mini)" x="48" y="28" width="48" height="48" xlink:href="data:image/jpeg;base64,{b64}"/>')
    c.add(f'<circle cx="92" cy="72" r="8" fill="#14161A"/><circle class="pulse" cx="92" cy="72" r="5.5" fill="{SAGE}"/>')
    c.add(c.text(116, 48, CONFIG["name"].split()[0] + " " + CONFIG["name"].split()[1], "b7", 22, TEXT))
    c.add(c.text(116, 72, "online · usually replies in a commit", "m4", 13, SAGE))
    c.add(c.text(W - 40, 56, "about.me", "m4", 13, MUTED, "end"))
    P = lambda t: t / 22 * 100
    kfs = []
    for k, (t, side, lines, x, y0, w, h) in enumerate(lay):
        ts = 0.8 + k * 2.35
        kfs.append(f"@keyframes in{k}{{0%{{opacity:0}}{P(ts):.2f}%{{opacity:0}}{P(ts) + .01:.2f}%{{opacity:1}}{P(ts + .9):.2f}%{{opacity:1}}"
                   f"{P(ts + .9) + .01:.2f}%{{opacity:0}}100%{{opacity:0}}}}"
                   f"@keyframes bb{k}{{0%{{opacity:0;transform:scale(.7)}}{P(ts + .9):.2f}%{{opacity:0;transform:scale(.7)}}"
                   f"{P(ts + 1.05):.2f}%{{opacity:1;transform:scale(1.06)}}{P(ts + 1.35):.2f}%{{opacity:1;transform:scale(1)}}"
                   f"{P(20.3):.2f}%{{opacity:1;transform:scale(1)}}{P(21.1):.2f}%{{opacity:0;transform:scale(1)}}100%{{opacity:0;transform:scale(.7)}}}}")
        origin = "0% 100%" if side == "L" else "100% 100%"
        fill, tc = ("#26292E", TEXT) if side == "L" else (TANG, "#1A1208")
        c.css(f".in{k}{{opacity:0;animation:in{k} 22s linear infinite}}"
              f".bb{k}{{transform-box:fill-box;transform-origin:{origin};animation:bb{k} 22s linear infinite}}")
        ix = x if side == "L" else x + w - 78
        c.add(f'<g class="in{k}"><rect x="{f1(ix)}" y="{y0}" width="78" height="40" rx="18" fill="{fill}"/>'
              + "".join(f'<circle class="dot" cx="{ix + 25 + j * 14}" cy="{y0 + 20}" r="4" fill="{tc if side == "R" else MUTED}" style="animation-delay:{j * .15}s"/>' for j in range(3)) + '</g>')
        tx = "".join(c.text(x + px_, y0 + py_ + 18 + j * lh, ln, "b5", size, tc) for j, ln in enumerate(lines))
        c.add(f'<g class="bb{k}"><rect x="{f1(x)}" y="{y0}" width="{f1(w)}" height="{h}" rx="18" fill="{fill}"/>{tx}</g>')
    c.anim("".join(kfs) + "@keyframes dot{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-6px)}}"
           "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}")
    c.css(".dot{animation:dot .9s ease-in-out infinite}.pulse{animation:pulse 2s ease-in-out infinite}")
    return c


# ----------------------------------------------------------------------------- 3 tech stack
def ball_def(slug, uid):
    ic = ICONS[slug]
    return (f'<g id="{uid}"><ellipse cx="0" cy="35" rx="22" ry="5.5" fill="#000" opacity=".38" filter="url(#bsh)"/>'
            f'<circle r="30" fill="url(#ballg)"/><circle r="30" fill="url(#ballr)"/>'
            f'{icon(slug, 0, 1, 30)}<ellipse cx="-9" cy="-15" rx="12" ry="6" transform="rotate(-32 -9 -15)" fill="#fff" opacity=".6"/>'
            f'<circle r="29.5" fill="none" stroke="#8C8272" stroke-opacity=".35"/></g>')


def card_tech():
    ROWS = 3
    cx, R, ry, step = 640, 500, 58, 220
    first = 235
    H = first + (ROWS - 1) * step + ry + 80
    c = Card("tech", W, H, "Tech stack: 36 tools on three rotating rings")
    c.d('<radialGradient id="ballg" cx=".35" cy=".3" r=".85"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".55" stop-color="#E9E1D3"/><stop offset="1" stop-color="#B7AD9E"/></radialGradient>'
        '<radialGradient id="ballr" cx=".5" cy=".5" r=".5"><stop offset=".72" stop-color="#3C2D19" stop-opacity="0"/><stop offset="1" stop-color="#3C2D19" stop-opacity=".38"/></radialGradient>'
        '<filter id="bsh" x="-50%" y="-100%" width="200%" height="300%"><feGaussianBlur stdDeviation="3"/></filter>')
    uids = {}
    for _, _, sl in CONFIG["rings"]:
        for s in sl:
            if s not in uids:
                uids[s] = "tb_" + s
                c.d(ball_def(s, uids[s]))
    c.add(c.text(60, 62, "Tech Stack", "b8", 34, TEXT) + c.text(60, 88, "36 tools I reach for, in three orbits", "m4", 14, MUTED))
    N = 48
    for ri, (title, col, slugs) in enumerate(CONFIG["rings"]):
        cy = first + ri * step
        tilt = -3 if ri % 2 == 0 else 3
        dirn = 1 if ri % 2 == 0 else -1
        n = len(slugs)
        c.add(c.text(60, cy - ry - 52, title, "m4", 14, "#" + col.lstrip("#")))

        def items(animated, sfx, half=None):
            out = []
            for k, s in enumerate(slugs):
                a0 = k * 2 * math.pi / n

                def at(u):
                    th = a0 + dirn * 2 * math.pi * u
                    z = math.sin(th)
                    return cx + R * math.cos(th), cy + ry * z, 0.8 + 0.3 * (z + 1) / 2, 0.45 + 0.55 * (z + 1) / 2
                if animated:
                    pts = [at(i / N) for i in range(N + 1)]
                    tr = ";".join(f"{p[0]:.1f},{p[1]:.1f}" for p in pts)
                    sc = ";".join(f"{p[2]:.3f}" for p in pts)
                    op = ";".join(f"{p[3]:.2f}" for p in pts)
                    d = '40s'
                    out.append(f'<g><use xlink:href="#{uids[s]}"/>'
                               f'<animateTransform attributeName="transform" type="translate" values="{tr}" dur="{d}" repeatCount="indefinite"/>'
                               f'<animateTransform attributeName="transform" type="scale" additive="sum" values="{sc}" dur="{d}" repeatCount="indefinite"/>'
                               f'<animate attributeName="opacity" values="{op}" dur="{d}" repeatCount="indefinite"/></g>')
                else:
                    x, y, sc_, op_ = at(0)
                    out.append((y, f'<g transform="translate({x:.1f} {y:.1f}) scale({sc_:.3f})" opacity="{op_:.2f}"><use xlink:href="#{uids[s]}"/></g>'))
            return out

        def build(animated, sfx, ri=ri, cy=cy, tilt=tilt):
            track = (f'<ellipse cx="{cx}" cy="{cy}" rx="{R}" ry="{ry}" fill="none" stroke="#2E3238" stroke-dasharray="2 7"/>')
            disc = (f'<ellipse cx="{cx}" cy="{cy}" rx="{R - 24}" ry="{ry - 14}" fill="#0F1012" fill-opacity=".72" stroke="{BORDER}"/>')
            if animated:
                it = "".join(items(True, sfx))
                cb, cf = f"cb{ri}{sfx}", f"cf{ri}{sfx}"
                defs = (f'<clipPath id="{cb}"><rect x="0" y="{cy - 140}" width="{W}" height="140"/></clipPath>'
                        f'<clipPath id="{cf}"><rect x="0" y="{cy}" width="{W}" height="140"/></clipPath>')
                return (f'<defs>{defs}</defs><g transform="rotate({tilt} {cx} {cy})">{track}<g clip-path="url(#{cb})">{it}</g>{disc}'
                        f'<g clip-path="url(#{cf})">{it}</g></g>')
            lst = sorted(items(False, sfx), key=lambda t: t[0])
            back = "".join(m for y, m in lst if y < cy)
            front = "".join(m for y, m in lst if y >= cy)
            return f'<g transform="rotate({tilt} {cx} {cy})">{track}{back}{disc}{front}</g>'
        c.add(c.motion(build))
    return c


# ----------------------------------------------------------------------------- 4a stats (iso bars + rank coin)
def poly(pts):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def card_stats(D):
    H = 470
    c = Card("stats", HW, H, "GitHub stats as isometric 3D bars with a rank coin")
    rank, pctv = rank_of(D)
    vals = [("commits", D["commits"], TANG), ("PRs", D["prs"], BUTTER), ("issues", D["issues"], SAGE),
            ("stars", D["stars"], BLUSH), ("repos", D["repos"], "#E8DCC8"), ("followers", D["followers"], TANG)]
    c.add(c.text(32, 52, "GitHub Stats", "b8", 28, TEXT) + c.text(32, 74, "@" + D["login"], "m4", 13, MUTED))
    ox, oy, sp, s = 70, 226, 62, 34
    iso = lambda X, Y: (ox + (X - Y) * .866, oy + (X + Y) * .5)
    plate = [iso(-14, -14), iso(5 * sp + s + 14, -14), iso(5 * sp + s + 14, s + 14), iso(-14, s + 14)]
    c.add(f'<polygon points="{poly(plate)}" fill="#14161A" stroke="{BORDER}"/>')
    vmax = max(v for _, v, _ in vals) or 1
    for i, (lab, v, col) in enumerate(vals):
        h = 14 + 104 * math.log(1 + v) / math.log(1 + vmax)
        X = i * sp
        A, B, C, Dd = iso(X, 0), iso(X + s, 0), iso(X + s, s), iso(X, s)
        up = lambda p: (p[0], p[1] - h)
        top = [up(A), up(B), up(C), up(Dd)]
        fx = [B, C, up(C), up(B)]
        fy = [Dd, C, up(C), up(Dd)]
        dl = f"{i * .13:.2f}s"
        c.add(f'<g class="bar3" style="animation-delay:{dl}"><polygon points="{poly(fx)}" fill="{mix(col, "#000000", .45)}"/>'
              f'<polygon points="{poly(fy)}" fill="{mix(col, "#000000", .22)}"/><polygon points="{poly(top)}" fill="{col}"/></g>')
        tcx = (up(A)[0] + up(C)[0]) / 2
        c.add(f'<g class="val" style="animation-delay:{i * .13 + .9:.2f}s">' + c.text(tcx, up(A)[1] - 9, fmt_n(v), "b8", 15, TEXT, "middle") + "</g>")
        c.add(c.text(C[0], C[1] + 17 + (i % 2) * 13, lab, "m4", 10.5, MUTED, "middle"))
    # rank coin
    kx, ky, kr = 506, 190, 58
    c.d('<radialGradient id="coing" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="#FFF3B8"/><stop offset=".5" stop-color="#F2C14E"/><stop offset="1" stop-color="#B9801A"/></radialGradient>'
        f'<clipPath id="coinclip"><circle cx="{kx}" cy="{ky}" r="{kr}"/></clipPath>'
        '<linearGradient id="shine" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".7"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.add(f'<ellipse cx="{kx}" cy="{ky + kr + 22}" rx="{kr * .8}" ry="9" fill="#000" opacity=".35"/>')
    c.add(f'<g class="coin"><circle cx="{kx}" cy="{ky + 8}" r="{kr}" fill="#8A5A0B"/><circle cx="{kx}" cy="{ky}" r="{kr}" fill="url(#coing)" stroke="#FFE08A" stroke-width="2"/>'
          f'<circle cx="{kx}" cy="{ky}" r="{kr - 11}" fill="none" stroke="#B9801A" stroke-width="2" stroke-dasharray="2 5"/>'
          + c.text(kx, ky + 19, rank, "b8", 56, "#5A3A05", "middle")
          + f'<g clip-path="url(#coinclip)"><rect class="shn" x="{kx - kr - 50}" y="{ky - kr}" width="46" height="{kr * 2}" fill="url(#shine)" transform="skewX(-18)"/></g></g>')
    c.add(c.text(kx, ky + kr + 48, "RANK", "m4", 12, MUTED, "middle") + c.text(kx, ky + kr + 68, f"Top {max(1, round(pctv))}%", "b7", 17, BUTTER, "middle"))
    yrs = (today() - D["created"]).days / 365.25
    c.add(c.text(kx, ky + kr + 100, f"{yrs:.1f} yrs on GitHub", "m4", 12, MUTED, "middle")
          + c.text(kx, ky + kr + 118, f"contributed to {D['contributed']} repos", "m4", 12, MUTED, "middle"))
    if D["sample"]:
        c.add(sample_tag(c, HW - 24, H - 24))
    c.css(f".coin{{transform-origin:{kx}px {ky}px}}.bar3,.val{{transform-box:fill-box;transform-origin:50% 100%}}")
    c.anim("@keyframes gr{0%{transform:scaleY(0)}12%{transform:scaleY(1)}100%{transform:scaleY(1)}}"
           "@keyframes pop{0%,10%{opacity:0;transform:scale(.3)}16%{opacity:1;transform:scale(1.25)}20%,92%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(1)}}"
           "@keyframes flip{0%,78%{transform:scaleX(1)}86%{transform:scaleX(.04)}94%,100%{transform:scaleX(1)}}"
           f"@keyframes shn{{0%,30%{{transform:skewX(-18deg) translateX(0)}}60%,100%{{transform:skewX(-18deg) translateX({kr * 2 + 120}px)}}}}")
    c.css(".bar3{animation:gr 10s ease-out infinite both}.val{animation:pop 10s ease-out infinite both}.coin{animation:flip 6s ease-in-out infinite}"
          ".shn{animation:shn 6s ease-in-out infinite}")
    return c


# ----------------------------------------------------------------------------- 4b languages (3D donut)
LANG_COLS = [TANG, BUTTER, SAGE, BLUSH, "#E8DCC8", "#C98A5E", "#7C8A6E", "#5B5F66"]


def ept(cx, cy, rx, ry, deg):
    a = math.radians(deg)
    return cx + rx * math.cos(a), cy + ry * math.sin(a)


def card_langs(D):
    H = 470
    c = Card("langs", HW, H, "Most used languages as a tilted 3D donut")
    tot = sum(b for _, _, b in D["languages"]) or 1
    top = D["languages"][:6]
    rest = tot - sum(b for _, _, b in top)
    items = [(n, b / tot * 100) for n, _, b in top] + ([("Other", rest / tot * 100)] if rest > tot * .005 else [])
    c.add(c.text(32, 52, "Most Used Languages", "b8", 28, TEXT) + c.text(32, 74, "by bytes across public repos", "m4", 13, MUTED))
    cx, cy, R, r, kk, dep = 190, 236, 132, 64, .5, 28
    a = -90.0
    slices = []
    for i, (n, p) in enumerate(items):
        span = min(359.9, p / 100 * 360)
        slices.append((n, p, a, a + span, LANG_COLS[min(i, len(LANG_COLS) - 1)]))
        a += span

    def inter(a0, a1, lo, hi):
        b0, b1 = max(a0, lo), min(a1, hi)
        return (b0, b1) if b1 - b0 > .2 else None

    def wall(rr, b0, b1, col):
        x0, y0 = ept(cx, cy, rr, rr * kk, b0)
        x1, y1 = ept(cx, cy, rr, rr * kk, b1)
        return (f'<path d="M{x0:.1f},{y0:.1f}A{rr},{rr * kk:.1f} 0 0 1 {x1:.1f},{y1:.1f}L{x1:.1f},{y1 + dep:.1f}'
                f'A{rr},{rr * kk:.1f} 0 0 0 {x0:.1f},{y0 + dep:.1f}Z" fill="{col}"/>')
    c.add(f'<ellipse cx="{cx}" cy="{cy + dep + 14}" rx="{R + 10}" ry="{R * kk + 8}" fill="#000" opacity=".35" filter="url(#lsh)"/>')
    c.d('<filter id="lsh" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="9"/></filter>')
    for i, (n, p, a0, a1, col) in enumerate(slices):
        g = ""
        for lo, hi in [(-90, 0), (180, 270)]:
            seg = inter(a0, a1, lo, hi)
            if seg:
                g += wall(r, seg[0], seg[1], mix(col, "#000000", .62))
        seg = inter(a0, a1, 0, 180)
        if seg:
            g += wall(R, seg[0], seg[1], mix(col, "#000000", .38))
        x0, y0 = ept(cx, cy, R, R * kk, a0)
        x1, y1 = ept(cx, cy, R, R * kk, a1)
        xi1, yi1 = ept(cx, cy, r, r * kk, a1)
        xi0, yi0 = ept(cx, cy, r, r * kk, a0)
        lg = 1 if a1 - a0 > 180 else 0
        g += (f'<path d="M{x0:.1f},{y0:.1f}A{R},{R * kk:.1f} 0 {lg} 1 {x1:.1f},{y1:.1f}L{xi1:.1f},{yi1:.1f}'
              f'A{r},{r * kk:.1f} 0 {lg} 0 {xi0:.1f},{yi0:.1f}Z" fill="{col}" stroke="{BG}" stroke-width="1.5" stroke-linejoin="round"/>')
        inner = f'<g class="lift">{g}</g>' if i == 0 else g
        c.add(f'<g class="drop" style="animation-delay:{i * .18:.2f}s">{inner}</g>')
    # legend
    ly = 138
    for i, (n, p, a0, a1, col) in enumerate(slices):
        y = ly + i * 40
        c.add(f'<g class="up" style="animation-delay:{.4 + i * .1:.2f}s"><circle cx="388" cy="{y - 6}" r="6" fill="{col}"/>'
              + c.text(404, y, n, "b7" if i == 0 else "b5", 18, TEXT) + c.text(HW - 28, y, f"{p:.1f}%", "m4", 15, MUTED, "end") + "</g>")
    if D["sample"]:
        c.add(sample_tag(c, HW - 24, H - 24))
    c.css(".lift{transform-box:fill-box}")
    c.anim("@keyframes drop{0%{opacity:0;transform:translateY(-90px)}9%{opacity:1;transform:translateY(7px)}12%,86%{opacity:1;transform:none}96%{opacity:0;transform:translateY(-30px)}100%{opacity:0;transform:translateY(-90px)}}"
           "@keyframes lift{0%,30%{transform:none}45%,60%{transform:translateY(-14px)}75%,100%{transform:none}}"
           "@keyframes up{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}")
    c.css(".drop{animation:drop 9s cubic-bezier(.3,.7,.3,1) infinite both}.lift{animation:lift 9s ease-in-out infinite}.up{animation:up .8s ease-out both}")
    return c


# ----------------------------------------------------------------------------- 5 streak
def card_streak(D):
    H = 330
    c = Card("streak", W, H, "Contribution streaks")
    cur, cur_r, best, best_r = streaks(D["days"])
    total = sum(v for _, v in D["days"]) if not D["sample"] else sum(v for _, v in D["days"][-365:])
    first = D["days"][0][0] if not D["sample"] else D["days"][-365][0]
    c.add(c.text(40, 54, "Contribution Streak", "b8", 28, TEXT))
    cols = [213, 640, 1067]
    c.add(f'<line x1="426.5" y1="96" x2="426.5" y2="{H - 40}" stroke="{BORDER}"/><line x1="853.5" y1="96" x2="853.5" y2="{H - 40}" stroke="{BORDER}"/>')
    rng = lambda r: (f"{r[0].strftime('%b')} {r[0].day} - {dfmt(r[1])}" if r else "no active streak")
    # total
    c.add(f'<g class="up">' + c.text(cols[0], 196, fmt_n(total), "b8", 64, TANG, "middle")
          + c.text(cols[0], 246, "Total Contributions", "b7", 20, TEXT, "middle")
          + c.text(cols[0], 272, f"{dfmt(first)} - Present", "m4", 13, MUTED, "middle") + "</g>")
    # current (ring + flame)
    rcx, rcy, rr = cols[1], 176, 72
    frac = min(1.0, cur / best) if best else 0
    c.d(f'<linearGradient id="rg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{BUTTER}"/><stop offset="1" stop-color="{TANG}"/></linearGradient>')
    c.add(f'<circle cx="{rcx}" cy="{rcy}" r="{rr}" fill="none" stroke="{BORDER}" stroke-width="9"/>'
          f'<circle class="ringp" cx="{rcx}" cy="{rcy}" r="{rr}" fill="none" stroke="url(#rg)" stroke-width="9" stroke-linecap="round" pathLength="100" '
          f'stroke-dasharray="{frac * 100:.1f} 100" transform="rotate(-90 {rcx} {rcy})"/>')
    c.add(f'<g transform="translate({rcx} {rcy - rr + 2})"><rect x="-30" y="-34" width="60" height="50" fill="{BG}"/><g class="flame">'
          f'<path d="M0,-28C6,-16 18,-10 18,4C18,16 10,24 0,24C-10,24 -18,16 -18,4C-18,-4 -13,-9 -9,-15C-7,-7 -3,-5 0,-28Z" fill="{TANG}"/>'
          f'<path d="M0,-8C4,-2 10,0 10,8C10,15 5,20 0,20C-5,20 -10,15 -10,8C-10,3 -6,0 0,-8Z" fill="{BUTTER}"/></g></g>')
    c.add(c.text(rcx, rcy + 20, str(cur), "b8", 56, TEXT, "middle"))
    c.add(c.text(rcx, 276, "Current Streak", "b7", 20, TEXT, "middle") + c.text(rcx, 300, rng(cur_r), "m4", 13, MUTED, "middle"))
    # longest
    c.add(f'<g class="up" style="animation-delay:.2s">' + c.text(cols[2], 196, str(best), "b8", 64, SAGE, "middle")
          + c.text(cols[2], 246, "Longest Streak", "b7", 20, TEXT, "middle")
          + c.text(cols[2], 272, rng(best_r), "m4", 13, MUTED, "middle") + "</g>")
    if D["sample"]:
        c.add(sample_tag(c, W - 24, H - 18))
    c.css(".flame{transform-box:fill-box;transform-origin:50% 100%}")
    c.anim(f"@keyframes ringg{{from{{stroke-dasharray:0 100}}to{{stroke-dasharray:{frac * 100:.1f} 100}}}}"
           "@keyframes fl{0%,100%{transform:scale(1,1) skewX(0)}30%{transform:scale(.94,1.1) skewX(3deg)}60%{transform:scale(1.04,.96) skewX(-3deg)}}"
           "@keyframes up{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}")
    c.css(".ringp{animation:ringg 1.8s ease-out both}.flame{animation:fl 1.4s ease-in-out infinite}.up{animation:up .9s ease-out both}")
    return c


# ----------------------------------------------------------------------------- 6 contribution tetris
def card_tetris(D):
    cols = grid53(D["days"])
    H = 388
    c = Card("tetris", W, H, "Contribution Tetris: the contribution grid dropping in like Tetris blocks")
    x0, y0, pitch, cs = 82, 140, 22, 18
    flat = [(ci, ri, cell) for ci, col in enumerate(cols) for ri, cell in enumerate(col) if cell]
    mx = max(cell[1] for _, _, cell in flat) or 1
    total = sum(cell[1] for _, _, cell in flat)
    c.add(c.text(40, 54, "Contribution Tetris", "b8", 30, TEXT)
          + c.text(W - 40, 52, f"{fmt_n(total)} contributions in the last year", "m4", 13, MUTED, "end"))
    P = lambda t: t / 16 * 100
    kfs = []
    for ci in range(53):
        ts = .4 + ci * .12
        tl, tb, tb2 = ts + .5, ts + .68, ts + .78
        tc = 11.2 + ci * .03
        kfs.append(f"@keyframes cl{ci}{{0%{{opacity:0;transform:translateY(-120px)}}{P(ts):.2f}%{{opacity:0;transform:translateY(-120px);animation-timing-function:cubic-bezier(.5,0,1,.7)}}"
                   f"{P(tl):.2f}%{{opacity:1;transform:translateY(5px);animation-timing-function:ease-out}}{P(tb):.2f}%{{opacity:1;transform:translateY(-4px);animation-timing-function:ease-in}}"
                   f"{P(tb2):.2f}%{{opacity:1;transform:translateY(0) scale(1)}}{P(tc):.2f}%{{opacity:1;transform:translateY(0) scale(1)}}"
                   f"{P(tc + .25):.2f}%{{opacity:1;transform:scale(1.35)}}{P(tc + .55):.2f}%{{opacity:0;transform:scale(0)}}100%{{opacity:0;transform:scale(0)}}}}")
    c.anim("".join(kfs))
    rects = []
    best = max(flat, key=lambda t: t[2][1])
    for ci, ri, (d, v) in flat:
        rects.append(f'<rect class="cell" x="{x0 + ci * pitch}" y="{y0 + ri * pitch}" width="{cs}" height="{cs}" rx="3.5" fill="{HEAT[level(v, mx)]}" '
                     f'style="animation:cl{ci} 16s linear infinite both;animation-delay:{ri * .035:.3f}s"/>')
    # crane
    gx0, gx1 = x0 - 12, x0 + 52 * pitch + cs + 12
    c.add(f'<rect x="30" y="70" width="6" height="232" rx="2" fill="#2E3238"/><rect x="{W - 36}" y="70" width="6" height="232" rx="2" fill="#2E3238"/>'
          f'<rect x="30" y="68" width="{W - 60}" height="9" rx="3" fill="#3A3E45"/><rect x="30" y="68" width="{W - 60}" height="2" rx="1" fill="#555A63"/>')
    tx = x0 + cs / 2
    c.add(f'<g class="trol"><rect x="{tx - 20}" y="77" width="40" height="15" rx="3" fill="{BUTTER}"/>'
          f'<circle cx="{tx - 11}" cy="92" r="3" fill="#8A6A10"/><circle cx="{tx + 11}" cy="92" r="3" fill="#8A6A10"/>'
          f'<line x1="{tx}" y1="92" x2="{tx}" y2="110" stroke="#9AA0A8" stroke-width="2"/>'
          f'<g class="claw"><path d="M{tx - 10},108 L{tx - 10},122 L{tx - 5},127 M{tx + 10},108 L{tx + 10},122 L{tx + 5},127" stroke="#C9CDD3" stroke-width="3" fill="none" stroke-linecap="round"/>'
          f'<rect x="{tx - 8}" y="112" width="16" height="14" rx="2.5" fill="{TANG}"/></g></g>')
    c.add(f'<g id="cells">{"".join(rects)}</g>')
    # light sweep via mask
    c.d(f'<mask id="msk" style="mask-type:alpha"><use xlink:href="#cells"/></mask>'
        '<linearGradient id="lsg" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.add(f'<g mask="url(#msk)"><rect class="lsw" x="{x0 - 220}" y="{y0 - 6}" width="200" height="{7 * pitch + 8}" fill="url(#lsg)" transform="skewX(-12)"/></g>')
    # today + busiest
    tci, tri, _ = flat[-1]
    c.add('<g class="tip">')
    c.add(f'<rect class="today" x="{x0 + tci * pitch - 2}" y="{y0 + tri * pitch - 2}" width="{cs + 4}" height="{cs + 4}" rx="5" fill="none" stroke="{TANG}" stroke-width="2"/>')
    bci, bri, (bd, bv) = best
    bx, by = x0 + bci * pitch + cs / 2, y0 + bri * pitch + cs
    c.add(f'<rect x="{x0 + bci * pitch - 1.5}" y="{y0 + bri * pitch - 1.5}" width="{cs + 3}" height="{cs + 3}" rx="4.5" fill="none" stroke="{BUTTER}" stroke-width="1.5"/>')
    c.add('</g>')
    tt = f"{bd.strftime('%b')} {bd.day} · {bv} contributions"
    tw_ = c.tw("m4", tt, 12) + 24
    tbx = max(90, min(bx - tw_ / 2, W - 40 - tw_))
    c.add(f'<g class="tip"><line x1="{bx}" y1="{by + 2}" x2="{bx}" y2="326" stroke="{BUTTER}" stroke-opacity=".5" stroke-dasharray="2 3"/>'
          f'<rect x="{f1(tbx)}" y="326" width="{f1(tw_)}" height="26" rx="8" fill="#1C1E22" stroke="{BUTTER}" stroke-opacity=".6"/>'
          + c.text(tbx + tw_ / 2, 343.5, tt, "m4", 12, BUTTER, "middle") + "</g>")
    # labels
    prev = None
    for ci, col in enumerate(cols):
        d = col[0][0]
        if d.month != prev and (ci == 0 or d.day <= 7 or prev is None or d.month != prev):
            if ci <= 50:
                c.add(c.text(x0 + ci * pitch, 312, d.strftime("%b"), "m4", 11, MUTED))
        prev = d.month
    for ri, nm in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        c.add(c.text(x0 - 8, y0 + ri * pitch + 13, nm, "m4", 11, MUTED, "end"))
    # legend
    lx = W - 40
    legend = c.text(lx, 372, "More", "m4", 11, MUTED, "end")
    lx -= c.tw("m4", "More", 11) + 8
    for k in range(5, -1, -1):
        lx -= 15
        legend += f'<rect x="{lx}" y="361" width="12" height="12" rx="3" fill="{HEAT[k]}"/>'
    legend += c.text(lx - 8, 372, "Less", "m4", 11, MUTED, "end")
    c.add(legend)
    if D["sample"]:
        c.add(sample_tag(c, 40, 372, "start"))
    c.css(".cell{transform-box:fill-box;transform-origin:center}.tip{opacity:1}")
    c.anim(f"@keyframes trl{{0%{{transform:translateX(0)}}{P(.4):.2f}%{{transform:translateX(0)}}{P(.4 + 52 * .12):.2f}%{{transform:translateX({52 * pitch}px)}}"
           f"{P(7.9):.2f}%{{transform:translateX({52 * pitch}px)}}{P(9.8):.2f}%{{transform:translateX(0)}}100%{{transform:translateX(0)}}}}"
           "@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(3px)}}"
           f"@keyframes lsw{{0%,{P(8.2):.2f}%{{transform:skewX(-12deg) translateX(0)}}{P(11):.2f}%,100%{{transform:skewX(-12deg) translateX({52 * pitch + 440}px)}}}}"
           "@keyframes tp{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.35);opacity:.45}}"
           f"@keyframes tip{{0%,{P(7.6):.2f}%{{opacity:0}}{P(8.2):.2f}%,{P(11):.2f}%{{opacity:1}}{P(11.4):.2f}%,100%{{opacity:0}}}}")
    c.css(".trol{animation:trl 16s linear infinite}.claw{animation:bob .24s ease-in-out infinite}.lsw{animation:lsw 16s linear infinite}"
          ".today{transform-box:fill-box;transform-origin:center;animation:tp 1.6s ease-in-out infinite}.tip{animation:tip 16s linear infinite}")
    return c


# ----------------------------------------------------------------------------- 7 activity ribbon
def card_activity(D):
    H = 440
    c = Card("activity", W, H, "Contribution activity over the last 60 days as a 3D ribbon")
    last = [(d, v) for d, v in D["days"]][-60:]
    vals = [v for _, v in last]
    mx = max(vals) or 1
    X0, X1, floor, dxd, dyd, HM = 90, 1150, 360, 26, -14, 200
    xs = [X0 + i * (X1 - X0) / 59 for i in range(60)]
    hs = [8 + v / mx * HM for v in vals]
    P = [(xs[i], floor - hs[i]) for i in range(60)]
    c.add(c.text(40, 54, "Contribution Activity", "b8", 30, TEXT)
          + c.text(W - 40, 52, f"last 60 days · {sum(vals)} contributions", "m4", 13, MUTED, "end"))
    c.d(f'<linearGradient id="face" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{TANG}"/><stop offset=".55" stop-color="#7A3F1B"/><stop offset="1" stop-color="#1C1E22"/></linearGradient>'
        '<filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="4"/></filter>')
    grid = []
    for k in range(7):
        t = k / 6
        grid.append(f'<line x1="{X0 + dxd * t:.1f}" y1="{floor + dyd * t:.1f}" x2="{X1 + dxd * t:.1f}" y2="{floor + dyd * t:.1f}" stroke="#2A2D33"/>')
    for i in range(0, 60, 6):
        grid.append(f'<line x1="{xs[i]:.1f}" y1="{floor}" x2="{xs[i] + dxd:.1f}" y2="{floor + dyd}" stroke="#2A2D33"/>')
    c.add("".join(grid))
    roofs = []
    for i in range(59):
        r = (hs[i] + hs[i + 1]) / 2 / (HM + 8)
        col = mix(BUTTER, TANG, min(1, r * 1.15))
        q = [P[i], P[i + 1], (P[i + 1][0] + dxd, P[i + 1][1] + dyd), (P[i][0] + dxd, P[i][1] + dyd)]
        roofs.append(f'<polygon points="{poly(q)}" fill="{col}" stroke="{col}" stroke-width=".6"/>')
    front = poly(P + [(xs[-1], floor), (xs[0], floor)])
    side = poly([P[-1], (P[-1][0] + dxd, P[-1][1] + dyd), (xs[-1] + dxd, floor + dyd), (xs[-1], floor)])
    ridge = poly(P)
    c.add(f'<g class="rise">{"".join(roofs)}<polygon points="{side}" fill="#7A3F1B"/><polygon points="{front}" fill="url(#face)"/>'
          f'<polyline points="{ridge}" fill="none" stroke="{BUTTER}" stroke-width="2" stroke-linejoin="round"/></g>')
    pk = vals.index(mx)
    pd = last[pk][0]
    pxp, pyp = P[pk][0] + dxd / 2, P[pk][1] + dyd / 2
    tag = f"peak · {mx} on {pd.strftime('%b')} {pd.day}"
    tw_ = c.tw("m4", tag, 13) + 26
    tgx = max(60, min(pxp - tw_ / 2, W - 40 - tw_))
    tgy = max(70, pyp - 56)
    c.add(f'<g class="tagg"><line x1="{pxp:.1f}" y1="{pyp - 4:.1f}" x2="{pxp:.1f}" y2="{tgy + 28:.1f}" stroke="{BUTTER}" stroke-opacity=".6" stroke-dasharray="2 3"/>'
          f'<rect x="{tgx:.1f}" y="{tgy:.1f}" width="{tw_:.1f}" height="28" rx="9" fill="#1C1E22" stroke="{BUTTER}" stroke-opacity=".7"/>'
          + c.text(tgx + tw_ / 2, tgy + 18.5, tag, "m4", 13, BUTTER, "middle") + "</g>")
    # riding dot
    pathd = "M" + " L".join(f"{x + dxd / 2:.1f},{y + dyd / 2:.1f}" for x, y in P)

    def dot(anim, sfx):
        if anim:
            return (f'<g><circle r="9" fill="{BUTTER}" opacity=".5" filter="url(#glow)"/><circle r="5.5" fill="#FFF3C4" stroke="{BUTTER}" stroke-width="2"/>'
                    f'<animateMotion dur="9s" repeatCount="indefinite" path="{pathd}" calcMode="linear"/></g>')
        return f'<circle cx="{pxp:.1f}" cy="{pyp:.1f}" r="5.5" fill="#FFF3C4" stroke="{BUTTER}" stroke-width="2"/>'
    c.add(c.motion(dot))
    for i in (0, 20, 40, 59):
        d = last[i][0]
        c.add(c.text(xs[i], floor + 30, f"{d.strftime('%b')} {d.day}", "m4", 11, MUTED, "middle"))
    if D["sample"]:
        c.add(sample_tag(c, W - 24, H - 18))
    c.css(f".rise{{transform-origin:0px {floor}px}}")
    c.anim("@keyframes rise{0%{transform:scaleY(0)}18%{transform:scaleY(1)}92%{transform:scaleY(1)}100%{transform:scaleY(0)}}"
           "@keyframes tg{0%,16%{opacity:0}22%,92%{opacity:1}100%{opacity:0}}")
    c.css(".rise{animation:rise 12s cubic-bezier(.2,.8,.2,1) infinite}.tagg{animation:tg 12s linear infinite}")
    return c


# ----------------------------------------------------------------------------- 8 trophy cabinet
METAL = {"gold": ("#FFF0B0", "#F2C14E", "#B9801A", "#6E4A0A"), "silver": ("#FFFFFF", "#D3D8DE", "#9AA3AD", "#555D66"),
         "bronze": ("#F8C79A", "#D98B4A", "#A8582A", "#5C2E12")}


def card_trophies(D):
    H = 450
    c = Card("trophies", W, H, "Trophy cabinet with seven ranked 3D trophies")
    yrs = (today() - D["created"]).days / 365.25
    spec = [("COMMITS", D["commits"], (100, 500, 1500)), ("STARS", D["stars"], (5, 25, 100)), ("PULL REQUESTS", D["prs"], (10, 50, 150)),
            ("REPOS", D["repos"], (10, 30, 60)), ("FOLLOWERS", D["followers"], (5, 25, 100)), ("ISSUES", D["issues"], (10, 40, 120)),
            ("YEARS", int(yrs), (1, 3, 5))]
    tiers = ["bronze", "silver", "gold"]
    ranked = []
    for name, v, th in spec:
        idx = max(0, sum(1 for t in th if v >= t) - 1)
        nxt = th[idx + 1] if idx < 2 else None
        base = th[idx] if v >= th[0] else 0
        frac = 1.0 if nxt is None else max(0.04, min(1.0, (v - base) / (nxt - base)))
        ranked.append((name, v, tiers[idx], nxt, frac))
    c.add(c.text(40, 54, "Trophy Cabinet", "b8", 30, TEXT) + c.text(W - 40, 52, "ranked automatically from live stats", "m4", 13, MUTED, "end"))
    c.d('<linearGradient id="spot" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF3C4" stop-opacity=".30"/><stop offset="1" stop-color="#FFF3C4" stop-opacity="0"/></linearGradient>')

    def build(anim, sfx):
        defs = ""
        for t, (c0, c1, c2, c3) in METAL.items():
            anm = ""
            if anim:
                anm = ('<animate attributeName="x1" values="0;1" dur="6s" repeatCount="indefinite"/>'
                       '<animate attributeName="x2" values="1;2" dur="6s" repeatCount="indefinite"/>')
            defs += (f'<linearGradient id="m{t}{sfx}" x1="0" y1="0" x2="1" y2="0" spreadMethod="repeat">{anm}'
                     f'<stop offset="0" stop-color="{c3}"/><stop offset=".22" stop-color="{c2}"/><stop offset=".42" stop-color="{c0}"/>'
                     f'<stop offset=".6" stop-color="{c1}"/><stop offset="1" stop-color="{c3}"/></linearGradient>')
        out = f"<defs>{defs}</defs>"
        for i, (name, v, tier, nxt, frac) in enumerate(ranked):
            x = 100 + i * 180
            g = f"url(#m{tier}{sfx})"
            c0, c1, c2, c3 = METAL[tier]
            out += f'<g transform="translate({x} 190)">'
            out += f'<polygon class="cone" points="-8,-104 8,-104 74,100 -74,100" fill="url(#spot)" style="animation-delay:{i * .4}s"/>'
            out += (f'<ellipse cx="4" cy="102" rx="66" ry="9" fill="#000" opacity=".45"/>'
                    f'<polygon points="-46,52 46,52 60,42 -32,42" fill="#3A3E45"/><polygon points="46,52 60,42 60,90 46,100" fill="#1C1E22"/>'
                    f'<rect x="-46" y="52" width="92" height="48" fill="#2A2D33"/><rect x="-46" y="52" width="92" height="2" fill="#4A4F57"/>')
            out += c.text(0, 83, tier.upper(), "b8", 16, c1, "middle", 'letter-spacing="2"')
            out += f'<g class="flt" style="animation-delay:{i * .35}s">'
            out += (f'<ellipse cx="0" cy="48" rx="30" ry="5" fill="{c3}"/><rect x="-26" y="38" width="52" height="11" rx="3" fill="{g}"/>'
                    f'<rect x="-6.5" y="6" width="13" height="34" fill="{g}"/><ellipse cx="0" cy="6" rx="12" ry="3.5" fill="{g}"/>'
                    f'<path d="M-38,-70C-62,-70 -62,-34 -30,-28" fill="none" stroke="{g}" stroke-width="7" stroke-linecap="round"/>'
                    f'<path d="M38,-70C62,-70 62,-34 30,-28" fill="none" stroke="{g}" stroke-width="7" stroke-linecap="round"/>'
                    f'<path d="M-38,-72H38C38,-30 20,-6 0,2C-20,-6 -38,-30 -38,-72Z" fill="{g}"/>'
                    f'<ellipse cx="0" cy="-72" rx="38" ry="7" fill="{c3}"/><ellipse cx="0" cy="-72" rx="34" ry="5" fill="{c2}"/>'
                    f'<path transform="translate(0 -38) scale(1.1)" d="M0,-10L3,-3.4 10,-2.6 4.8,2.2 6.2,9.2 0,5.6 -6.2,9.2 -4.8,2.2 -10,-2.6 -3,-3.4Z" fill="{c3}" opacity=".75"/>'
                    f'<path d="M-30,-66C-30,-40 -20,-20 -4,-8" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="3" stroke-linecap="round"/></g>')
            out += "</g>"
            out += c.text(x, 330, name, "m4", 12, MUTED, "middle", 'letter-spacing="1.5"')
            out += c.text(x, 372, fmt_n(v), "b8", 38, c1, "middle")
            out += f'<rect x="{x - 60}" y="386" width="120" height="6" rx="3" fill="#26292E"/>'
            out += f'<rect class="pb" x="{x - 60}" y="386" width="{120 * frac:.1f}" height="6" rx="3" fill="{c1}" style="animation-delay:{i * .12}s"/>'
            out += c.text(x, 412, "max tier reached" if nxt is None else f"next tier at {nxt}", "m4", 11, MUTED, "middle")
        return out
    c.add(c.motion(build))
    if D["sample"]:
        c.add(sample_tag(c, W - 24, H - 18))
    c.css(".pb{transform-box:fill-box;transform-origin:0 50%}")
    c.anim("@keyframes flt{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}"
           "@keyframes cone{0%,100%{opacity:.55}50%{opacity:1}}@keyframes pb{0%{transform:scaleX(0)}20%,100%{transform:scaleX(1)}}")
    c.css(".flt{animation:flt 4s ease-in-out infinite}.cone{animation:cone 4s ease-in-out infinite}.pb{animation:pb 8s ease-out infinite}")
    return c


# ----------------------------------------------------------------------------- 9 achievements
GLYPH = {
    "pull-shark": "M4 20C9 20 13 15 13 5C17 9 20 14 20 20Z",
    "starstruck": "M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5-5.9-3.2-5.9 3.2 1.2-6.5L2.5 9.4l6.6-.9z",
    "quickdraw": "M13 2L4 14h6l-1 8 9-12h-6z",
    "yolo": "M9.5 3h5l-1 12h-3zM12 17.5a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
    "galaxy-brain": "M8 5a3.5 3.5 0 0 0-3.5 3.5c-1.5.7-2 2.5-1 4-.5 2 .8 3.8 2.8 4 .7 1.6 2.4 2.5 3.7 1.9V6.2A3.4 3.4 0 0 0 8 5zM16 5a3.5 3.5 0 0 1 3.5 3.5c1.5.7 2 2.5 1 4 .5 2-.8 3.8-2.8 4-.7 1.6-2.4 2.5-3.7 1.9V6.2A3.4 3.4 0 0 1 16 5z",
    "pair-extraordinaire": "M9 6a5 5 0 1 0 0 10A5 5 0 0 0 9 6zM15 8a5 5 0 1 0 0 10 5 5 0 0 0 0-10z",
    "heart-on-your-sleeve": "M12 21s-8-5.2-8-11a4.6 4.6 0 0 1 8-3 4.6 4.6 0 0 1 8 3c0 5.8-8 11-8 11z",
    "public-sponsor": "M12 21s-8-5.2-8-11a4.6 4.6 0 0 1 8-3 4.6 4.6 0 0 1 8 3c0 5.8-8 11-8 11z",
    "arctic-code-vault-contributor": "M11 2h2v7.3l5.2-5.2 1.4 1.4L13.9 11H22v2h-8.1l5.7 5.5-1.4 1.4L13 14.7V22h-2v-7.3l-5.2 5.2-1.4-1.4L10.1 13H2v-2h8.1L4.4 5.5l1.4-1.4L11 9.3z",
    "open-sourcerer": "M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z",
    "developer-program-member": "M8.5 7L3 12l5.5 5 1.3-1.4L5.7 12l4.1-3.6zM15.5 7l-1.3 1.4 4.1 3.6-4.1 3.6 1.3 1.4L21 12z",
    "security-bug-bounty-hunter": "M12 6a4 4 0 0 0-4 4v5a4 4 0 0 0 8 0v-5a4 4 0 0 0-4-4zM9 3l2 3M15 3l-2 3",
}


def card_achievements(ach, sample):
    per = 8
    rows = (len(ach) + per - 1) // per
    H = 110 + rows * 200 + 20
    c = Card("achievements", W, H, "GitHub achievements as hexagon badges")
    c.add(c.text(40, 54, "GitHub Achievements", "b8", 30, TEXT) + c.text(W - 40, 52, f"{len(ach)} badges earned", "m4", 13, MUTED, "end"))
    accents = [TANG, BUTTER, SAGE, BLUSH]
    kf = []
    for i, (slug, name, tier) in enumerate(ach):
        r, k = divmod(i, per)
        inrow = min(per, len(ach) - r * per)
        spacing = 150
        x = W / 2 + (k - (inrow - 1) / 2) * spacing
        y = 170 + r * 200
        col = accents[i % 4]
        gid = f"hg{i}"
        c.d(f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{mix(col, "#FFFFFF", .25)}"/><stop offset="1" stop-color="{mix(col, "#000000", .25)}"/></linearGradient>')
        hexp = " ".join(f"{46 * math.cos(math.radians(-90 + 60 * j)):.1f},{46 * math.sin(math.radians(-90 + 60 * j)):.1f}" for j in range(6))
        hexi = " ".join(f"{39 * math.cos(math.radians(-90 + 60 * j)):.1f},{39 * math.sin(math.radians(-90 + 60 * j)):.1f}" for j in range(6))
        gl = GLYPH.get(slug, GLYPH["starstruck"])
        a = 25 + (i * 11) % 55
        kf.append(f"@keyframes fp{i}{{0%,{a}%{{transform:scaleX(1)}}{a + 3}%{{transform:scaleX(.03)}}{a + 6}%,100%{{transform:scaleX(1)}}}}")
        chip = ""
        if tier > 1:
            chip = (f'<g transform="translate(30 -38)"><rect x="-16" y="-11" width="32" height="22" rx="11" fill="{TEXT}" stroke="{BG}" stroke-width="2"/>'
                    + c.text(0, 5, f"x{tier}", "m4", 13, DARK, "middle") + "</g>")
        ev = ' fill-rule="evenodd"' if slug == "pair-extraordinaire" else ""
        stroke_extra = ' stroke="#1A1208" stroke-width="1.8" stroke-linecap="round" fill-opacity="1"' if slug == "security-bug-bounty-hunter" else ""
        c.add(f'<g transform="translate({x:.1f} {y})"><g class="hxs" style="animation-delay:{i * .12:.2f}s"><g class="hxf" style="animation-name:fp{i}">'
              f'<ellipse cx="0" cy="58" rx="34" ry="6" fill="#000" opacity=".4"/>'
              f'<polygon points="{hexp}" fill="url(#{gid})" stroke="{mix(col, "#000000", .35)}" stroke-width="2" stroke-linejoin="round"/>'
              f'<polygon points="{hexi}" fill="none" stroke="#1A1208" stroke-opacity=".35" stroke-width="1.5" stroke-linejoin="round"/>'
              f'<path transform="translate(-19 -19) scale(1.6)" d="{gl}" fill="#1A1208"{ev}{stroke_extra}/>{chip}</g></g>'
              + "".join(c.text(0, 82 + j * 18, ln, "b7", 15, TEXT, "middle") for j, ln in enumerate(wrap("b7", name, 15, 140)[:2])) + "</g>")
    if sample:
        c.add(sample_tag(c, W - 24, H - 18))
    c.css(".hxf{transform-box:fill-box;transform-origin:center;animation-duration:12s;animation-iteration-count:infinite;animation-timing-function:ease-in-out}"
          ".hxs{transform-box:fill-box;transform-origin:center}")
    c.anim("".join(kf) + "@keyframes hx{0%{transform:rotate(-200deg) scale(0);opacity:0}7%{transform:rotate(8deg) scale(1.1);opacity:1}10%,100%{transform:none;opacity:1}}")
    c.css(".hxs{animation:hx 12s ease-out infinite both}")
    return c


# ----------------------------------------------------------------------------- 10 competitive programming
def card_competitive():
    plats = CONFIG["platforms"]
    H = 340
    c = Card("competitive", W, H, "Competitive programming profiles")
    c.add(c.text(40, 54, "Competitive Programming", "b8", 30, TEXT) + c.text(W - 40, 52, "problems solved across platforms", "m4", 13, MUTED, "end"))
    cols = [TANG, BLUSH, SAGE, BUTTER]
    tw_, gap, x = 288, 24, 28
    for i, (nm, slug, handle, solved, target, sample, url) in enumerate(plats):
        col = cols[i % 4]
        cid = f"tc{i}"
        c.d(f'<clipPath id="{cid}"><rect x="0" y="0" width="{tw_}" height="212" rx="16"/></clipPath>')
        frac = min(1.0, solved / target)
        c.add(f'<g transform="translate({x + i * (tw_ + gap)} 96)"><g class="fl" style="animation-delay:{i * .5}s">'
              f'<rect width="{tw_}" height="212" rx="16" fill="{col}"/>'
              f'<g clip-path="url(#{cid})">{icon(slug, tw_ - 56, 124, 190, DARK).replace("<path ", "<path opacity=\".13\" ", 1)}'
              f'<rect class="shn2" x="-120" y="-20" width="70" height="260" fill="#fff" opacity=".35" transform="skewX(-20)" style="animation-delay:{i * .7}s"/></g>'
              + c.text(24, 46, nm, "b8", 26, DARK) + c.text(24, 70, "@" + handle, "m4", 13, mix(DARK, col, .25))
              + c.text(24, 142, str(solved), "b8", 66, DARK) + c.text(24, 168, "problems solved", "m4", 13, DARK)
              + f'<rect x="24" y="184" width="{tw_ - 48}" height="8" rx="4" fill="{DARK}" opacity=".18"/>'
              f'<rect class="pg" x="24" y="184" width="{(tw_ - 48) * frac:.1f}" height="8" rx="4" fill="{DARK}"/>'
              + c.text(tw_ - 24, 168, f"{int(frac * 100)}% of {target}", "m4", 12, DARK, "end")
              + (c.text(tw_ - 24, 70, "sample", "m4", 11, DARK, "end", 'opacity=".6"') if sample else "") + "</g></g>")
    c.css(".pg{transform-box:fill-box;transform-origin:0 50%}")
    c.anim("@keyframes fl{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}"
           "@keyframes shn2{0%,55%{transform:skewX(-20deg) translateX(0)}85%,100%{transform:skewX(-20deg) translateX(520px)}}"
           "@keyframes pg{0%{transform:scaleX(0)}20%,100%{transform:scaleX(1)}}")
    c.css(".fl{animation:fl 5s ease-in-out infinite}.shn2{animation:shn2 6s ease-in-out infinite}.pg{animation:pg 8s ease-out infinite}")
    return c


# ----------------------------------------------------------------------------- 11 projects
def card_project(i):
    name, title, desc, lang, lcol, tech = CONFIG["projects"][i]
    col = [TANG, BUTTER, SAGE, BLUSH][i % 4]
    H = 226
    c = Card(f"project{i + 1}", HW, H, f"Project {title}", frame=False, bg=col)
    c.d(f'<clipPath id="pc"><rect width="{HW}" height="{H}" rx="18"/></clipPath>')
    c.add(f'<g clip-path="url(#pc)"><rect class="shn3" x="-140" y="-20" width="80" height="280" fill="#fff" opacity=".3" transform="skewX(-20)" style="animation-delay:{i * .9}s"/></g>')
    c.add(f'<g transform="translate(28 30) scale(1.2)" fill="none" stroke="{DARK}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
          + "".join(f'<path d="{p}"/>' for p in STROKE_ICONS["book"]) + "</g>")
    c.add(c.text(60, 46, title, "b8", 26, DARK))
    c.add(f'<rect x="{HW - 28 - 64}" y="26" width="64" height="26" rx="13" fill="none" stroke="{DARK}" stroke-opacity=".55" stroke-width="1.5"/>'
          + c.text(HW - 28 - 32, 44, "Public", "m4", 13, DARK, "middle"))
    for j, ln in enumerate(wrap("b5", desc, 17, HW - 64)[:2]):
        c.add(c.text(30, 92 + j * 24, ln, "b5", 17, DARK))
    x = 30
    lw = c.tw("b7", lang, 14) + 40
    c.add(f'<rect x="{x}" y="150" width="{f1(lw)}" height="32" rx="16" fill="{DARK}"/><circle cx="{x + 18}" cy="166" r="6" fill="#{lcol}"/>'
          + c.text(x + 30, 171, lang, "b7", 14, TEXT))
    x += lw + 10
    for s in tech:
        lab = ICONS[s]["title"]
        w = c.tw("b7", lab, 13) + 50
        c.add(f'<rect x="{f1(x)}" y="150" width="{f1(w)}" height="32" rx="16" fill="{DARK}" fill-opacity=".14" stroke="{DARK}" stroke-opacity=".3"/>'
              + icon(s, x + 20, 166, 16, DARK) + c.text(x + 36, 171, lab, "b7", 13, DARK))
        x += w + 8
    c.add(c.text(30, 210, "github.com/" + USER + "/" + name, "m4", 11.5, DARK, extra='opacity=".6"'))
    c.anim("@keyframes shn3{0%,60%{transform:skewX(-20deg) translateX(0)}90%,100%{transform:skewX(-20deg) translateX(900px)}}")
    c.css(".shn3{animation:shn3 7s ease-in-out infinite}")
    return c


# ----------------------------------------------------------------------------- 12 buttons + footer
def card_button(i):
    label, kind, url = CONFIG["links"][i]
    c = Card(f"btn{i + 1}", 200, 88, f"Link: {label}", frame=False, bg="#14161A")
    acc = [TANG, BUTTER, SAGE, BLUSH][i % 4]
    c.add(f'<rect x=".5" y=".5" width="199" height="87" rx="16" fill="#14161A" stroke="{BORDER}"/>')
    if kind == "email":
        c.add(f'<g transform="translate(100 31)" fill="none" stroke="{BLUSH}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">'
              '<rect x="-14" y="-10" width="28" height="20" rx="3.5"/><path d="M-13,-8L0,3L13,-8"/></g>')
    elif kind == "web":
        c.add(f'<g transform="translate(100 31)" fill="none" stroke="{SAGE}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">'
              '<circle r="13"/><ellipse rx="5.5" ry="13"/><path d="M-13,0H13M-11,-6.5H11M-11,6.5H11"/></g>')
    elif kind == "call":
        c.add(f'<g transform="translate(100 31)" fill="none" stroke="{BUTTER}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">'
              '<rect x="-13" y="-11" width="26" height="23" rx="3.5"/><path d="M-13,-4H13M-6,-14V-8M6,-14V-8"/><path d="M-5,4L-1,7.5L6,1"/></g>')
    else:
        c.add(icon(kind, 100, 31, 28, TEXT if kind in ("vercel", "codechef") else fit_brand(ICONS[kind]["hex"])))
    size = min(19, 176 / c.tw("b7", label, 19) * 19)
    c.add(c.text(100, 66, label, "b7", size, TEXT, "middle"))
    c.d(f'<filter id="gl" x="-30%" y="-300%" width="160%" height="700%"><feGaussianBlur stdDeviation="3"/></filter>')
    c.add(f'<g class="ul"><rect x="60" y="76" width="80" height="3" rx="1.5" fill="{acc}" filter="url(#gl)"/><rect x="60" y="76" width="80" height="3" rx="1.5" fill="{acc}"/></g>')
    c.css(".ul{transform-origin:100px 77px}")
    c.anim("@keyframes ul{0%,100%{transform:scaleX(.45);opacity:.7}50%{transform:scaleX(1);opacity:1}}")
    c.css(".ul{animation:ul 2.6s ease-in-out infinite}")
    return c


def card_footer():
    msg = CONFIG["footer"]
    H = 110
    c = Card("footer", W, H, msg)
    fs = 24
    cw = c.tw("m4", "M", fs)
    L = cw * len(msg)
    pre = "$ echo "
    x = (W - L - cw * len(pre)) / 2
    c.add(c.text(x, 66, pre, "m4", fs, TANG))
    tx = x + cw * len(pre)
    n = len(msg)
    c.add(c.text(tx, 66, msg, "m4", fs, TEXT))
    c.add(f'<rect class="fcv" x="{f1(tx - 2)}" y="38" width="{f1(L + 8)}" height="40" fill="{BG}"/>'
          f'<g class="fcu"><rect class="blink" x="{f1(tx + 2)}" y="43" width="{f1(cw * .8)}" height="30" fill="{TANG}"/></g>')
    c.css(f".fcv{{transform-box:fill-box;transform-origin:100% 50%;transform:scaleX(0)}}.fcu{{transform:translateX({f1(L)}px)}}")
    c.anim(f"@keyframes fcv{{0%{{transform:scaleX(1);animation-timing-function:steps({n},end)}}42%{{transform:scaleX(0)}}88%{{transform:scaleX(0);animation-timing-function:steps(12,end)}}96%,100%{{transform:scaleX(1)}}}}"
           f"@keyframes fcu{{0%{{transform:translateX(0);animation-timing-function:steps({n},end)}}42%{{transform:translateX({f1(L)}px)}}88%{{transform:translateX({f1(L)}px);animation-timing-function:steps(12,end)}}96%,100%{{transform:translateX(0)}}}}"
           "@keyframes blink{50%{opacity:0}}")
    c.css(".fcv{animation:fcv 12s linear infinite}.fcu{animation:fcu 12s linear infinite}.blink{animation:blink 1s step-end infinite}")
    return c


# ----------------------------------------------------------------------------- main
def readme(names):
    u = USER
    img = lambda n, w, alt: f'<img src="profile/cards/{n}.svg" width="{w}" alt="{esc(alt)}"/>'
    L = ['<div align="center">', "", f'<p align="center">{img("header", "100%", "Profile header")}</p>',
         f'<p align="center"><img src="https://komarev.com/ghpvc/?username={u}&amp;label=Profile+views&amp;color=FF8A3D&amp;style=for-the-badge" alt="Profile views"/></p>', "",
         f'<p align="center">{img("about", "100%", "About me")}</p>', f'<p align="center">{img("tech", "100%", "Tech stack")}</p>',
         f'<p align="center">{img("stats", "49%", "GitHub stats")} {img("langs", "49%", "Most used languages")}</p>',
         f'<p align="center">{img("streak", "100%", "Contribution streak")}</p>', f'<p align="center">{img("tetris", "100%", "Contribution Tetris")}</p>',
         f'<p align="center">{img("activity", "100%", "Contribution activity")}</p>', f'<p align="center">{img("trophies", "100%", "Trophy cabinet")}</p>',
         f'<p align="center">{img("achievements", "100%", "GitHub achievements")}</p>']
    if CONFIG["platforms"]:
        L.append(f'<p align="center">{img("competitive", "100%", "Competitive programming")}</p>')
    pr = []
    for i, p in enumerate(CONFIG["projects"]):
        pr.append(f'<a href="https://github.com/{u}/{p[0]}">{img(f"project-{i + 1}", "49%", p[1])}</a>')
    L.append(f'<p align="center">{pr[0]} {pr[1]}<br/>{pr[2]} {pr[3]}</p>')
    bw = f"{min(19.0, 94 / len(CONFIG['links'])):.1f}%"
    bt = " ".join(f'<a href="{esc(l[2])}">{img(f"btn-{i + 1}", bw, l[0])}</a>' for i, l in enumerate(CONFIG["links"]))
    L.append(f'<p align="center">{bt}</p>')
    L.append(f'<p align="center">{img("footer", "100%", CONFIG["footer"])}</p>')
    L += ["", "</div>", ""]
    return "\n".join(L)


def main():
    import xml.etree.ElementTree as ET
    OUT.mkdir(parents=True, exist_ok=True)
    D = fetch_data()
    img, asample = get_avatar()
    b64 = photo_b64(img)
    ach, achs = scrape_achievements()
    cards = [("header", card_header(D, img, b64, asample)), ("about", card_about(D, b64)), ("tech", card_tech()),
             ("stats", card_stats(D)), ("langs", card_langs(D)), ("streak", card_streak(D)), ("tetris", card_tetris(D)),
             ("activity", card_activity(D)), ("trophies", card_trophies(D)), ("achievements", card_achievements(ach, achs))]
    if CONFIG["platforms"]:
        cards.append(("competitive", card_competitive()))
    cards += [(f"project-{i + 1}", card_project(i)) for i in range(len(CONFIG["projects"]))]
    cards += [(f"btn-{i + 1}", card_button(i)) for i in range(len(CONFIG["links"]))]
    cards.append(("footer", card_footer()))
    keep = {f"{n}.svg" for n, _ in cards}
    for f in OUT.glob("*.svg"):
        if f.name not in keep:
            f.unlink()
    for name, card in cards:
        svg = card.render()
        ET.fromstring(svg)  # well-formedness check (every & escaped)
        (OUT / f"{name}.svg").write_text(svg, encoding="utf8")
        print(f"{name:14s} {len(svg) / 1024:7.1f} KB")
    (REPO / "README.md").write_text(readme([n for n, _ in cards]), encoding="utf8")


if __name__ == "__main__":
    main()
