#!/usr/bin/env python3
"""Build the Policecraft Atlas.

Reads every card in atlas/_src/cards/*.md and writes one static page per card:
  atlas/index.html    (the "home" card)
  atlas/<id>.html     (every other card; GitHub Pages also serves it at /atlas/<id>)

Run from anywhere:  python3 atlas/_src/build.py
Standard library only. Folders starting with "_" are not published by GitHub Pages,
so the sources stay private to the repo while the built pages go live.

Card format: a front-matter block between --- lines (key: value; lists are
comma-separated), then the body in simple Markdown. Link to another card with
[[id]] or [[id|text]], as in Obsidian.
"""
import json
import html
import os
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent
CARDS = SRC / "cards"
OUT = SRC.parent  # atlas/
LIST_KEYS = {"up", "also", "techniques", "tools", "on", "in"}
KIND_ORDER = {"technique": 0, "story": 1, "tool": 2, "sit": 3, "subject": 4, "tactic": 5, "concept": 6}
KIND_LABEL = {"concept": "Concept", "law": "The What", "tactic": "Tactic",
              "technique": "Technique", "story": "Story", "tool": "Tool", "subject": "Subject", "sit": "Situation", "ethics": "Bedrock"}
GA = "G-YZEYRQBYKC"
# ATLAS_REVIEW=1 marks cards Malika has reviewed (preview only; the live build leaves it off).
REVIEW = os.environ.get("ATLAS_REVIEW") == "1"
# PLACEHOLDER: replace with the Substack article URL once it is live.
ARTICLE_URL = "https://malikagarg03.substack.com/p/giving-the-anecdote-an-address"


# ---------- reading cards ----------

