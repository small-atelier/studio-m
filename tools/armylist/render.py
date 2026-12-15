"""Render printable unit cards from a NewRecruit JSON roster export.

Usage: python3 render.py <roster.json> [out.html]
       python3 render.py --reference <newrecruit-export.html> <roster.json> [out.html]

One card per unit; characters attached as Leader/Support are merged into the
card of the unit they join. Output is a single HTML file with print CSS
(A4 portrait, black on white): open it in a browser and print.
"""
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

UNIT_STATS = ["M", "T", "Sv", "W", "LD", "OC", "InSv"]
WEAPON_TYPES = [("Ranged Weapons", "BS"), ("Melee Weapons", "WS")]
# Abilities that only describe who a character may join; redundant once merged.
ATTACH_ABILITIES = {"Leader", "Support"}


def pts(sel):
    return sum(c["value"] for c in sel.get("costs", []) if c["name"] == "pts")


def total_pts(sel):
    return pts(sel) + sum(total_pts(c) for c in sel.get("selections", []))


def chars(profile):
    return {c["name"]: c.get("$text", "") for c in profile.get("characteristics", [])}


def md(text):
    """NewRecruit description markdown -> HTML (keywords, bold, 2-level bullets, pipe tables)."""
    out, depth, table = [], 0, []

    def flush_table():
        if not table:
            return
        rows = [[inline(c.strip()) for c in r.strip().strip("|").split("|")] for r in table
                if not re.match(r"^\s*\|[\s|:-]+\|\s*$", r)]
        head, body = rows[0], rows[1:]
        out.append("<table><thead><tr>" + "".join(f"<th>{c}</th>" for c in head) + "</tr></thead><tbody>"
                   + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body)
                   + "</tbody></table>")
        table.clear()

    for line in text.split("\n"):
        if re.match(r"^\s*\|.*\|\s*$", line):
            table.append(line)
            continue
        flush_table()
        m = re.match(r"^( *)- (.*)$", line)
        if m:
            level = len(m.group(1)) // 2 + 1
            while depth < level:
                out.append("<ul>")
                depth += 1
            while depth > level:
                out.append("</ul>")
                depth -= 1
            out.append(f"<li>{inline(m.group(2))}</li>")
        elif line.strip():
            while depth:
                out.append("</ul>")
                depth -= 1
            out.append(f"<p>{inline(line)}</p>")
    flush_table()
    out.extend("</ul>" for _ in range(depth))
    return "".join(out)


