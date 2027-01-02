"""Draws Aizat's profile as a walk down through a misty forest.

Real data only: tree heights come from GitHub (languages and contributions).
Run daily by .github/workflows/forest.yml; the SVGs land on the output branch.
"""
import base64, io, json, math, os, random, re, sys, urllib.request
import xml.etree.ElementTree as ET
from datetime import date
import resvg_py
from PIL import Image
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

USER, W, OUT = "aizatsaidi", 840, sys.argv[1] if len(sys.argv) > 1 else "dist"
NIGHT, PINE, MOSS, FERN, MIST, GLOW = "#07130e", "#0c2117", "#2b5a41", "#5f9a5c", "#dcebe2", "#e8f5a8"
rnd = random.Random(11)
U = rnd.uniform


def canvas(w):
    """Every scene is drawn twice: tall for phones, wide and low for computers."""
    global W
    W = w


# ---------- data ----------
def load():
    if os.path.exists("data.json"):
        return json.load(open("data.json"))
    q = """query($u:String!){user(login:$u){
      contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
      repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{
        languages(first:20){edges{size node{name}}}}}}}"""
    req = urllib.request.Request("https://api.github.com/graphql",
        json.dumps({"query": q, "variables": {"u": USER}}).encode(),
        {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    u = json.load(urllib.request.urlopen(req, timeout=30))["data"]["user"]
    langs = {}
    for r in u["repositories"]["nodes"]:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]]
    return {"langs": langs, "weeks": weeks, "total": cal["totalContributions"]}


# ---------- drawing kit ----------
FONT = {w: TTFont(f"national-park-latin-{w}-normal.woff2") for w in (500, 800)}


