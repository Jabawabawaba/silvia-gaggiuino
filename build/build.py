"""Generate the four install pages from their templates.

  python3 build.py [wiring labels checks runbook]   -> claude.ai artifact versions next to build/
  (site.py calls render(name, "site") for the GitHub Pages versions)

runs.py is the single source of truth for harness runs; the wiring, labels and cut list pages use it.
Each of those pages carries the harness twice, as drawn and with the Shelly add-on (runs.runs_for(True)), and
shows the second only once the reader picks the Shelly in Your Silvia.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from runs import RUNS, SYS, CONNECTORS, runs_for
from wiring_svg import build as build_svg
from fac_silvia import build as build_factory

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
LINKS_FILE = os.path.join(HERE, "links.json")
ART = json.load(open(LINKS_FILE)) if os.path.exists(LINKS_FILE) else {}
SITE = {"WIRING": "wiring.html", "LABELS": "wire-labels.html", "CHECKS": "power-on-checks.html",
        "RUNBOOK": "runbook.html", "CUTLIST": "cut-list.html", "TROUBLE": "troubleshooting.html",
        "WHICH": "which-silvia.html", "LED": "led-mod.html", "TRACKER": "parts-tracker.html",
        "BUDGET": "budget.html", "USED": "used-checklist.html", "HOME": "index.html", "TEST": "test-yourself.html", "GUIDES": "part-guides.html"}
ART_EXTRA = {"LED": "https://claude.ai/artifact/YammPPcWMq2CmaBdT3L1km",
             "TRACKER": "https://claude.ai/artifact/AeEeTNkB5mBChPXBAGSjVG",
             "BUDGET": "https://claude.ai/artifact/ArT3ks46jbJ4KEjXbDwcX7",
             "USED": "https://claude.ai/artifact/M1XvJ1RVFmLVkTG2qErFJf"}
FILES = {"wiring": ("wiring.tpl.html", "silvia-wiring-reference.html"),
         "labels": ("labels.tpl.html", "silvia-wire-labels.html"),
         "checks": ("checks.tpl.html", "silvia-power-on-checks.html"),
         "runbook": ("runbook.tpl.html", "silvia-install-runbook.html")}


def runs_json(shelly=False):
    out = []
    for r in runs_for(shelly):
        d = dict(r)
        for k, v in (("mm", None), ("lenNote", ""), ("hot", ""), ("note", ""), ("k", ["", ""]), ("color", "")):
            d.setdefault(k, v)
        out.append(d)
    return json.dumps(out, ensure_ascii=False)


def check_index():
    """Every power-on check's id and title, and its condition when it has one (w, see machine.js: the Shelly's
    checks and the ones it replaces), for the wiring map's back-links (wiring-refs.js) and the quiz's review links."""
    src = open(os.path.join(HERE, "checks.tpl.html")).read()
    out = []
    for m in re.finditer(r"\{id:'([a-h]\d+)',t:'((?:[^'\\]|\\.)*)'(.*?)\}(?=,\s*\{id:|\s*\])", src, re.S):
        w = re.search(r",w:'([^']*)'$", m.group(3))
        out.append([m.group(1), m.group(2).replace("\\'", "'")] + ([w.group(1)] if w else []))
    return json.dumps(out, ensure_ascii=False)


# ---------- the wiring map's 3D view ----------
# Three files, fetched only when a reader picks 3D: the three.js bundle (vendor/, MIT, see site-LICENSE), the viewer
# (wiring-3d.js, the same file as the Gaggia site's) and the model (wiring-3d.json, from wiring_3d.py). site.py serves
# them from 3d/ with a version in the address; the claude.ai copy has no 3d/ folder, so its page shows no 3D switch.
def files_3d():
    return [("three-bundle.min.js", open(os.path.join(HERE, "vendor", "three-bundle.min.js")).read()),
            ("wiring-3d.js", open(os.path.join(HERE, "wiring-3d.js")).read()),
            ("wiring-3d-data.js", "window.WM3D=" + open(os.path.join(HERE, "wiring-3d.json")).read() + ";\n"),
            # Show the change in 3D, fetched the first time it plays: the film, and the runbook's words it captions with
            ("wiring-3d-film.js", open(os.path.join(HERE, "wiring-3d-film.js")).read()),
            ("runbook-how-data.js", "window.RBHOW=(function(){\n" + open(os.path.join(HERE, "runbook-how.js")).read() + "\n  return {HOW:HOW,FIG:FIG};\n})();\n")]


def v3d():
    import hashlib
    h = hashlib.sha1()
    for _, body in files_3d():
        h.update(body.encode())
    return h.hexdigest()[:10]


def render(name, mode="artifact"):
    tpl, _ = FILES[name]
    s = open(os.path.join(HERE, tpl)).read()
    for _ in range(4):  # %%INCLUDE:file%% pulls in a file from build/, which may include others
        s = re.sub(r"%%INCLUDE:([A-Za-z0-9_.-]+)%%", lambda m: open(os.path.join(HERE, m.group(1))).read(), s)
    links = SITE if mode == "site" else dict(ART_EXTRA, **ART)
    for k in SITE:
        s = s.replace("%%LINK_" + k + "%%", links.get(k, "#"))
    s = s.replace("%%MODE%%", mode)
    s = s.replace("%%V3D%%", v3d() if mode == "site" else "")
    extra = {}
    if name == "wiring":
        extra = {"CHECK_INDEX": check_index(), "SVG_SH": build_svg(sh=True), "SVG": build_svg(), "RUNS_SH": runs_json(True), "RUNS": runs_json(),
                 "FAC": json.dumps(build_factory(), ensure_ascii=False).replace("</", "<\\/"),
                 "SYS": json.dumps(SYS), "CONN": json.dumps(CONNECTORS, ensure_ascii=False)}
    elif name == "labels":
        extra = {"RUNS_SH": runs_json(True), "RUNS": runs_json(), "CORE": open(os.path.join(HERE, "labels-core.js")).read()}
    for k, v in extra.items():
        s = s.replace("%%" + k + "%%", v)
    return s


if __name__ == "__main__":
    targets = [a for a in sys.argv[1:] if a in FILES] or list(FILES)
    for t in targets:
        open(os.path.join(OUT, FILES[t][1]), "w").write(render(t, "artifact"))
    print("built", targets)