def inline(s):
    s = html.escape(s)
    # keywords: ^^X^^ with bold markers in any (sometimes unbalanced) arrangement
    s = re.sub(r"(?:\*\*)?\^\^(?:\*\*)?(.+?)(?:\*\*)?\^\^(?:\*\*)?", r'<span class="kw">\1</span>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return s.replace("^^", "")


class Card:
    def __init__(self, unit):
        self.unit = unit
        self.members = [unit]  # bodyguard unit first, then attached characters

    def collect(self):
        stats, weapons, abilities, rules, tags = [], {}, {}, [], []
        for member in self.members:
            self._walk(member, stats, weapons, abilities, rules, tags, member)
        return stats, weapons, abilities, rules, tags

    def _walk(self, sel, stats, weapons, abilities, rules, tags, member):
        n = sel.get("number", 1)  # roster numbers are already totals, not per parent
        if sel["name"] == "Warlord":
            tags.append("Warlord")
        for p in sel.get("profiles", []):
            t = p.get("typeName")
            if t == "Unit":
                if p["name"] not in [s[0] for s in stats]:
                    stats.append((p["name"], chars(p)))
            elif t == "Abilities":
                if len(self.members) > 1 and p["name"] in ATTACH_ABILITIES:
                    continue
                if p["name"] not in abilities:
                    abilities[p["name"]] = (member["name"], chars(p).get("Description", ""))
                if pts(sel) and sel is not member:
                    tags.append(f"{p['name']} +{pts(sel)}")
            elif t in dict(WEAPON_TYPES):
                key = (t, p["name"], member["name"])
                count = weapons.get(key, (0, None))[0] + n
                weapons[key] = (count, chars(p))
            else:  # faction-specific types (Transport, Rituals, Crimson King...)
                c = chars(p)
                if len(c) == 1:
                    desc = next(iter(c.values()))
                else:  # values may be bullet lists themselves: nest them under their field
                    desc = "\n".join(
                        f"- **{k}:**\n" + re.sub(r"^", "  ", v, flags=re.M) if "\n" in v
                        or v.startswith("- ") else f"- **{k}:** {v}" for k, v in c.items())
                label = t if p["name"] in (t, member["name"]) else f"{p['name']} · {t}"
                abilities.setdefault(label, (member["name"], desc))
        for r in sel.get("rules", []):
            if r["name"] not in rules:
                rules.append(r["name"])
        for c in sel.get("selections", []):
            self._walk(c, stats, weapons, abilities, rules, tags, member)

    def keywords(self):
        cats = []
        for m in self.members:
            for c in m.get("categories", []):
                name = c["name"]
                if (not name.startswith("Faction:") and name != "Configuration"
                        and name not in cats):
                    cats.append(name)
        return cats

    def models(self, sel):
        if sel.get("type") == "model":
            return sel.get("number", 1)
        return sum(c.get("number", 1) for c in sel.get("selections", [])
                   if c.get("type") == "model") or sel.get("number", 1)


def build_cards(selections):
    """Units and models only: army-wide references (e.g. Rituals) belong on a rules sheet."""
    units = [s for s in selections if s.get("type") in ("unit", "model")]
    by_id = {s["id"]: Card(s) for s in units}
    attached = set()
    for s in units:
        for a in s.get("associations", []):
            if a.get("type") == "outgoing" and a["to"] in by_id:
                by_id[a["to"]].members.append(s)
                attached.add(s["id"])
    # members print reversed (characters before bodyguard): keep Supports ahead of Leaders
    # here so the title reads Leader + Support + unit
    for card in by_id.values():
        card.members[1:] = sorted(card.members[1:], key=lambda m: not is_support(m))
    return [by_id[s["id"]] for s in units if s["id"] not in attached]


def is_support(sel):
    return any(p["name"] == "Support" for p in sel.get("profiles", []))


def army_rules(cards):
    """Rules present on every card are army/detachment-wide: leave them off."""
    sets = [set(c.collect()[3]) for c in cards if c.unit.get("type") in ("unit", "model")]
    return set.intersection(*sets) if sets else set()


def render_cards(cards, skip_rules):
    """Units with identical cards (points aside) print once, marked with the copy count.

    Points can differ between otherwise identical units (per-unit price steps), so each
    unit's cost is listed: "2 × 105" when equal, "190 + 200" when not.
    """
    groups = {}
    for c in cards:
        groups.setdefault(render_card(c, skip_rules, []), []).append(c)
    groups = list(groups.values())
    labels = variant_labels([g[0] for g in groups])
    return "".join(render_card(g[0], skip_rules, [card_pts(c) for c in g], label)
                   for g, label in zip(groups, labels))


def variant_labels(cards):
    """Cards that share a title get what sets them apart: the weapons only some of them carry,
    else the model count."""
    def title(c):
        return tuple(m["name"] for m in c.members)

    def weapons(c):
        return list(dict.fromkeys(k[1] for k in c.collect()[1]))

    labels = []
    for c in cards:
        rivals = [o for o in cards if title(o) == title(c)]
        if len(rivals) < 2:
            labels.append("")
            continue
        common = set.intersection(*(set(weapons(o)) for o in rivals))
        own = [w for w in weapons(c) if w not in common]
        if own:
            labels.append(", ".join(own))
        elif len({o.models(o.members[0]) for o in rivals}) > 1:
            labels.append(f"{c.models(c.members[0])} models")
        else:
            labels.append("")
    return labels


def card_pts(card):
    return sum(total_pts(m) for m in card.members)


def render_card(card, skip_rules, group_pts=None, label=""):
    """group_pts: each copy's points ([] renders without points, for grouping).
    label: what sets this card apart from others with the same title."""
    stats, weapons, abilities, rules, tags = card.collect()
    e = html.escape
    multi = len(card.members) > 1
    names = " + ".join(e(m["name"]) for m in reversed(card.members))
    group_pts = [card_pts(card)] if group_pts is None else group_pts
    points = group_pts[0] if group_pts else 0
    sizes = " · ".join(f"{e(m['name'])} ×{card.models(m)}" for m in reversed(card.members)
                       if card.models(m) > 1)

    if len(group_pts) > 1:
        names += f" ×{len(group_pts)}"
        points = (f"{len(group_pts)} × {points}" if len(set(group_pts)) == 1
                  else " + ".join(map(str, group_pts)))
    if label:
        names += f' <span class="variant">· {e(label)}</span>'
    pts_html = f'<span class="pts">{points} pts</span>' if points else ""
    h = [f'<section class="card"><header><h2>{names}</h2>{pts_html}</header>']
    meta = [x for x in [sizes] + [e(t) for t in tags] if x]
    if meta:
        h.append(f'<div class="meta">{" · ".join(meta)}</div>')

    if stats:
        h.append('<table class="stats"><tr><th class="name"></th>'
                 + "".join(f"<th>{s}</th>" for s in UNIT_STATS) + "</tr>")
        for name, c in stats:
            h.append(f'<tr><td class="name">{e(name)}</td>'
                     + "".join(f"<td>{e(c.get(s, '') or '–')}</td>" for s in UNIT_STATS)
                     + "</tr>")
        h.append("</table>")

    if weapons:
        h.append('<table class="weapons">')
        for wtype, skill in WEAPON_TYPES:
            rows = [(k, v) for k, v in weapons.items() if k[0] == wtype]
            if not rows:
                continue
            h.append(f'<tr class="sub"><th class="name">{wtype.split()[0]}</th><th>Range</th>'
                     f'<th>A</th><th>{skill}</th><th>S</th><th>AP</th><th>D</th>'
                     f'<th class="kws">Keywords</th></tr>')
            for (_, wname, owner), (count, c) in rows:
                label = e(wname) + (f" ×{count}" if count > 1 else "")
                if multi:
                    label += f' <span class="owner">{e(owner)}</span>'
                kw = c.get("Keywords", "")
                h.append(f'<tr><td class="name">{label}</td><td>{e(c.get("Range", ""))}</td>'
                         f'<td>{e(c.get("A", ""))}</td><td>{e(c.get(skill, ""))}</td>'
                         f'<td>{e(c.get("S", ""))}</td><td>{e(c.get("AP", ""))}</td>'
                         f'<td>{e(c.get("D", ""))}</td>'
                         f'<td class="kws">{"" if kw == "-" else e(kw)}</td></tr>')
        h.append("</table>")

    if abilities:
        h.append('<div class="abilities">')
        for name, (owner, desc) in abilities.items():
            who = f' <span class="owner">{e(owner)}</span>' if multi else ""
            h.append(f'<div class="ability"><h3>{e(name)}{who}</h3>{md(desc)}</div>')
        h.append("</div>")

    weapon_kws = {re.sub(r"\s+[\dD+]+$", "", k.strip()) for _, c in weapons.values()
                  for k in c.get("Keywords", "").split(",")}
    shown = [r for r in rules if r not in skip_rules and r not in ATTACH_ABILITIES
             and r not in weapon_kws]
    foot = []
    if shown:
        foot.append(f'<b>Rules:</b> {e(", ".join(shown))}')
    if card.keywords():
        foot.append(f'<b>Keywords:</b> {e(", ".join(card.keywords()))}')
    if foot:
        h.append(f'<footer>{"<br>".join(foot)}</footer>')
    h.append("</section>")
    return "".join(h)


CSS = """
@page { size: A4 portrait; margin: 8mm; }
* { box-sizing: border-box; }
body { font: 8pt/1.25 "Helvetica Neue", Arial, sans-serif; color: #000; margin: 0; }
h1 { font-size: 11pt; margin: 0 0 3mm; }
.card { border: 1px solid #000; padding: 1.5mm 2mm; margin-bottom: 2mm; break-inside: avoid; }
.card header { display: flex; justify-content: space-between; align-items: baseline;
  border-bottom: 1.5px solid #000; padding-bottom: 1mm; }
h2 { font-size: 10.5pt; margin: 0; text-transform: uppercase; letter-spacing: .02em; }
h2 .variant { text-transform: none; font-weight: normal; letter-spacing: 0; }
.pts { font-weight: bold; font-size: 10pt; white-space: nowrap; }
.meta { font-size: 7.5pt; margin-top: .8mm; }
table { width: 100%; border-collapse: collapse; margin-top: 1mm; }
th, td { padding: .3mm 1.2mm; text-align: center; white-space: nowrap; }
th { font-size: 7pt; font-weight: bold; border-bottom: .5px solid #000; }
td { border-bottom: .3px solid #999; }
th.name, td.name { text-align: left; width: 99%; }
.stats td { font-weight: bold; font-size: 9pt; }
.stats td.name { font-weight: normal; font-size: 8.5pt; }
.weapons .sub th { padding-top: .6mm; }
td.kws, th.kws { text-align: left; white-space: normal; min-width: 30mm; font-size: 7.5pt; }
.owner { font-size: 6.5pt; color: #444; font-weight: normal; }
.abilities { margin-top: 1mm; columns: 2; column-gap: 4mm; }
.ability { break-inside: avoid; margin-bottom: 1mm; }
.ability h3 { font-size: 8pt; margin: 0; }
.ability p, .ability ul { margin: 0; }
.ability ul { padding-left: 3.5mm; }
.kw { font-variant: small-caps; font-weight: bold; }
footer { margin-top: 1.2mm; padding-top: .8mm; border-top: .5px solid #000; font-size: 7pt; }
"""


class Node:
    def __init__(self, tag, attrs):
        self.tag, self.attrs, self.children = tag, attrs, []

    def classes(self):
        return self.attrs.get("class", "").split()

    def find_all(self, cls):
        for c in self.children:
            if isinstance(c, Node):
                if cls in c.classes():
                    yield c
                yield from c.find_all(cls)

    def find(self, cls):
        return next(self.find_all(cls), None)

    def text(self):
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)

    def inner(self):
        """Children as HTML: class attributes only, small-caps styling becomes .kw."""
        out = []
        for i, c in enumerate(self.children):
            # NewRecruit spaces adjacent elements via flex/pill CSS; restore a real space
            prev = self.children[i - 1] if i else None
            if isinstance(c, Node) and isinstance(prev, Node):
                both_kw = "kw" in c.classes() and "kw" in prev.classes()
                out.append(", " if both_kw else " ")
            if isinstance(c, str):
                out.append(html.escape(c.replace("**", "")))
                continue
            cls = c.attrs.get("class", "")
            if "small-caps" in c.attrs.get("style", ""):
                cls = (cls + " kw").strip()
            a = f' class="{html.escape(cls)}"' if cls else ""
            out.append(f"<{c.tag}{a}>{c.inner()}</{c.tag}>")
        return "".join(out)