def text(x, y, s, size, fill=MIST, w=500, anchor="start", extra=""):
    """Text as outlines, so it looks the same on every device."""
    f = FONT[w]
    k, cmap, gs = size / f["head"].unitsPerEm, f.getBestCmap(), f.getGlyphSet()
    names = [cmap.get(ord(c), "space") for c in s]
    x -= {"start": 0, "middle": .5, "end": 1}[anchor] * sum(gs[n].width for n in names) * k
    pen = SVGPathPen(gs, lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for n in names:
        gs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += gs[n].width * k
    return f'<path fill="{fill}" d="{pen.getCommands()}" {extra}/>'


def poly(pts):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z"


def pine(x, y, h, r=.36, n=None):
    """A distant conifer: one jagged silhouette."""
    n, w, side = n or max(5, min(9, int(h / 8))), h * r / 2, {}
    for s in (-1, 1):
        side[s] = []
        for i in range(1, n + 1):
            t = i / n
            o, yy = w * t ** .9 * U(.7, 1.15), y - h + h * .94 * t
            side[s] += [(x + s * o, yy), (x + s * o * .42, yy - h * .012)]
        side[s] += [(x + s * w * .1, y - h * .05), (x + s * w * .1, y + 6)]
    return poly([(x, y - h)] + side[1] + side[-1][::-1])


def spruce(x, y, h, r=.44):
    """A close conifer: ragged boughs with gaps of light between them."""
    d, n = poly([(x - .5, y - h), (x + .5, y - h), (x + h * .013, y), (x - h * .013, y)]), int(20 + h / 22)
    for i in range(n):
        t = ((i + .4) / n) ** 1.12
        for s in (-1, 1):
            o, y0 = h * r / 2 * t ** .78 * U(.55, 1.15), y - h * (1 - .93 * t) + U(-.012, .012) * h
            top = lambda q: y0 + o * (.42 * q - .3 * q * q)
            pts = [(x, y0 - h * .018)] + [(x + s * o * q, top(q)) for q in (.35, .7, 1)]
            m = 4 + int(o / 11)
            for k in range(m, 0, -1):
                q = k / (m + .6)
                pts += [(x + s * o * (q + .07), top(q) + h * .034 * (1.15 - q * .7) * U(.5, 1.5)), (x + s * o * (q - .02), top(q) + h * .008)]
            d += poly(pts + [(x, y0 + h * .03)])
    return d


def crown(x, y, r):
    """A round broadleaf tree."""
    d = ""
    for _ in range(9):
        a, q = U(0, 6.3), r * U(.32, .5)
        cx, cy = x + math.cos(a) * r * .55, y + math.sin(a) * r * .5
        d += f"M{cx - q:.1f} {cy:.1f}a{q:.1f} {q:.1f} 0 1 0 {2 * q:.1f} 0a{q:.1f} {q:.1f} 0 1 0 {-2 * q:.1f} 0"
    return d


def slope(f, h, step, bottom, fill, rows=1, drop=34, lo=-20, hi=None):
    """A hillside f(x) planted with rows of pines."""
    out, hi, step = "", hi or W + 20, step * (1.35 if W > 1000 else 1)
    for row in range(rows):
        off, pts, d, x = row * drop, [], "", lo + U(0, step)
        for px in range(lo, hi + 1, 20):
            pts.append((px, f(px) + off))
        while x < hi:
            d += pine(x, f(x) + off + 6, h * U(.6, 1.25) * (1 + row * .12))
            x += step * U(.55, 1.4)
        out += f'<path fill="{fill}" d="{poly(pts + [(hi, bottom), (lo, bottom)])}{d}"/>'
    return out


def grad(i, *stops, y1=0, y2=1, units="objectBoundingBox"):
    s = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
    return f'<linearGradient id="{i}" x1="0" x2="0" y1="{y1}" y2="{y2}" gradientUnits="{units}">{s}</linearGradient>'


def fog(y, n, ry, op, secs, dx=90, spread=18):
    e = "".join(f'<ellipse cx="{(i + .5) * (W + 200) / n - 100 + U(-50, 50):.0f}" cy="{y + U(-spread, spread):.0f}" '
                f'rx="{U(170, 290):.0f}" ry="{ry * U(.7, 1.2):.0f}"/>' for i in range(n))
    return f'<g fill="url(#fog)" opacity="{op}" class="drift" style="--d:{dx}px;animation-duration:{secs}s">{e}</g>'


def shade(h, y=0, color=NIGHT):
    """Darkens the top edge so one scene melts into the next."""
    return f'<linearGradient id="sd" x2="0" y2="1"><stop stop-color="{color}"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient><rect y="{y}" width="{W}" height="{h}" fill="url(#sd)"/>'


def fireflies(n, x0, x1, y0, y1):
    return "".join(f'<circle class="fly" cx="{U(x0, x1):.0f}" cy="{U(y0, y1):.0f}" r="{U(7, 13):.0f}" fill="url(#fly)" '
                   f'style="--x:{U(-40, 40):.0f}px;--y:{U(-40, 20):.0f}px;animation-delay:-{U(0, 9):.1f}s;'
                   f'animation-duration:{U(5, 10):.1f}s"/>' for _ in range(n))


BEAT = ".beat{transform-box:fill-box;transform-origin:50% 50%;animation:beat 2.8s ease-in-out infinite alternate}@keyframes beat{from{transform:scale(.75);opacity:.6}to{transform:scale(1.3)}}"
CSS = """
.drift{animation:drift 40s ease-in-out infinite alternate}@keyframes drift{from{transform:translateX(calc(var(--d)*-1))}to{transform:translateX(var(--d))}}
.fly{animation:fly 7s ease-in-out infinite alternate}@keyframes fly{0%{opacity:0}30%{opacity:1}55%{opacity:.25}80%{opacity:1}to{opacity:0;transform:translate(var(--x),var(--y))}}
.sway{transform-box:fill-box;transform-origin:50% 100%;animation:sway 7s ease-in-out infinite alternate}@keyframes sway{from{transform:rotate(-.7deg)}to{transform:rotate(.7deg)}}
"""


def scene(h, body, defs="", css="", label="", top=0):
    """One finished scene, shown from y=top down to y=h."""
    return {"w": W, "top": top, "h": h - top, "body": body, "defs": defs, "css": css, "label": label}


def bake(s, fogs, zoom=1.25):
    """Turns everything that stands still into flat images, so only the moving parts are redrawn."""
    ns = "http://www.w3.org/2000/svg"
    ET.register_namespace("", ns)
    root, defs, out, still = ET.fromstring(f'<svg xmlns="{ns}">{s["body"]}</svg>'), s["defs"], [], []
    parts = [ET.tostring(e, "unicode").replace(f' xmlns="{ns}"', "") for e in root]
    for p in parts:
        if re.match("<(linear|radial)Gradient", p):
            defs += p

    def flush():
        if not still:
            return
        png = resvg_py.svg_to_bytes(svg_string=f'<svg xmlns="{ns}" width="{s["w"]}" height="{s["h"]}" viewBox="0 {s["top"]} {s["w"]} {s["h"]}">'
                                               f'<defs>{fogs}{defs}</defs>{"".join(still)}</svg>', zoom=zoom, skip_system_fonts=True)
        im, buf = Image.open(io.BytesIO(bytes(png))).convert("RGBA"), io.BytesIO()
        box = im.getbbox()
        im.crop(box).save(buf, "WEBP", quality=84, method=6)
        x0, y0, x1, y1 = (v / zoom for v in box)
        out.append(f'<image x="{x0:.2f}" y="{y0 + s["top"]:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" preserveAspectRatio="none" '
                   f'href="data:image/webp;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')
        still.clear()

    for p in parts:
        if re.match("<(linear|radial)Gradient", p):
            continue
        if 'class="' in p.replace('class="ripple"', ""):
            flush()
            out.append(p)
        else:
            still.append(p)
    flush()
    return {**s, "defs": defs, "body": "".join(out)}


def save(name, *placed, w, clip="", over=""):
    """Joins scenes, given as (scene, x, y), into one picture."""
    fogs = ('<radialGradient id="fog"><stop stop-color="#e3f0e8" stop-opacity=".95"/><stop offset=".45" stop-color="#d3e5db" '
            'stop-opacity=".5"/><stop offset="1" stop-color="#c6dccf" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="fly"><stop stop-color="#fbffd6"/><stop offset=".22" stop-color="{GLOW}"/>'
            f'<stop offset=".3" stop-color="{GLOW}" stop-opacity=".35"/><stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></radialGradient>')
    if w > 1000:
        placed = [(bake(s, fogs), x, y) for s, x, y in placed]
    h = max(s["h"] + y for s, _, y in placed)
    css, label = "".join(s["css"] for s, _, _ in placed), ". ".join(s["label"] for s, _, _ in placed)
    defs, body = "", f'<rect width="{w}" height="{h}" fill="{NIGHT}"/>'
    for i, (s, x, y) in enumerate(placed):
        # scenes share names such as "bg", so each one gets its own prefix
        own = set(re.findall(r'id="(\w+)"', s["defs"] + s["body"]))
        fix = lambda t: re.sub(r'(id="|url\(#)(\w+)', lambda m: m[1] + (f"s{i}" if m[2] in own else "") + m[2], t)
        defs += fix(s["defs"])
        body += f'<svg x="{x}" y="{y}" width="{s["w"]}" height="{s["h"]}" viewBox="0 {s["top"]} {s["w"]} {s["h"]}">{fix(s["body"])}</svg>'
    body += "".join(f'<rect y="{y - 2}" width="{w}" height="4" fill="{NIGHT}"/>' for y in {y for _, _, y in placed if y}) + over
    os.makedirs(os.path.dirname(f"{OUT}/{name}"), exist_ok=True)
    with open(f"{OUT}/{name}.svg", "w") as fh:
        fh.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
                 f'preserveAspectRatio="xMidYMid slice" role="img" aria-label="{label}"><style>{CSS}{css}'
                 f'@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
                 f'<defs>{fogs}{defs}<clipPath id="k"><path d="{clip or f"M0 0H{w}V{h}H0Z"}"/></clipPath></defs><g clip-path="url(#k)">{body}</g></svg>')


