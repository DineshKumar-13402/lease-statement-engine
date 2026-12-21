"""Small RTF writer for BI Publisher templates.

BI Publisher templates are RTF files with tags such as <?FIELD?> typed into them.
The result opens in Word with the BI Publisher add-in, like any other template.
"""
import copy
import re
from datetime import datetime

NAVY, TEAL, PALE, LINE, GREY, WHITE, INK = "#12304F", "#0F7C80", "#EEF3F7", "#C9D5DF", "#5B6B7A", "#FFFFFF", "#1C2733"
GREEN_BG, AMBER_BG, RED_BG = "#DDF1E4", "#FCEBC8", "#F8D9D6"
PALETTE = [NAVY, TEAL, PALE, LINE, GREY, WHITE, INK, GREEN_BG, AMBER_BG, RED_BG]


def shade_if(condition, colour):
    """BI Publisher conditional cell background."""
    return f"<?if:{condition}?><?attribute@block:background-color;'{colour}'?><?end if?>"


def cell(text="", size=9, bold=False, colour=INK, fill=None, align="l", pad=45):
    return {"t": text, "size": size, "bold": bold, "colour": colour, "fill": fill, "align": align, "pad": pad}


def row(cells, widths, header=False, line=True, height=None):
    cells = [c if isinstance(c, dict) else cell(c) for c in cells]
    assert len(cells) == len(widths), cells
    return {"kind": "row", "cells": cells, "widths": widths, "header": header, "line": line, "height": height}


def para(text="", size=9, bold=False, colour=INK, align="l", before=0, after=80, page_break=False):
    return {"kind": "p", "cells": [cell(text, size, bold, colour, None, align)], "before": before, "after": after, "page_break": page_break}


def esc(text):
    text = text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
    return "".join(c if ord(c) < 128 else f"\\u{ord(c)}?" for c in text)


def idx(colour):
    return PALETTE.index(colour) + 1


def run(c):
    return f"\\fs{int(c['size'] * 2)}\\cf{idx(c['colour'])}{chr(92)}b{'' if c['bold'] else '0'} {{{esc(c['t'])}"


def rtf(blocks, footer, landscape=False, margin=794, title="Report"):
    w, h = (16838, 11906) if landscape else (11906, 16838)
    table = "".join(f"\\red{int(c[1:3], 16)}\\green{int(c[3:5], 16)}\\blue{int(c[5:7], 16)};" for c in PALETTE)
    # The order matters to BI Publisher 12.2: without \info it ignores the page size, and with
    # \sectd in front of the footer it fails with a NullPointerException.
    out = [r"{\rtf1\ansi\ansicpg1252\deff0{\fonttbl{\f0\fswiss Arial;}}", f"{{\\colortbl;{table}}}{{\\info{{\\title {title}}}}}"
           f"\\paperw{w}\\paperh{h}\\margl{margin}\\margr{margin}\\margt{margin}\\margb{margin}" + ("\\landscape" if landscape else "")
           + f"{{\\footerr \\pard\\plain \\ql\\f0\\fs14\\cf{idx(GREY)} {{{esc(footer)}  |  }}{{\\field{{\\*\\fldinst {{ PAGE }}}}{{\\fldrslt {{1}}}}}}{{\\par }}}}"]
    prev = None
    for i, b in enumerate(blocks):
        if b["kind"] == "p":
            c = b["cells"][0]
            out.append(("\\pard\\plain \\f0\\fs2 {\\page\\par }" if b["page_break"] else "")
                       + f"\\pard\\plain \\f0\\q{c['align']}\\sb{b['before']}\\sa{b['after']} {run(c)}\\par }}")
            if b["after"] and b["cells"][0]["size"] >= 12 and i + 1 < len(blocks) and blocks[i + 1]["kind"] == "row":
                out.append("\\pard\\plain \\f0\\fs10 {\\par }")   # space after is ignored in front of a table
        else:
            x, defs = 0, []
            for c, width in zip(b["cells"], b["widths"]):
                x += width
                defs.append("\\clvertalc" + (f"\\clbrdrb\\brdrs\\brdrw5\\brdrcf{idx(LINE)}" if b["line"] else "")
                            + (f"\\clcbpat{idx(c['fill'])}" if c["fill"] else "") + f"\\cellx{x}")
            out.append("\\trowd\\trgaph85\\trpaddl85\\trpaddr85\\trpaddfl3\\trpaddfr3" + ("\\trhdr" if b["header"] else "")
                       + (f"\\trrh{b['height']}" if b["height"] else "") + "".join(defs))
            for c in b["cells"]:
                out.append(f"\\pard\\plain \\intbl\\f0\\q{c['align']}\\sb{c['pad']}\\sa{c['pad']} {run(c)}}}\\cell")
            out.append(r"\row")
        prev = b["kind"]
    return "\n".join(out) + ("\n\\pard\\plain \\f0\\fs2 {\\par }}" if prev == "row" else "}")