class DomBuilder(HTMLParser):
    """Minimal DOM from NewRecruit's HTML export; drops styles, scripts and icons."""
    VOID = {"br", "img", "hr", "meta", "input", "link", "path", "ellipse", "circle", "rect"}
    SKIP = {"style", "script", "svg", "nr-icon", "head"}

    def __init__(self):
        super().__init__()
        self.root = Node("root", {})
        self.stack, self.skip = [self.root], 0

    def handle_starttag(self, tag, attrs):
        if self.skip or tag in self.SKIP:
            self.skip += tag not in self.VOID
            return
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        if not self.skip and tag not in self.SKIP:
            self.stack[-1].children.append(Node(tag, dict(attrs)))

    def handle_endtag(self, tag):
        if self.skip:
            self.skip -= tag not in self.VOID
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not self.skip:
            self.stack[-1].children.append(data)


def render_reference(export_html, roster):
    """Rules (from the HTML export), Rituals-style references (JSON), stratagems (HTML)."""
    dom = DomBuilder()
    dom.feed(export_html)
    e = html.escape
    selections = [s for f in roster["forces"] for s in f["selections"]]
    detachment_rules = {r["name"]: d["name"] for s in selections if s["name"] == "Detachment"
                        for d in s.get("selections", []) for r in d.get("rules", [])}

    rules = []
    for r in dom.root.find_all("rule-definition"):
        name = r.find("rule-name").text().strip().rstrip(":")
        label = f" <span class=\"owner\">Detachment rule · {e(detachment_rules[name])}</span>" \
            if name in detachment_rules else ""
        body = r.find("rule-text").inner()
        rules.append((name not in detachment_rules, f'<div class="ability"><h3>{e(name)}{label}'
                                                    f"</h3>{body}</div>"))
    h = ['<section class="card"><header><h2>Rules</h2></header><div class="abilities">']
    h += [r for _, r in sorted(rules, key=lambda r: r[0])]
    h.append("</div></section>")

    refs = [s for s in selections if s.get("type") not in ("unit", "model")
            and any(p for p in s.get("profiles", []))]
    for s in refs:
        abilities = Card(s).collect()[2]
        h.append(f'<section class="card"><header><h2>{e(s["name"])}</h2></header>'
                 '<div class="abilities">')
        for name, (_, desc) in abilities.items():
            h.append(f'<div class="ability"><h3>{e(name)}</h3>{md(desc)}</div>')
        h.append("</div></section>")

    for g in dom.root.find_all("stratagem-group"):
        h.append(f'<section class="card"><header><h2>Stratagems · '
                 f'{e(g.find("stratagem-group-name").text().strip())}</h2></header>'
                 '<div class="abilities strats">')
        for s in g.find_all("stratagem-definition"):
            kind = s.find("stratagem-type").text().split("–")[-1].replace("Stratagem", "")
            h.append(f'<div class="ability strat"><h3>{e(s.find("stratagem-name").text())} '
                     f'<span class="cp">{e(s.find("stratagem-cost").text())}</span> '
                     f'<span class="owner">{e(kind.strip())}</span></h3>'
                     f'{s.find("strat-print").inner()}</div>')
        h.append("</div></section>")
    return "".join(h)


