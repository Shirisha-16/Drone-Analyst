from __future__ import annotations

import html
import re
from pathlib import Path


def markdown_to_page(path: Path, title: str) -> str:
    raw = path.read_text(encoding="utf-8")
    body = _md(raw)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="/static/styles.css" />
  <style>
    .doc {{ max-width: 860px; margin: 0 auto; padding: 24px; line-height: 1.55; }}
    .doc h1,.doc h2,.doc h3 {{ letter-spacing: 0.02em; }}
    .doc pre, .doc code {{ background:#0c141c; padding:2px 6px; border-radius:6px; }}
    .doc pre {{ padding:12px; overflow:auto; }}
    .doc table {{ width:100%; border-collapse: collapse; font-size: 14px; }}
    .doc th,.doc td {{ border-bottom:1px solid #1e2a36; padding:8px; text-align:left; vertical-align:top; }}
    .doc a {{ color:#3ee0c6; }}
  </style>
</head>
<body>
  <header class="top">
    <div class="brand">
      <span class="pulse"></span>
      <div>
        <h1>{html.escape(title)}</h1>
        <p><a href="/" style="color:#3ee0c6">← Dashboard</a></p>
      </div>
    </div>
  </header>
  <article class="doc">{body}</article>
</body>
</html>"""


def _md(src: str) -> str:
    lines = src.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(html.escape(lines[i]))
                i += 1
            out.append("<pre><code>" + "\n".join(buf) + "</code></pre>")
            i += 1
            continue
        if _is_table_row(line) and i + 1 < len(lines) and re.match(r"^\|?\s*-+", lines[i + 1]):
            rows = [line]
            i += 1
            while i < len(lines) and _is_table_row(lines[i]):
                rows.append(lines[i])
                i += 1
            out.append(_table(rows))
            continue
        if line.startswith("### "):
            out.append(f"<h3>{_inline(line[4:])}</h3>")
        elif line.startswith("## "):
            out.append(f"<h2>{_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            out.append(f"<h1>{_inline(line[2:])}</h1>")
        elif re.match(r"^[-*] ", line):
            items = []
            while i < len(lines) and re.match(r"^[-*] ", lines[i]):
                items.append(f"<li>{_inline(lines[i][2:])}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue
        elif re.match(r"^\d+\. ", line):
            items = []
            numbered = re.compile(r"^\d+\. ")
            while i < len(lines) and numbered.match(lines[i]):
                item = numbered.sub("", lines[i])
                items.append(f"<li>{_inline(item)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue
        elif line.strip() == "":
            out.append("")
        else:
            out.append(f"<p>{_inline(line)}</p>")
        i += 1
    return "\n".join(out)


def _is_table_row(line: str) -> bool:
    return line.strip().startswith("|")


def _table(rows: list[str]) -> str:
    body = []
    for n, row in enumerate(rows):
        if n == 1 and re.search(r"^[\s|:-]+$", row):
            continue
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        tag = "th" if n == 0 else "td"
        body.append("<tr>" + "".join(f"<{tag}>{_inline(c)}</{tag}>" for c in cells) + "</tr>")
    return "<table>" + "".join(body) + "</table>"


def _inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text