# Fill a template without BI Publisher. Only the tests use this, to prove every field exists.

ATTR = re.compile(r"<\?if:([^?]*?)\?><\?attribute@block:background-color;'(#\w{6})'\?><\?end if\?>")
HOLD = re.compile(r"\[\[(.*?)\|(#\w{6})\]\]")
OPEN = re.compile(r"<\?(for-each(?:@section)?|if):(.*?)\?>", re.S)
ANY = re.compile(r"<\?(for-each|if|end for-each|end if)\b.*?\?>", re.S)
TAG = re.compile(r"<\?(.*?)\?>", re.S)


def xp(node, expr):
    r = node.xpath(expr)
    if isinstance(r, list):
        if not r:
            raise KeyError(f"field not in the data: {expr}")
        return r[0].text or ""
    return f"{r:.6f}".rstrip("0").rstrip(".") if isinstance(r, float) else str(r)


def show(node, body, french):
    if body.startswith("format-number:"):
        expr, mask = body[14:].split(";", 1)
        text = xp(node, expr)
        if text == "":
            return ""
        s = f"{float(text):,.{2 if 'D00' in mask else 1 if 'D0' in mask else 0}f}"
        return s.replace(",", "\u00a0").replace(".", ",") if french else s
    if body.startswith("format-date:"):
        expr, mask = body[12:].split(";", 1)
        text = xp(node, expr)
        py = {"'DD/MM/YYYY'": "%d/%m/%Y", "'MM/YYYY'": "%m/%Y", "'DD Mon YYYY'": "%d %b %Y"}[mask]
        return datetime.fromisoformat(text).strftime(py) if text else ""
    return xp(node, body)


def expand(blocks, node, french=False):
    out, i = [], 0
    while i < len(blocks):
        b = blocks[i]
        hit = next(((c, m) for c, x in enumerate(b["cells"]) if (m := OPEN.search(x["t"]))), None)
        if not hit:
            b = copy.deepcopy(b)
            for c in b["cells"]:
                for cond, colour in HOLD.findall(c["t"]):
                    if node.xpath(cond):
                        c["fill"] = colour
                c["t"] = TAG.sub(lambda m: show(node, m[1], french), HOLD.sub("", c["t"]))
            out.append(b)
            i += 1
            continue
        c0, m = hit
        depth, j, c, pos = 1, i, c0, m.end()
        while True:                                       # the close tag may be in a later cell or row
            n = ANY.search(blocks[j]["cells"][c]["t"], pos)
            if n:
                depth += -1 if n[1].startswith("end") else 1
                pos = n.end()
                if depth == 0:
                    break
                continue
            c, pos = c + 1, 0
            if c == len(blocks[j]["cells"]):
                j, c = j + 1, 0
            if j == len(blocks):
                raise ValueError(f"no close tag for {m[0]}")
        sub = copy.deepcopy(blocks[i:j + 1])
        t = sub[-1]["cells"][c]["t"]
        sub[-1]["cells"][c]["t"] = t[:n.start()] + t[n.end():]
        t = sub[0]["cells"][c0]["t"]
        sub[0]["cells"][c0]["t"] = t[:m.start()] + t[m.end():]
        if m[1] == "if":
            if node.xpath(m[2]):
                out += expand(sub, node, french)
            elif i == j and c == c0:
                t = b["cells"][c0]["t"]                   # only this piece of text is hidden
                sub[0]["cells"][c0]["t"] = t[:m.start()] + t[n.end():]
                if any(x["t"].strip() for x in sub[0]["cells"]):
                    out += expand(sub[:1], node, french)
        else:
            for k, child in enumerate(node.xpath(m[2])):
                part = expand(sub, child, french)
                if m[1].endswith("section") and k and part:
                    part[0]["page_break"] = True
                out += part
        i = j + 1
    return out


def check_tags(text):
    """Open and close tags must balance, or BI Publisher rejects the template."""
    for name in ("for-each", "if"):
        a, z = len(re.findall(rf"<\?{name}\b", text)), len(re.findall(rf"<\?end {name}\?>", text))
        if a != z:
            raise ValueError(f"{a} opening and {z} closing '{name}' tags")
