"""Markdown to HTML for the submission PDFs (print the HTML with headless Chrome).

Usage: python scripts/md2html.py docs/REPORT.md out.html "Title"
       chrome --headless=new --no-pdf-header-footer --print-to-pdf=submission/REPORT.pdf file:///.../out.html
"""
import sys, re, html
def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r'`([^`]+)`', r'<code>\1</code>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![*\w])\*([^*\s][^*]*)\*(?!\*)', r'<em>\1</em>', t)
    t = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', lambda m: f'<img alt="{m[1]}" src="file:///{BASE}/{m[2]}" style="max-width:100%;display:block;margin:.8em auto">', t)
    t = re.sub(r'(?<!!)\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', t)
    t = re.sub(r'(?<!["\'>=/])\b(https?://[^\s<>"]*[^\s<>".,;:)])', r'<a href="\1">\1</a>', t)
    return t
def convert(src, title):
    lines = src.splitlines(); out = []; i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith('```'):
            j = i + 1; buf = []
            while j < len(lines) and not lines[j].startswith('```'): buf.append(lines[j]); j += 1
            out.append('<pre>' + html.escape('\n'.join(buf)) + '</pre>'); i = j + 1; continue
        m = re.match(r'(#{1,6}) (.*)', l)
        if m: n = len(m.group(1)); out.append(f'<h{n}>{inline(m.group(2))}</h{n}>'); i += 1; continue
        if l.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].startswith('|'): rows.append(lines[i]); i += 1
            cells = lambda r: [c.strip() for c in r.strip().strip('|').split('|')]
            h = cells(rows[0]); body = [cells(r) for r in rows[2:]]
            out.append('<table><tr>' + ''.join(f'<th>{inline(c)}</th>' for c in h) + '</tr>' +
                       ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in body) + '</table>'); continue
        if re.match(r'\s*([-*]|\d+\.) ', l):
            tag = 'ol' if re.match(r'\s*\d+\.', l) else 'ul'; items = []
            while i < len(lines) and (re.match(r'\s*([-*]|\d+\.) ', lines[i]) or (lines[i].startswith('  ') and lines[i].strip())):
                if re.match(r'\s*([-*]|\d+\.) ', lines[i]):
                    items.append(re.sub(r'^\s*([-*]|\d+\.) ', '', lines[i]))
                else: items[-1] += ' ' + lines[i].strip()
                i += 1
            out.append(f'<{tag}>' + ''.join(f'<li>{inline(x)}</li>' for x in items) + f'</{tag}>'); continue
        if l.startswith('>'):
            buf = []
            while i < len(lines) and lines[i].startswith('>'): buf.append(lines[i].lstrip('> ')); i += 1
            out.append('<blockquote>' + inline(' '.join(buf)) + '</blockquote>'); continue
        if not l.strip(): i += 1; continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r'(#|\||```|>|\s*([-*]|\d+\.) )', lines[i]): buf.append(lines[i]); i += 1
        out.append('<p>' + inline(' '.join(buf)) + '</p>')
    css = ('body{font-family:Georgia,serif;max-width:46em;margin:2em auto;font-size:10.5pt;line-height:1.45;color:#111}'
           'h1,h2,h3{font-family:Segoe UI,Arial,sans-serif}h2{border-bottom:1px solid #ccc;margin-top:1.6em}'
           'table{border-collapse:collapse;margin:.6em 0;font-size:9pt}td,th{border:1px solid #bbb;padding:2px 6px;overflow-wrap:anywhere}'
           'th{background:#eee}code,pre{font-family:Consolas,monospace;font-size:9pt}pre{background:#f5f5f5;padding:6px;white-space:pre-wrap}'
           'blockquote{border-left:3px solid #ccc;margin-left:0;padding-left:1em;color:#444}a{color:#124}')
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style></head><body>' + '\n'.join(out) + '</body></html>'
src, dst, title = sys.argv[1], sys.argv[2], sys.argv[3]
import os
BASE = os.path.dirname(os.path.abspath(src)).replace(chr(92), '/')
open(dst, 'w', encoding='utf-8').write(convert(open(src, encoding='utf-8').read(), title))