# ---------- 1. the valley ----------
def letter_a(x, y, h, w):
    """The A in AIZAT is a pine tree."""
    n, L, R = 7, [], []
    for i in range(1, n + 1):
        t = i / n
        o, yy = w / 2 * (.16 + .84 * t), y - h + h * t
        for s, P in ((-1, L), (1, R)):
            P += [(x + s * o, yy), (x + s * o * .74, yy - h * .008)] if i < n else [(x + s * o, yy)]
    legs = [(x + w * .27, y), (x + w * .17, y - h * .2), (x - w * .17, y - h * .2), (x - w * .27, y)]
    hole = [(x, y - h * .62), (x - w * .1, y - h * .36), (x + w * .1, y - h * .36)]
    return poly([(x, y - h * 1.1)] + R + legs + L[::-1]) + poly(hole)


def valley(wide):
    H, base, cap, c = 620, 432, 250, W / 2
    name = letter_a(150, base, cap, 196) + letter_a(595, base, cap, 196)
    name += poly([(276, base - cap), (326, base - cap), (326, base), (276, base)])
    name += poly([(358, base - cap), (490, base - cap), (490, base - cap + 52), (414, base - 50), (492, base - 50),
                  (492, base), (354, base), (354, base - 48), (432, base - cap + 50), (358, base - cap + 50)])
    name += poly([(670, base - cap), (806, base - cap), (806, base - cap + 50), (763, base - cap + 50), (763, base),
                  (713, base), (713, base - cap + 50), (670, base - cap + 50)])
    far = lambda x: 200 + 46 * math.sin(x / 120 + 1) + 22 * math.sin(x / 47)
    mid = lambda x: 330 - 150 * abs((x - c + 20) / (c + 20)) ** 1.1 + 12 * math.sin(x / 31)
    left = lambda x: 372 + x * (.25 if wide else .42) + 10 * math.sin(x / 26)
    right = lambda x: 372 + (W - x) * (.27 if wide else .5) + 9 * math.sin(x / 23)
    reach = 560 if wide else 330
    defs = (grad("sky", (0, "#527f6e", 1), (.3, "#7fa696", 1), (.6, "#abc9bc", 1), (1, "#7fa796", 1))
            + grad("l1", (0, "#6a9785", 1), (.7, "#9dbfb1", 1))
            + grad("l2", (0, "#3f745d", 1), (.28, "#548872", 1), (.85, "#8db3a3", 1))
            + grad("l3", (0, "#1d4a33", 1), (.3, "#2f6449", 1), (.75, "#5d8f78", 1))
            + grad("nm", (0, "#ffffff", 1), (.6, "#f3f9f4", 1), (1, "#e6f2ea", .93), y1=170, y2=440, units="userSpaceOnUse")
            + grad("lf", (0, "#6aa35c", 1), (1, "#2f6a40", .9))
            + grad("fl", (0, "#123a28", 0), (.5, "#0f2c1e", .92), (1, NIGHT, 1), y1=455, y2=600, units="userSpaceOnUse")
            + '<radialGradient id="sun"><stop stop-color="#fbfff0" stop-opacity=".9"/><stop offset="1" stop-color="#e9f5e4" stop-opacity="0"/></radialGradient>')
    leaves = "".join(crown(x, left(x) + 30 + U(0, 26), U(15, 25)) for x in range(-5, 330 if wide else 210, 17))
    leaves += "".join(crown(x, right(x) + 36 + U(0, 26), U(13, 22)) for x in range(W - (330 if wide else 185), W + 10, 19))
    bird = ('<path d="M-30 3Q-12 -5 8 -3L20 -5Q27 -13 35 -7L52 -1Q40 3 30 2Q18 7 2 6L-30 9Z"/>'
            '<path class="wing" d="M-8 0Q-20 -26 -4 -44Q10 -30 14 -1Z"/>')
    birds = "".join(f'<g class="bird" style="animation-delay:-{dl}s"><g transform="translate(0 {y}) scale({s})">{bird}</g></g>'
                    for y, s, dl in ((52, .8, 9), (78, .58, 7.6), (36, .5, 6.9)))
    front = "".join(f'<path class="sway" style="animation-delay:-{i * 1.3:.1f}s" fill="{c}" d="{spruce(x, y, h)}"/>'
                    for i, (x, y, h, c) in enumerate(((-4, 640, 250, "#153725"), (62, 640, 180, "#1b432d"), (W - 40, 640, 330, "#153725"),
                                                      (W - 128, 640, 235, PINE), (22, 650, 300, PINE), (W + 8, 650, 260, PINE), (128, 650, 120, PINE), (W - 200, 650, 120, "#153725"),
                                                      *(((215, 650, 190, "#153725"), (W - 262, 650, 210, "#1b432d")) if wide else ()))))
    front = front.replace(' class="sway"', "") if wide else front
    body = (f'<rect width="{W}" height="{H}" fill="url(#sky)"/><ellipse cx="{c}" cy="215" rx="{c + 10}" ry="230" fill="url(#sun)"/>'
            + slope(far, 28, 10, 420, "url(#l1)", 2, 30) + fog(285, 5, 50, .6, 46)
            + slope(mid, 44, 13, 540, "url(#l2)", 3, 38) + fog(375, 5, 50, .4, 38, 70)
            + f'<g fill="{PINE}" opacity=".8">{birds}</g>'
            + f'<g transform="translate({c - 420})">' + text(54, 138, "Muhammad", 62, "#ffffff", 800)
            + f'<path fill="url(#nm)" d="{name}"/></g>'
            + slope(left, 66, 18, H, "url(#l3)", 3, 36, hi=reach) + slope(right, 62, 18, H, "url(#l3)", 3, 36, lo=W - reach - 10)
            + f'<path fill="url(#lf)" d="{leaves}"/>'
            + fog(462, 6, 46, .85, 33, 60) + fog(505, 5, 40, .6, 27, 110)
            + front + f'<rect y="440" width="{W}" height="180" fill="url(#fl)"/>'
            + (text(c, 538, "Computer science student at Universiti Utara Malaysia", 35, "#ffffff", 500, "middle") if wide else
               text(c, 540, "Computer science student at", 27, MIST, 500, "middle") + text(c, 577, "Universiti Utara Malaysia", 33, "#ffffff", 800, "middle"))
            + fireflies(12, 40, W - 40, 430, 560 if wide else 600)
            + f'<g class="part">{fog(330, 5, 190, 1, 40, 0, 60)}</g>')
    return scene(580 if wide else H, body, defs, """
.bird{animation:bird 34s linear infinite}@keyframes bird{from{transform:translate(-80px,40px)}to{transform:translate(940px,-50px)}}
.wing{transform-box:fill-box;transform-origin:50% 100%;animation:wing .55s ease-in-out infinite alternate}@keyframes wing{to{transform:scaleY(-.55)}}
.part{opacity:0;animation:part 5s ease-out}@keyframes part{from{opacity:1}30%{opacity:.9}to{opacity:0;transform:translateY(-60px)}}""".replace("940px", f"{W + 100}px"),
         "Muhammad Aizat, computer science student at Universiti Utara Malaysia", 40 if wide else 0)