REFERENCE_CSS = """
h1 + .card .abilities, .strats { columns: 2; }
.cp { border: 1px solid #000; padding: 0 1mm; font-size: 7pt; }
.strat { border: .8px solid #000; padding: 1mm 1.5mm; margin-bottom: 2mm; }
.strat h3 { border-bottom: .5px solid #000; padding-bottom: .5mm; }
.strat .step + .step { border-top: .3px solid #999; margin-top: .5mm; padding-top: .5mm; }
.strat .tags { font-size: 7pt; font-style: italic; margin: .3mm 0; }
.strat .tag + .tag::before, .strat .pair + .pair::before { content: " · "; }
.strat .turn-dot { display: none; }
.strat ol.steps { list-style: none; padding: 0; margin: 0; }
.strat .step { display: grid; grid-template-columns: minmax(11mm, auto) 1fr; gap: 0 1.5mm; }
.strat .step-label { font-size: 6.5pt; font-weight: bold; padding-top: .3mm; }
.strat .rows { display: grid; grid-template-columns: auto 1fr; gap: 0 1.5mm; }
.strat .k { font-size: 6.5pt; font-weight: bold; padding-top: .3mm; }
.strat .self { font-weight: bold; }
.strat .name-def { font-style: italic; }
.strat .kw { font-variant: small-caps; font-weight: bold; }
.strat .step > :not(.step-label) { grid-column: 2; }
.strat .step > .note { font-style: italic; }
.strat .until .k::after { content: " "; }
"""