def parse(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        raise SystemExit(f"{path.name}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        meta[key] = [v.strip() for v in val.split(",") if v.strip()] if key in LIST_KEYS else val
    for k in LIST_KEYS:
        meta.setdefault(k, [])
    meta["body"] = m.group(2).strip()
    meta.setdefault("id", path.stem)
    return meta


# ---------- tiny markdown ----------

def url(cid):
    # Flat, relative links: work on GitHub Pages (malikagarg.xyz/atlas/t-001) and anywhere else.
    return "index.html" if cid == "home" else f"{cid}.html"


def inline(s, P):
    def wiki(m):
        cid, _, label = m.group(1).partition("|")
        cid = cid.strip().lower()
        if cid not in P:
            raise SystemExit(f"broken link [[{cid}]]")
        return f'<a href="{url(cid)}">{label or name(P[cid])}</a>'
    s = re.sub(r"\[\[(.+?)\]\]", wiki, s)
    s = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![*\w])\*(?!\s)(.+?)\*", r"<i>\1</i>", s)
    return s


def markdown(text, P):
    out, block = [], []

    def flush():
        if block:
            out.append("<p>" + inline(" ".join(block), P) + "</p>")
            block.clear()
    lst = None
    for line in text.splitlines() + [""]:
        s = line.strip()
        item = re.match(r"(-|\d+\.)\s+(.*)", s)
        if item:
            flush()
            tag = "ul" if item.group(1) == "-" else "ol"
            if lst != tag:
                if lst:
                    out.append(f"</{lst}>")
                out.append(f"<{tag}>")
                lst = tag
            out.append("<li>" + inline(item.group(2), P) + "</li>")
            continue
        if lst:
            out.append(f"</{lst}>")
            lst = None
        if not s:
            flush()
        elif s.startswith("#"):
            flush()
            lvl = min(len(s) - len(s.lstrip("#")), 3)
            out.append(f"<h{lvl}>" + inline(s.lstrip("# "), P) + f"</h{lvl}>")
        elif s.startswith("<"):
            flush()
            out.append(inline(s, P))
        else:
            block.append(s)
    return "\n".join(out)


# ---------- helpers ----------

def name(p):
    return p.get("short") or p["title"]


def label(p):
    code = p.get("code")
    return f"{code} {p['title']}" if code and p["kind"] != "tactic" else name(p)


def pill(P, cid, cur):
    p = P[cid]
    code = f"<small>{p['code']}</small>" if p.get("code") and p["kind"] != "tactic" else ""
    on = " on" if cid == cur else ""
    aria = ' aria-current="page"' if cid == cur else ""
    return f'<a class="pill p-{p["kind"]}{on}" href="{url(cid)}"{aria}>{code}{html.escape(name(p))}</a>'


def level(P, ids, cur, lab=""):
    if not ids:
        return ""
    head = f'<div class="lab">{lab}</div>' if lab else ""
    return f'<div class="lvl">{head}{"".join(pill(P, i, cur) for i in ids)}</div>'


def main():
    P = {}
    for f in sorted(CARDS.glob("*.md")):
        c = parse(f)
        P[c["id"]] = c
    tactics = sorted([p for p in P.values() if p["kind"] == "tactic"], key=lambda p: int(p["order"]))
    TID = [t["id"] for t in tactics]
    techs = sorted([p for p in P.values() if p["kind"] == "technique"], key=lambda p: p["code"])
    stories = sorted([p for p in P.values() if p["kind"] == "story"], key=lambda p: p["code"])
    tools = sorted([p for p in P.values() if p["kind"] == "tool"], key=lambda p: p["code"])
    for x in tools:
        x["used_by"] = [t["id"] for t in techs if x["id"] in t["tools"]]
        x["up"] = ["home", "tools"]
    subs = sorted([p for p in P.values() if p["kind"] == "subject"], key=lambda p: p["code"])
    for x in subs:
        x["used_by"] = [t["id"] for t in techs if x["id"] in t["on"]]
        x["up"] = ["home", "subjects"]
    SUB_GROUPS = ["People", "Objects", "Information"]
    sits = sorted([p for p in P.values() if p["kind"] == "sit"], key=lambda p: p["code"])
    for x in sits:
        x["used_by"] = [t["id"] for t in techs if x["id"] in t["in"]]
        x["up"] = ["home", "situation"]
    SIT_GROUPS = ["Law and order", "Crime", "Charge and supervision"]

    # derived links
    for t in techs:
        t["serves"] = [t["tactic"]] + t["also"]
        t["stories"] = [s["id"] for s in stories if t["id"] in s["techniques"]]
        t["up"] = ["home", "how", t["tactic"]]
    for s in stories:
        tacs = []
        for tid in s["techniques"]:
            for x in P[tid]["serves"]:
                if x not in tacs:
                    tacs.append(x)
        s["tactics"] = tacs
        first = P[s["techniques"][0]]
        s["up"] = ["home", "how", first["tactic"], first["id"]]

    LAYERS = ["tactics", "techniques", "stories"]
    LAYERS_MAP = ["tactics", "techniques", "tools", "stories"]  # Tools sit beside Technique on the maps
    for t in tactics:
        t["up"] = ["home", "how", "tactics"]

    def techs_of(tac):
        return [t for t in techs if tac in t["serves"]]

    def stories_of(tac):
        return [s for s in stories if tac in s["tactics"]]

    def concept_map(p):
        cid, k = p["id"], p["kind"]
        if cid == "tools":
            return (level(P, ["how"], cid) + level(P, LAYERS_MAP, cid, "Three layers, and the tools they use")
                    + level(P, [x["id"] for x in tools], cid, "Tool cards"))
        if cid == "subjects":
            return (level(P, ["home"], cid) + level(P, ["situation", "subjects"], cid)
                    + "".join(level(P, [x["id"] for x in subs if x["group"] == g], cid, g) for g in SUB_GROUPS))
        if cid == "situation":
            return (level(P, ["home"], cid) + level(P, ["situation", "subjects"], cid)
                    + "".join(level(P, [x["id"] for x in sits if x["group"] == g], cid, g) for g in SIT_GROUPS))
        if k == "sit":
            return (level(P, ["situation"], cid) + level(P, [cid], cid)
                    + level(P, p["used_by"], cid, "Techniques for this situation"))
        if k == "subject":
            return (level(P, ["subjects"], cid) + level(P, [cid], cid)
                    + level(P, p["used_by"], cid, "Techniques that act on it"))
        if k == "tool":
            return (level(P, ["tools"], cid) + level(P, [cid], cid)
                    + level(P, p["used_by"], cid, "Used in"))
        if cid in ("home", "purpose"):
            return (level(P, ["home"], cid) + level(P, ["purpose"], cid) + level(P, ["situation", "subjects"], cid)
                    + level(P, ["what", "how"], cid, "Two kinds of knowledge")
                    + level(P, LAYERS_MAP, cid, "The How: three layers, and the tools they use")
                    + level(P, ["ethics"], cid, "Everything rests on"))
        if cid == "ethics":
            return (level(P, ["home"], cid) + level(P, ["purpose"], cid) + level(P, ["what", "how"], cid, "Two kinds of knowledge")
                    + level(P, ["ethics"], cid, "Everything rests on"))
        if k == "law":
            return level(P, ["what"], cid) + level(P, ["substantive", "procedural", "evidentiary", "foundational"], cid)
        if cid in ("how", "addressable"):
            return (level(P, ["how"], cid) + level(P, LAYERS_MAP, cid, "Three layers, and the tools they use")
                    + level(P, TID, cid, "Ten tactics") + level(P, ["addressable"], cid))
        if cid in LAYERS:
            items = {"tactics": TID, "techniques": [t["id"] for t in techs],
                     "stories": [s["id"] for s in stories]}[cid]
            if cid == "techniques":
                items = TID  # pick a tactic first; its card lists its techniques
            lab = {"tactics": "Ten tactics", "techniques": "Pick a tactic to see its techniques", "stories": "Stories so far"}[cid]
            return level(P, ["how"], cid) + level(P, LAYERS_MAP, cid, "Three layers, and the tools they use") + level(P, items, cid, lab)
        if k == "tactic":
            return (level(P, ["how"], cid) + level(P, [cid], cid)
                    + level(P, [t["id"] for t in techs_of(cid)], cid, "Techniques")
                    + level(P, [s["id"] for s in stories_of(cid)], cid, "Stories"))
        if k == "technique":
            return (level(P, p["serves"], cid, "Serves") + level(P, [cid], cid)
                    + level(P, p["stories"], cid, "Stories") + level(P, p["tools"], cid, "Tools"))
        if k == "story":
            return (level(P, p["tactics"], cid, "Tactics") + level(P, p["techniques"], cid, "Techniques")
                    + level(P, [cid], cid))
        return ""

    def link(cid):
        return f'<a href="{url(cid)}">{html.escape(label(P[cid]))}</a>'

    def facts(p):
        rows = []
        if p["kind"] == "technique":
            if p["in"] or p.get("situations"):
                sl = ", ".join(link(x) for x in p["in"])
                det = (("<br>" if sl else "") + f'<span class=eg>{html.escape(p["situations"])}</span>') if p.get("situations") else ""
                rows.append(("Situations", sl + det))
            if p["on"] or p.get("subjects"):
                sl = ", ".join(link(x) for x in p["on"])
                det = f'<br><span class=eg>{html.escape(p["subjects"])}</span>' if p.get("subjects") else ""
                rows.append(("Subjects", sl + det))
            if p.get("purpose"):
                rows.append(("Purpose", html.escape(p["purpose"])))
            tac = link(p["tactic"])
            if p["also"]:
                tac += "; also serves " + ", ".join(link(a) for a in p["also"])
            rows.append(("Tactic", tac))
            if p["tools"]:
                rows.append(("Tools", "<br>".join(link(x) for x in p["tools"])))
        elif p["kind"] == "sit":
            rows.append(("Type", html.escape(p.get("group", ""))))
        elif p["kind"] == "subject":
            rows.append(("Type", html.escape(p.get("group", ""))))
        elif p["kind"] == "tool":
            rows.append(("Form", html.escape(p.get("form", ""))))
            rows.append(("Used in", "<br>".join(link(t) for t in p["used_by"]) or "No technique yet"))
        elif p["kind"] == "story":
            rows.append(("Techniques", "<br>".join(link(t) for t in p["techniques"])))
            rows.append(("Tactics", ", ".join(link(t) for t in p["tactics"])))
            for key, lab in (("told_by", "Told by"), ("purpose", "Purpose")):
                if p.get(key):
                    rows.append((lab, html.escape(p[key])))
        if not rows:
            return ""
        return '<dl class="facts">' + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in rows) + "</dl>"

    def whats_new():
        import datetime
        entries = [q for q in P.values() if q["kind"] in ("technique", "story", "tool", "sit", "subject") and q.get("added")]
        def day(x):
            return datetime.date.fromisoformat(x).strftime("%-d %b %Y")
        def rows(key):
            items = sorted([q for q in entries if q.get(key)], key=lambda q: (q[key], q.get("code", "")), reverse=True)[:10]
            return "<ul class=\"new\">" + "".join(f'<li>{link(q["id"])}<span class="when">{day(q[key])}</span></li>' for q in items) + "</ul>"
        return ('<section class="card newcard" aria-labelledby="whats-new"><span class="kind k-new">Updates</span><h1 id="whats-new">What\u2019s new</h1><div class="whatsnew">'
                + '<div><h3>Newly added</h3>' + rows("added") + '</div>'
                + '<div><h3>Recently updated</h3>' + rows("updated") + '</div></div></section>')

    def body(p):
        k = p["kind"]
        b = markdown(p["body"], P) if p["body"] else ""
        if k == "tactic":
            te = techs_of(p["id"])
            items = "".join(
                f"<li>{link(t['id'])}{'' if t['tactic'] == p['id'] else ' (also serves this tactic)'}</li>" for t in te)
            b = (f'<p class="q">{html.escape(p["question"])}</p>' + b
                 + "<h2>Examples</h2>"
                 + ("<ul>" + "".join(f"<li>{html.escape(x.strip()[0].upper() + x.strip()[1:])}</li>" for x in p["example"].split(";") if x.strip()) + "</ul>" if p.get("example") else "")
                 + f'<p><b>Common methods:</b> {html.escape(p["examples"])}.</p>'
                 + "<h2>Technique cards</h2>"
                 + (f"<ul>{items}</ul>" if te else "<p>None written yet. Do you have one?</p>"))
        if p["id"] == "techniques":
            b += "<h2>Techniques by tactic</h2>"
            for tac in TID:
                mine = [t["id"] for t in techs if t["tactic"] == tac]
                if mine:
                    b += f"<h3>{link(tac)}</h3><ul>" + "".join(f"<li>{link(i)}</li>" for i in mine) + "</ul>"
        elif p["id"] in LAYERS:
            ids = {"tactics": TID, "techniques": [t["id"] for t in techs],
                   "stories": [s["id"] for s in stories]}[p["id"]]
            b += "<h2>All " + p["id"] + "</h2><ul>" + "".join(
                f"<li>{link(i)}" + (f": <b>{html.escape(P[i]['question'])}</b><br><span class=eg>e.g. {html.escape(P[i].get('example', ''))}</span>" if P[i]["kind"] == "tactic" else "") + "</li>"
                for i in ids) + "</ul>"
        if k == "subject":
            if p["used_by"]:
                rows_ = sorted([(a, t) for t in p["used_by"] for a in P[t]["serves"] if a in TID], key=lambda r: (TID.index(r[0]), P[r[1]]["code"]))
                b += ("<h2>Techniques that act on it</h2><table class=st><thead><tr><th>Tactic</th><th>Situation</th><th>Technique</th></tr></thead><tbody>"
                      + "".join(f'<tr><td>{link(a)}</td><td>{", ".join(link(x) for x in P[t]["in"]) or html.escape(P[t].get("situations", ""))}</td><td>{link(t)}</td></tr>' for a, t in rows_)
                      + "</tbody></table>")
            else:
                b += "<p>No technique yet.</p>"
        if k == "sit":
            if p["used_by"]:
                rows_ = sorted([(a, t) for t in p["used_by"] for a in P[t]["serves"] if a in TID], key=lambda r: (TID.index(r[0]), P[r[1]]["code"]))
                b += ("<h2>Techniques for this situation</h2><table class=st><thead><tr><th>Tactic</th><th>Subjects</th><th>Technique</th></tr></thead><tbody>"
                      + "".join(f'<tr><td>{link(a)}</td><td>{", ".join(link(x) for x in P[t]["on"])}</td><td>{link(t)}</td></tr>' for a, t in rows_)
                      + "</tbody></table>")
            else:
                b += "<p>No technique yet.</p>"
        if p["id"] == "situation":
            b += "<h2>Situation cards</h2>"
            for g in SIT_GROUPS:
                b += f"<h3>{g}</h3><ul>" + "".join(f"<li>{link(x['id'])}</li>" for x in sits if x["group"] == g) + "</ul>"
        if p["id"] == "subjects":
            b += "<h2>Subject cards</h2>"
            for g in SUB_GROUPS:
                b += f"<h3>{g}</h3><ul>" + "".join(f"<li>{link(x['id'])}</li>" for x in subs if x["group"] == g) + "</ul>"
        if p["id"] == "tools":
            b += "<h2>Tool cards</h2><ul>" + "".join(f"<li>{link(x['id'])}</li>" for x in tools) + "</ul>"
        if k == "technique":
            items = "".join(f"<li>{link(s)}</li>" for s in p["stories"])
            b += "<h2>Stories</h2>" + (f"<ul>{items}</ul>" if items else
                                       "<p>No story yet. Have you used this technique? Your story would go here.</p>")
        b += related(p)
        return b

    # ---------- related cards: similar techniques + cards that mention this one ----------
    mentions = {}
    for q in P.values():
        for m in re.finditer(r"\[\[(.+?)\]\]", q.get("body", "")):
            tgt = m.group(1).partition("|")[0].strip().lower()
            if tgt != q["id"]:
                mentions.setdefault(tgt, [])
                if q["id"] not in mentions[tgt]:
                    mentions[tgt].append(q["id"])

    def similar(t):
        out = []
        for o in techs:
            if o["id"] == t["id"]:
                continue
            why, score = [], 0
            for key, lab in (("in", "situation"), ("on", "subject"), ("tools", "tool")):
                shared = [x for x in t[key] if x in o[key]]
                if shared:
                    score += 2 * len(shared)
                    why.append(lab + ": " + ", ".join(name(P[x]) for x in shared))
            if set(t["serves"]) & set(o["serves"]):
                score += 1
            if score >= 2:
                out.append((score, o["id"], why))
        out.sort(key=lambda x: (-x[0], x[1]))
        return out[:5]

    def related(p):
        if p["id"] == "home":
            return ""
        h = ""
        if p["kind"] == "technique":
            sim = similar(p)
            if sim:
                h += "<h3>Similar techniques</h3><ul>" + "".join(
                    f'<li>{link(i)} <span class=eg>(same {html.escape("; ".join(why))})</span></li>' for _, i, why in sim) + "</ul>"
        if p["kind"] in ("tool", "sit", "subject"):
            peers = {"tool": tools, "sit": sits, "subject": subs}[p["kind"]]
            lab = {"tool": "Similar tools", "sit": "Related situations", "subject": "Related subjects"}[p["kind"]]
            sim = []
            for o in peers:
                if o["id"] == p["id"]:
                    continue
                shared = [t for t in p["used_by"] if t in o["used_by"]]
                if shared:
                    sim.append((len(shared), o["id"], shared))
            sim.sort(key=lambda x: (-x[0], x[1]))
            if sim:
                h += f"<h3>{lab}</h3><ul>" + "".join(
                    f'<li>{link(i)} <span class=eg>(both used in {", ".join(html.escape(P[t]["code"]) for t in sh)})</span></li>'
                    if p["kind"] == "tool" else
                    f'<li>{link(i)} <span class=eg>(shared techniques: {", ".join(html.escape(P[t]["code"]) for t in sh)})</span></li>'
                    for _, i, sh in sim[:6]) + "</ul>"
        shown = set(p.get("used_by", [])) | set(p.get("stories", []))
        men = [i for i in mentions.get(p["id"], []) if i not in shown and i != "home"]
        men.sort(key=lambda i: (KIND_ORDER.get(P[i]["kind"], 9), P[i].get("code", ""), i))
        if men:
            h += "<h3>Mentioned in</h3><ul>" + "".join(f"<li>{link(i)}</li>" for i in men) + "</ul>"
        return f'<section class=related><h2>Related cards</h2>{h}</section>' if h else ""

    def index_panel(cur):
        groups = [("Concepts", ["home", "about", "purpose", "situation", "subjects", "how", "tactics", "techniques", "tools", "stories", "ethics", "addressable"]),
                  ("The What", ["what", "substantive", "procedural", "evidentiary", "foundational"]),
                  ("Tactics", TID), ("Techniques", [t["id"] for t in techs]),
                  ("Stories", [s["id"] for s in stories]), ("Tools", [x["id"] for x in tools]), ("Situations", [x["id"] for x in sits]), ("Subjects", [x["id"] for x in subs])]
        out = []
        for g, ids in groups:
            lis = "".join(
                f'<li><a href="{url(i)}"{" class=cur aria-current=page" if i == cur else ""}>{"✓ " if REVIEW and P[i].get("reviewed") else ""}{html.escape(label(P[i]))}</a></li>'
                for i in ids)
            out.append(f"<h3>{g}</h3><ul>{lis}</ul>")
        return "".join(out)

    tpl = (SRC / "template.html").read_text(encoding="utf-8")
    for f in OUT.glob("*.html"):  # every .html in atlas/ is generated
        f.unlink()
    for p in P.values():
        crumbs = " › ".join([f'<a href="{url(u)}">{html.escape(name(P[u]))}</a>' for u in p["up"]]
                            + [f"<span>{html.escape(name(p))}</span>"])
        rev = ' <span class="rev">✓ Reviewed</span>' if REVIEW and p.get("reviewed") else ""
        kind = KIND_LABEL[p["kind"]] + (f" · {p['code']}" if p.get("code") and p["kind"] != "tactic" else "")
        sub = f'<span class="sub">{html.escape(p["sub"])}</span>' if p["kind"] == "tactic" else ""
        # Review marks ("Draft..." / "Arranged...") stay in the source only; the site shows one early-edition line instead.
        n = p.get("note", "")
        note = f'<p class="draft">{html.escape(n)}</p>' if n and not n.startswith(("Draft", "Arranged")) else ""
        page = (tpl.replace("{{title}}", "Policecraft Atlas" if p["id"] == "home" else html.escape(label(p)) + " · Policecraft Atlas")
                .replace("{{ga}}", GA)
                .replace("{{crumbs}}", crumbs)
                .replace("{{map}}", concept_map(p))
                .replace("{{kindclass}}", p["kind"])
                .replace("{{kind}}", kind + "</span>" + rev + "<span hidden>")
                .replace("{{h1}}", html.escape(p["title"]) + sub)
                .replace("{{facts}}", facts(p))
                .replace("{{body}}", body(p) + note)
                .replace("{{after}}", whats_new() if p["id"] == "home" else "")
                .replace("{{index}}", index_panel(p["id"])).replace("{{article}}", ARTICLE_URL))
        here = {"tactic": "tactics", "technique": "techniques", "story": "stories"}.get(p["kind"], p["id"])
        ladder = '<nav class="ladder" aria-label="Layers of Policecraft">' + ' <span aria-hidden="true">→</span> '.join(
            f'<a href="{url(i)}"' + (' class="on" aria-current="true"' if i == here else "") + f">{P[i]['title']}</a>"
            for i in LAYERS) + "</nav>"
        page = page.replace("{{ladder}}", ladder)
        (OUT / url(p["id"])).write_text(page, encoding="utf-8")
    # Search data for the search box: the plain text of every card built above (every card in cards/ is live).
    def plain(text):
        text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
        text = re.sub(r"\[\[([^\]]+)\]\]", lambda m: P[m.group(1)]["title"] if m.group(1) in P else m.group(1), text)
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"<[^>]+>|\{\{[a-z]+\}\}", " ", text)
        text = re.sub(r"[#*_>`|]", " ", text)
        return re.sub(r"\s+", " ", text).strip()
    entries = []
    for p in P.values():
        extra = [p.get(k, "") for k in ("situations", "subjects", "purpose", "question", "sub", "example", "examples", "told_by")]
        extra += [P[x]["title"] for x in p.get("serves", []) + p.get("in", []) + p.get("on", []) + p.get("tools", []) if x in P]
        entries.append({"u": url(p["id"]), "c": p.get("code", "") if p["kind"] != "tactic" else "",
                        "t": p["title"], "k": KIND_LABEL[p["kind"]],
                        "x": plain(" ".join(str(e) for e in extra if e) + " " + p["body"])})
    (OUT / "search-index.js").write_text(
        "window.ATLAS_INDEX=" + json.dumps(entries, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    # Old addresses that must keep working after a rename: old id -> new id.
    for old, new in {"develop": "lead"}.items():
        (OUT / f"{old}.html").write_text(
            f'<!DOCTYPE html><meta charset="utf-8"><title>Moved</title>'
            f'<meta http-equiv="refresh" content="0; url={new}.html"><link rel="canonical" href="{new}.html">'
            f'<p>This card has moved to <a href="{new}.html">{html.escape(P[new]["title"])}</a>.</p>', encoding="utf-8")
    # Counts for the homepage's Policecraft section.
    # Latest changes for the homepage's What's new list.
    news = []
    for q in P.values():
        if q["kind"] in ("technique", "story", "tool", "sit", "subject") and q.get("added"):
            last = max(q["added"], q.get("updated") or "")
            news.append({"date": last, "what": "Updated" if q.get("updated") and q["updated"] > q["added"] else "New",
                         "title": label(q), "url": "/atlas/" + url(q["id"])})
    news.sort(key=lambda n: (n["date"], n["title"]), reverse=True)
    (OUT / "whatsnew.json").write_text(json.dumps(news[:6], ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "stats.json").write_text(json.dumps({"tactics": len(tactics), "techniques": len(techs), "situations": len(sits),
                                                "stories": len(stories), "tools": len(tools)}) + "\n", encoding="utf-8")
    print(f"Built {len(P)} cards: {len(tactics)} tactics, {len(techs)} techniques, {len(stories)} stories, {len(tools)} tools.")


if __name__ == "__main__":
    main()