# ---------- 2. the path ----------
def trunks(xs, w, base, fill):
    """Tall straight trunks with bare branches, standing at the same distance."""
    d = twigs = ""
    for x in xs:
        k, lean, foot = w * U(.7, 1.25), U(-16, 16), base + U(-8, 10)
        d += poly([(x + lean - k * .34, -4), (x + lean + k * .34, -4), (x + k * .46, foot - k), (x + k * .8, foot + 4), (x - k * .8, foot + 4), (x - k * .46, foot - k)])
        for _ in range(int(U(3, 8))):
            y, s = U(20, base * .72), rnd.choice((-1, 1))
            x0, L, q = x + lean * (1 - y / base), U(18, 46), min(k * .09, 2.6)
            x0, a = x0 + s * k * .3, U(-.1, .42)
            twigs += poly([(x0, y - q), (x0 + s * L * .5, y + L * a * .35 - q * .5), (x0 + s * L, y + L * a), (x0 + s * L * .5, y + L * a * .35 + q * .6), (x0, y + q)])
    return f'<path fill="{fill}" d="{d}"/><path fill="{fill}" d="{twigs}"/>'


def spread(n, lo, hi, gap=None):
    """Evenly scattered positions, leaving a clearing where the light falls."""
    xs = [lo + (i + U(.15, .85)) * (hi - lo) / n for i in range(n)]
    return [x for x in xs if not gap or abs(x - gap[0]) > gap[1]]


def path(wide):
    H, fx, fy, k = 700, 1120 if wide else 628, 566, W / 840
    defs = (grad("bg", (0, "#0d2a1e", 1), (.3, "#2c6049", 1), (.66, "#9fc4b4", 1), (.84, "#6f9f8b", 1), (1, NIGHT, 1))
            + grad("gr", (0, "#4d7f69", 1), (.35, "#1d4a34", 1), (1, NIGHT, 1)) + grad("sh", (0, NIGHT, .6), (1, NIGHT, 0)) + grad("ft", (0, NIGHT, 0), (1, NIGHT, 1)) + grad("gn", (0, "#12331f", 1), (.6, NIGHT, 1))
            + grad("wy", (0, "#eaf6e8", .95), (.3, "#a9cbb6", .55), (.85, "#5d8f78", 0))
            + f'<linearGradient id="lt"><stop stop-color="#08231a" stop-opacity=".9"/><stop offset=".5" stop-color="#0b2b1f" stop-opacity=".66"/><stop offset=".8" stop-color="#0b2b1f" stop-opacity="0"/></linearGradient>'
            '<radialGradient id="sun"><stop stop-color="#fbfff0" stop-opacity=".95"/><stop offset=".35" stop-color="#eaf6e6" stop-opacity=".55"/><stop offset="1" stop-color="#cfe6d8" stop-opacity="0"/></radialGradient>'
            '<linearGradient id="ray" x1="1" x2=".35" y2="1"><stop stop-color="#f4fbe6" stop-opacity=".55"/><stop offset="1" stop-color="#f4fbe6" stop-opacity="0"/></linearGradient>')
    ray = lambda i, a, w: f'<path class="ray" style="animation-delay:-{i * 2.7:.1f}s" fill="url(#ray)" d="M{fx + 132 + i * 9} -20L{fx + 132 + i * 9 + w * .3:.0f} -20L{fx + 132 - a + w} 640L{fx + 132 - a} 640Z"/>'
    top = 250 if wide else 0
    b = f'<rect width="{W}" height="{H}" fill="url(#bg)"/><ellipse cx="{fx + 10}" cy="400" rx="330" ry="300" fill="url(#sun)"/>'
    b += trunks(spread(int(30 * k), -10, W + 10), 9, 520, "#86b09e") + fog(430, 5, 110, .6, 52)
    b += trunks(spread(int(19 * k), -10, W + 10, (fx, 22)), 15, 540, "#5a8d77") + ray(0, 420, 70) + ray(1, 250, 46) + fog(500, 5, 70, .7, 41)
    far = [(x, 548 - 10 * math.sin(x / 110) + U(-2, 2)) for x in range(-10, W + 20, 14)]
    b += f'<path fill="url(#gr)" d="{poly(far + [(W + 10, H + 4), (-10, H + 4)])}"/>'
    b += f'<path fill="url(#wy)" d="M{fx - 13} 552C{fx - 16} 580 {fx - 2} 592 {fx - 26} 612C{fx - 58} 636 {fx - 128} 650 {fx - 168} 704L{fx + 20} 704C{fx + 26} 664 {fx + 62} 640 {fx + 44} 610C{fx + 32} 590 {fx + 14} 582 {fx + 14} 552Z"/>'
    b += trunks(spread(int(10 * k), -10, W + 10, (fx, 84)), 25, 578, "#2f624b") + ray(2, 330, 58) + ray(3, 150, 40)
    b += "".join(f'<path fill="#265640" d="{spruce(x, 590, h)}"/>' for x, h in ((fx - 128, 92), (fx + 114, 128), (fx - 173, 60), (fx - 298, 84)))
    b += fog(566, 6, 40, .75, 33, 60)
    # one small walker, for scale
    b += (f'<path fill="url(#sh)" d="M{fx - 7} {fy}L{fx + 7} {fy}L{fx - 18} {fy + 92}L{fx - 52} {fy + 92}Z"/>'
          f'<g transform="translate({fx} {fy}) scale(1.12)"><path fill="#0b1f16" d="M-3.6 -60C-3.6 -66 4.4 -66 4.4 -60C4.4 -57 3.4 -55 2.4 -54L2.6 -52C7 -51 8.4 -47 8.6 -42L9.4 -28C9.5 -26 7.4 -26 7.2 -28L6.2 -38L5.6 -27L6.6 -2C6.6 0 2.4 0 2.2 -2L.6 -23L-1.8 -12L-3.4 -1C-3.8 1 -7.8 .4 -7.4 -1.8L-5.4 -14L-5 -28L-6.4 -29C-9.6 -30 -10.4 -33 -10.2 -37L-9.8 -46C-9.6 -50 -6.6 -52 -2.4 -52L-2.2 -54C-3 -55 -3.6 -57 -3.6 -60Z"/></g>')
    near = [(x, 648 + 15 * math.sin(x / 95 + 2) + 34 * math.exp(-((x - fx + 62) / 92) ** 2) + U(-3, 3)) for x in range(-10, W + 20, 12)]
    blades = "".join(f"M{x:.0f} 690Q{x + U(-3, 3):.0f} {y + 6:.0f} {x + U(-13, 13):.0f} {y - U(6, 30):.0f}Q{x + 3:.0f} {y + 8:.0f} {x + 3:.0f} 690Z"
                     for x, y in ((px + U(-5, 5), py) for px, py in near for _ in range(3)))
    b += f'<path fill="url(#gn)" d="{poly(near + [(W + 10, H + 4), (-10, H + 4)])}{blades}"/>'
    b += trunks([14, W - 28], 62, 690, "#0a1d14") + f'<rect width="{W}" height="{H}" fill="url(#lt)"/>' + shade(110 if wide else 130, top)
    x, y = (96, 368) if wide else (56, 222)
    b += text(x, y, "I build technology", 66, "#ffffff") + text(x, y + 72, "around people.", 66, "#ffffff")
    for i, s in enumerate(("I'm from Kuala Terengganu. My field is human-centered", "computing. I explore AI, web and mobile, one small", "project at a time.") if wide else
                          ("I'm from Kuala Terengganu. My field", "is human-centered computing. I explore", "AI, web and mobile, one small", "project at a time.")):
        b += text(x + 3, y + 132 + i * (43 if wide else 38), s, 32 if wide else 28, "#d5e8dc")
    b += f'<rect y="{H - 74}" width="{W}" height="75" fill="url(#ft)"/>' + fireflies(6, fx - 248, fx + 172, 470, 640)
    return scene(H, b, defs, """
.ray{animation:ray 10s ease-in-out infinite alternate}@keyframes ray{from{opacity:.3}to{opacity:.85}}""",
         "I build technology around people. I'm from Kuala Terengganu. My field is human-centered computing. I explore AI, web and mobile, one small project at a time", top)