def main_reference(argv):
    export, src = Path(argv[0]), Path(argv[1])
    out = Path(argv[2]) if len(argv) > 2 else src.with_name("reference.html")
    roster = json.loads(src.read_text())["roster"]
    force = roster["forces"][0]
    faction = force.get("catalogueName", "").split(" - ")[-1]
    detachments = [d["name"] for s in force["selections"] if s["name"] == "Detachment"
                   for d in s.get("selections", [])]
    title = f"{faction} — {', '.join(detachments)} reference"
    out.write_text(
        f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
        f"<style>{CSS}{REFERENCE_CSS}</style></head><body><h1>{html.escape(title)}</h1>"
        f"{render_reference(export.read_text(), roster)}</body></html>"
    )
    print(out)


def main():
    if sys.argv[1] == "--reference":
        return main_reference(sys.argv[2:])
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".html")
    roster = json.loads(src.read_text())["roster"]
    selections = [s for f in roster["forces"] for s in f["selections"]]
    cards = build_cards(selections)
    skip = army_rules(cards)
    total = next((c["value"] for c in roster.get("costs", []) if c["name"] == "pts"), "")
    body = render_cards(cards, skip)
    out.write_text(
        f'<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{html.escape(roster['name'])}</title><style>{CSS}</style></head><body>"
        f"<h1>{html.escape(roster['name'])} — {total} pts</h1>{body}</body></html>"
    )
    print(out)


if __name__ == "__main__":
    main()