# ---------- 3. the grove ----------
def grove(langs, wide):
    H, base, full = (500, 356, W - 36) if wide else (750, 500, W)
    total = sum(langs.values()) or 1
    top = [kv for kv in sorted(langs.items(), key=lambda kv: -kv[1]) if kv[0] not in ("CMake", "Makefile", "Batchfile")][:6]
    hi = top[0][1] if top else 1
    defs = (grad("bg", (0, NIGHT, 1), (.12, "#12382a", 1), (.42, "#3f7560", 1), (.67, "#9cc0b1", 1), (1, "#5f8f7b", 1))
            + grad("b1", (0, "#3a6e57", 1), (.6, "#86b09e", 1)) + grad("b2", (0, "#2a5b45", 1), (.5, "#6f9f8b", 1))
            + grad("gr", (0, "#1b4a31", 1), (.45, "#0f2c1e", 1), (1, NIGHT, 1)))
    b = f'<rect width="{W}" height="{H}" fill="url(#bg)"/>'
    b += slope(lambda x: base - 170 + 40 * math.cos(x / 150), 70, 17, H, "url(#b1)", 3, 34) + fog(base - 70, 5, 70, .7, 41)
    b += text(full / 2, 62 if wide else 74, "Every tree here is a language", 40 if wide else 42, "#ffffff", 800, "middle")
    b += text(full / 2, 95 if wide else 110, "The taller it stands, the more of it lives in my public code", 23.5 if wide else 25, MIST, 500, "middle")
    b += slope(lambda x: base - 70 + 16 * math.sin(x / 70), 84, 24, H, "url(#b2)", 2, 30) + fog(base - 12, 5, 48, .8, 29, 60)
    floor = [(x, base - 6 + 7 * math.sin(x / 60) + U(-2, 2)) for x in range(-10, W + 20, 12)]
    b += f'<path fill="url(#gr)" d="{poly(floor + [(W + 10, H + 2), (-10, H + 2)])}"/>'
    order = [4, 2, 0, 1, 3, 5][:len(top)] if len(top) == 6 else range(len(top))
    tone = ["#0e2b1c", "#16402a", "#2f6b3c", "#1b4a33", "#43813f", "#245a3a"]
    for slot, i in enumerate(order):
        n, v = top[i]
        x, h = (slot + .5) * full / len(top), 84 + (146 if wide else 262) * math.sqrt(v / hi)
        b += f'<path class="sway" style="animation-delay:-{slot * 1.7:.1f}s" fill="{tone[i]}" d="{spruce(x, base + 6, h, .44 if h > 200 else .56)}"/>'
        b += text(x, base + 38, {"Jupyter Notebook": "Jupyter"}.get(n, n), 27 if len(n) < 9 else 22, "#ffffff", 800, "middle")
        p = 100 * v / total
        b += text(x, base + 65, f"{p:.0f}%" if p >= 1 else "<1%", 23, "#b9d6c5", 500, "middle")
    tools = [t for t in ("Flutter", "Java", "MATLAB", "Git", "VS Code", "Gradio") if t not in dict(top)][:5]
    for i, t in enumerate(tools):
        x, k = (i + .5) * full / len(tools), U(.85, 1.15)
        if wide:
            b += text(x - 22, 478, t, 22, "#dff0c4", 800)
            x, k = x - 44, k * .6
        b += (f'<g transform="translate({x:.0f} {480 if wide else 672}) scale({k:.2f})"><circle class="beat" style="animation-delay:-{i * .8:.1f}s" cy="-26" r="46" fill="url(#fly)" opacity=".5"/>'
              f'<path fill="#e4eccf" d="M-5 -24Q-3 -8 -8 2H8Q3 -8 5 -24Z"/><path fill="#9fd06f" d="M-27 -22C-24 -44 -10 -52 0 -52C10 -52 24 -44 27 -22Q0 -15 -27 -22Z"/>'
              f'<g fill="#effbd2"><circle cx="-12" cy="-33" r="3.4"/><circle cx="6" cy="-41" r="2.8"/><circle cx="14" cy="-29" r="3"/></g></g>')
        b += "" if wide else text(x, 706, t, 25, "#dff0c4", 800, "middle")
    # fallen needles drifting down
    b += "".join(f'<path class="leaf" fill="#8fbf6a" d="M{U(40, W - 40):.0f} {base - (236 if wide else 380)}q7 -5 14 0q-7 5 -14 0Z" style="animation-delay:-{U(0, 14):.1f}s;animation-duration:{U(11, 17):.1f}s"/>' for _ in range(9))
    b += fireflies(8, 30, W - 30, base - 120, base)
    return scene(H, b, defs, """
"""+BEAT+""".leaf{animation:leaf 14s linear infinite}@keyframes leaf{0%{opacity:0;transform:translate(0,0)}10%{opacity:.9}35%{transform:translate(38px,110px)}65%{transform:translate(-22px,240px)}90%{opacity:.9}to{opacity:0;transform:translate(20px,385px)}}""",
         "Languages in my public code: " + ", ".join(f"{n} {100 * v / total:.0f}%" for n, v in top) + ". Tools I use: " + ", ".join(tools))


# ---------- 4. the lake ----------
def lake(weeks, total, wide):
    H, shore, tall, mx, my = (500, 270, 122, 592, 96) if wide else (680, 360, 176, 690, 122)
    days = [d for w in weeks for d in w]
    run = best = 0
    for _, c in days:
        run = run + 1 if c else 0
        best = max(best, run)
    sums = [sum(c for _, c in w) for w in weeks]
    edge0 = 50 if wide else 30
    hi, step = max(sums + [1]), (W - 30 - edge0) / len(weeks)
    defs = (grad("bg", (0, NIGHT, 1), (.35, "#0f3326", 1), (.8, "#3d7460", 1), (1, "#7fac99", 1)) + grad("wt", (0, "#5b8f7b", 1), (.3, "#24513f", 1), (1, "#0a1c14", 1))
            + grad("fd", (0, "#fff", .6), (1, "#fff", .04), y1=shore, y2=shore + tall + 14, units="userSpaceOnUse")
            + f'<mask id="m"><rect y="{shore}" width="{W}" height="220" fill="url(#fd)"/></mask>'
            '<radialGradient id="moon"><stop stop-color="#f6fbe6" stop-opacity=".55"/><stop offset="1" stop-color="#dff0df" stop-opacity="0"/></radialGradient>')
    b = f'<rect width="{W}" height="{shore}" fill="url(#bg)"/>'
    b += "".join(f'<circle class="star" cx="{U(0, W):.0f}" cy="{U(0, shore * .55):.0f}" r="{U(.8, 2):.1f}" fill="#eaf6ea" style="animation-delay:-{U(0, 6):.1f}s"/>' for _ in range(38))
    b += f'<circle cx="{mx}" cy="{my}" r="{my - 4}" fill="url(#moon)"/><circle cx="{mx}" cy="{my}" r="42" fill="#f3f8e2"/>'
    b += f'<g fill="#d8e6cd" transform="translate({mx} {my})"><circle cx="-14" cy="-12" r="9"/><circle cx="14" cy="10" r="12"/><circle cx="8" cy="-20" r="5"/></g>'
    b += slope(lambda x: shore - 82 + 30 * math.sin(x / 130 + 2), 34, 14, shore, "#2c5f4b", 1) + fog(shore - 30, 5, 42, .55, 37)
    trees, hot = "", sums.index(hi)
    for i, s in enumerate(sums):
        x = edge0 + (i + .5) * step
        if s:
            trees += pine(x, shore, 26 + tall * (s / hi) ** .6, .24 if s > hi * .3 else .34)
        else:
            trees += poly([(x - 4, shore + 2), (x - 3, shore - U(4, 8)), (x, shore - 1), (x + 3, shore - U(4, 9)), (x + 4, shore + 2)])
    b += f'<rect y="{shore}" width="{W}" height="{H - shore}" fill="url(#wt)"/>'
    b += "".join(f'<rect class="glint" x="{mx - w / 2:.0f}" y="{y}" width="{w:.0f}" height="3.4" rx="1.7" fill="#eef7dc" style="animation-delay:-{U(0, 4):.1f}s"/>'
                 for y, w in ((y, U(20, 74)) for y in range(shore + 44, shore + tall + 20, 13)))
    b += f'<g mask="url(#m)"><path class="ripple" fill="#07160f" d="{trees}" transform="matrix(1 0 0 -1 0 {2 * shore})"/></g>'
    b += f'<path fill="#081a12" d="{trees}M0 {shore - 5}H{W}v8H0Z"/>'
    hx, hy = edge0 + (hot + .5) * step, shore - 26 - tall
    b += f'<circle class="beat" cx="{hx:.0f}" cy="{hy}" r="16" fill="url(#fly)"/>'
    seen = ""
    for i, w in enumerate(weeks):
        m = date.fromisoformat(w[0][0]).strftime("%b")
        if m != seen and int(w[0][0][8:]) <= 7 and i < len(weeks) - 2:
            b += text(edge0 + (i + .5) * step, shore + 27, m, 20, "#e6f3ea", 500, "middle")
            seen = m
    x, y, z = (58, 62, 24) if wide else (40, 70, 25)
    b += text(x, y, f"{total} contributions", 40 if wide else 46, "#ffffff", 800) + text(x, y + 34, "One tree for each week of my past year", z, MIST)
    b += text(x, y + 65, f"{sum(1 for _, c in days if c)} days active, longest streak {best} days", z, MIST)
    b += fog(shore + 4, 6, 20, .5, 33, 60, 6)
    edge, size = (424, .68) if wide else (590, .92)
    bank = [(x, edge + 9 * math.sin(x / 80) + U(-2, 2)) for x in range(-10, W + 20, 12)]
    b += f'<path fill="#0c2619" d="{poly(bank + [(W + 10, H + 2), (-10, H + 2)])}"/>'
    # a Malayan tapir strolls along the bank
    leg = lambda x, c, d: f'<path class="leg" style="animation-delay:-{d}s" fill="{c}" d="M{x} 50L{x + 17} 50L{x + 13} 74L{x + 14} 92L{x + 1} 92L{x + 2} 74Z"/>'
    hide, body = "#0a1510", "M8 40C6 18 30 6 62 6C88 6 104 8 120 14C128 8 138 6 148 12L152 4L160 15C172 22 182 32 188 46C190 54 184 56 180 50C174 46 166 46 158 46C148 50 142 56 132 60C100 68 60 68 24 62C12 58 8 50 8 40Z"
    b += (f'<g class="tapir"><g transform="translate(0 {edge + 7 - 92 * size:.0f}) scale({size})">' + leg(24, "#060d0a", .7) + leg(112, "#060d0a", 0) + '<g class="bob">'
          + f'<clipPath id="c"><path d="{body}"/></clipPath><path fill="{hide}" d="{body}"/><path clip-path="url(#c)" fill="#c9dacf" d="M36 0C20 20 24 46 46 74L84 74C100 52 106 26 90 0Z"/>'
          f'<circle cx="156" cy="26" r="2.4" fill="{GLOW}"/><path fill="#c9dacf" d="M147 12L151 5L154 12Z"/></g>' + leg(12, hide, 0) + leg(100, hide, .7) + '</g></g>')
    reeds = "".join(f"M{x} {H}Q{x + U(-6, 6):.0f} {H - 50} {x + U(-16, 16):.0f} {H - U(40, 70 if wide else 96):.0f}Q{x + 8} {H - 40} {x + 5} {H}Z" for x in range(0, W, 9))
    b += f'<path fill="{NIGHT}" d="{reeds}M0 {H - 30}H{W}V{H}H0Z"/>' + fireflies(9 if wide else 12, 30, W - 30, shore + 60, H - 20)
    return scene(H, b, defs, """
.star{animation:star 4s ease-in-out infinite alternate}@keyframes star{to{opacity:.15}}
.glint{transform-box:fill-box;transform-origin:50% 50%;animation:glint 3.4s ease-in-out infinite alternate}@keyframes glint{from{transform:scaleX(.45);opacity:.25}to{transform:scaleX(1.25);opacity:.8}}
"""+BEAT+"""
.tapir{animation:tapir 52s linear infinite;animation-delay:-20s}@keyframes tapir{from{transform:translateX(-200px)}to{transform:translateX(860px)}}
.leg{transform-box:fill-box;transform-origin:50% 0;animation:leg .7s ease-in-out infinite alternate}@keyframes leg{from{transform:rotate(-15deg)}to{transform:rotate(15deg)}}
.bob{animation:bob .7s ease-in-out infinite alternate}@keyframes bob{to{transform:translateY(-2px)}}""",
         f"{total} contributions in the past year, longest streak {best} days")


# ---------- 5. the roots ----------
def root(x, y, a, L, w, out, depth=0):
    """Roots that fork as they go down."""
    d = f"M{x:.0f} {y:.0f}"
    for _ in range(4):
        a += U(-.35, .35)
        nx, ny = x + math.cos(a) * L / 4, y + math.sin(a) * L / 4
        d += f"Q{(x + nx) / 2 + U(-9, 9):.0f} {(y + ny) / 2 + U(-5, 5):.0f} {nx:.0f} {ny:.0f}"
        x, y = nx, ny
        if depth < 3 and U(0, 1) < .62:
            root(x, y, a + U(.35, .9) * rnd.choice((-1, 1)), L * .62, w * .55, out, depth + 1)
    out.append((d, w))


SOIL = grad("so", (0, NIGHT, 1), (.3, "#14201a", 1), (1, "#1c1912", 1))


def roots():
    H, out = 330, []
    for x in (60, 210, 420, 640, 790):
        for a in (1.1, 1.57, 2.1):
            root(x + U(-10, 10), -6, a + U(-.2, .2), U(200, 300), 13, out)
    b = f'<rect width="{W}" height="{H}" fill="url(#so)"/>'
    b += "".join(f'<ellipse cx="{U(0, W):.0f}" cy="{U(60, H):.0f}" rx="{U(3, 12):.0f}" ry="{U(2, 7):.0f}" fill="#3a3a2c" opacity=".55"/>' for _ in range(46))
    b += "".join(f'<path d="{d}" fill="none" stroke="#4c4a33" stroke-width="{w:.1f}" stroke-linecap="round"/>' for d, w in out)
    b += "".join(f'<path class="pulse" style="animation-delay:-{U(0, 7):.1f}s" pathLength="100" d="{d}" fill="none" stroke="{GLOW}" stroke-width="{max(1.6, w * .3):.1f}" stroke-linecap="round"/>' for d, w in out[::2])
    b += shade(90) + f'<linearGradient id="se" x2="0" y2="1"><stop stop-color="#1c1912" stop-opacity="0"/><stop offset="1" stop-color="#1c1912"/></linearGradient><rect y="{H - 70}" width="{W}" height="71" fill="url(#se)"/>'
    b += '<radialGradient id="sh"><stop offset=".3" stop-color="#15190f" stop-opacity=".93"/><stop offset="1" stop-color="#15190f" stop-opacity="0"/></radialGradient>'
    b += f'<ellipse cx="420" cy="222" rx="420" ry="120" fill="url(#sh)"/>'
    b += text(420, 212, "Learn by building. Build by learning.", 40, "#ffffff", 800, "middle")
    b += text(420, 252, "Under every forest, the roots are talking. Come say hello.", 25, MIST, 500, "middle")
    return scene(H, b, SOIL, PULSE, "Learn by building. Build by learning")


PULSE = ".pulse{stroke-dasharray:7 93;animation:pulse 6s linear infinite}@keyframes pulse{from{stroke-dashoffset:107}to{stroke-dashoffset:7}}"


def door(name, title, sub, flip, icon, wide):
    """A glowing mushroom you can click."""
    w, H, cx = W, 210 if wide else 250, 210
    so = f'<linearGradient id="so" x2="0" y2="1"><stop stop-color="{NIGHT if wide else "#1c1912"}"/><stop offset=".4" stop-color="#16170f"/><stop offset="1" stop-color="#0d0f0b"/></linearGradient>'
    so += f'<radialGradient id="gl"><stop stop-color="{GLOW}" stop-opacity=".6"/><stop offset="1" stop-color="{GLOW}" stop-opacity="0"/></radialGradient>' + grad("cap", (0, "#a9d977", 1), (1, "#3f8a4f", 1))
    out = []
    for a in (-.1, .15, 3.0, 3.25):
        root(cx, 152, a, 175, 4, out, 2)
    edge = f'M0 0H{w}V{H}H0Z'
    b = f'<path fill="url(#so)" d="{edge}"/>'
    b += "".join(f'<path d="{d}" fill="none" stroke="#4c4a33" stroke-width="{k:.1f}"/><path class="pulse" style="animation-delay:-{U(0, 6):.1f}s" pathLength="100" d="{d}" fill="none" stroke="{GLOW}" stroke-width="2" stroke-linecap="round"/>' for d, k in out)
    b += f'<ellipse class="beat" cx="{cx}" cy="98" rx="150" ry="72" fill="url(#gl)"/>'
    b += (f'<path fill="#e9f1d6" d="M{cx - 20} 96Q{cx - 14} 132 {cx - 28} 160Q{cx} 170 {cx + 28} 160Q{cx + 14} 132 {cx + 20} 96Z"/>'
          f'<path fill="url(#cap)" d="M{cx - 92} 100C{cx - 86} 40 {cx - 40} 14 {cx} 14C{cx + 40} 14 {cx + 86} 40 {cx + 92} 100Q{cx} 120 {cx - 92} 100Z"/>'
          f'<g fill="#eefbd0" opacity=".75"><circle cx="{cx - 67}" cy="76" r="7"/><circle cx="{cx + 64}" cy="70" r="9"/><circle cx="{cx - 40}" cy="38" r="5"/><circle cx="{cx + 30}" cy="32" r="5"/></g>{icon}')
    if wide:
        # the big trunk above reaches down between the two links
        so += grad("rt", (0, NIGHT, 1), (1, "#37372b", 1), y1=-4, y2=70, units="userSpaceOnUse")
        ends, soil = [], f'<path fill="url(#so)" d="{edge}"/>'
        for a in (.25, .55, .95, 1.35):
            root(-4, -8, a, U(330, 520), 20, ends, 1)
        deep = f'<g transform="{"" if flip else f"translate({w}) scale(-1 1)"}">' + "".join(
            f'<path d="{d}" fill="none" stroke="url(#rt)" stroke-width="{k:.1f}" stroke-linecap="round"/>' for d, k in ends) + '</g>'
        b = f'<g transform="translate(-34 34) scale(.74)">{b.replace(soil, "")}</g>'
        b = soil + deep + b + text(218, 104, title, 36, "#ffffff", 800) + text(219, 142, sub, 28, "#c9dcc0")
    else:
        b += text(cx, 200, title, 29, "#ffffff", 800, "middle") + text(cx, 229, sub, 22, "#c9dcc0", 500, "middle") + fireflies(5, 20, 400, 30, 180)
    r = 30 if wide else 18
    save(name, (scene(H, b, so, PULSE + BEAT, f"{title}: {sub}"), 0, 0), w=w,
         clip=f"M0 0H{w}V{H - r}Q{w} {H} {w - r} {H}H0Z" if flip else f"M0 0H{w}V{H}H{r}Q0 {H} 0 {H - r}Z")


def main():
    d = load()
    for folder in ("tall", "wide"):
        wide = folder == "wide"
        canvas(1400 if wide else 840)
        a, b = valley(wide), path(wide)
        if wide:
            canvas(700)
        c, e, y = grove(d["langs"], wide), lake(d["weeks"], d["total"], wide), a["h"] + b["h"]
        if wide:
            tree = f'<svg y="{y - 60}" width="1400" height="{c["h"] + 60}">' + grad("tr", (0, NIGHT, 0), (.16, NIGHT, 1)) + trunks([700], 50, c["h"] + 62, "url(#tr)") + '</svg>'
            save(f"{folder}/forest", (a, 0, 0), (b, 0, a["h"]), (c, 0, y), (e, 700, y), w=1400, clip=f'M0 {y + c["h"]}V30Q0 0 30 0H1370Q1400 0 1400 30V{y + c["h"]}Z', over=tree)
        else:
            f, z = roots(), y + c["h"] + e["h"]
            save(f"{folder}/forest", (a, 0, 0), (b, 0, a["h"]), (c, 0, y), (e, 0, y + c["h"]), (f, 0, z), w=840, clip=f'M0 {z + f["h"]}V18Q0 0 18 0H822Q840 0 840 18V{z + f["h"]}Z')
            canvas(420)
        doors(folder, wide)


def doors(folder, wide):
    door(f"{folder}/code", "Wander through my code", "All my repositories", 0, f'<path fill="none" stroke="{NIGHT}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round" d="M194 56L176 72L194 88M226 56L244 72L226 88"/>', wide)
    door(f"{folder}/hello", "Say hello on Instagram", "@ezatsaidi", 1, f'<path fill="{NIGHT}" d="M180 46h60a8 8 0 0 1 8 8v28a8 8 0 0 1 -8 8h-30l-14 12v-12h-16a8 8 0 0 1 -8 -8v-28a8 8 0 0 1 8 -8Z"/><path fill="none" stroke="{GLOW}" stroke-width="5" stroke-linecap="round" d="M192 62h36M192 75h22"/>', wide)


if __name__ == "__main__":
    main()
