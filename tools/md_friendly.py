#!/usr/bin/env python3
"""One-time migration (2026-11-28): rewrite hand-written HTML blocks in bibelen/*.md into
the friendly markdown blocks of build-from-md.js ([!farger], [!steg], [!lydkort], [!kommer],
[!notion], [!lenker] and "- ok/info/advarsel" rule lists).

Only blocks that match a known shape exactly are rewritten; everything else is left alone.
Afterwards `node tools/build-from-md.js --md DIR --check` must pass: the page is unchanged.

Usage: python tools/md_friendly.py DIR [--only kind,kind]
"""
import re
import sys
from pathlib import Path

OPEN = re.compile(r'^<([A-Za-z][A-Za-z0-9]*)(\s[^>]*)?>$')
SUB = '<br><span style="color:var(--text3)">'
RED_VAL = 'color:#f87171;border-color:rgba(248,113,113,0.3);background:rgba(248,113,113,0.08)'
RULE_WORD = {'ok': 'ok', 'info': 'info', 'warn': 'advarsel'}

NOTION_BOX = '<div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:12px;padding:40px 32px;text-align:center">'
NOTION_ICON = '<div style="font-size:36px;margin-bottom:10px">'
NOTION_TITLE = '<div style="font-family:var(--mono);font-size:13px;font-weight:700;color:var(--text);margin-bottom:4px">'
NOTION_DESC = '<div style="font-family:var(--mono);font-size:11px;color:var(--text3);margin-bottom:24px">'
NOTION_LINKS = re.compile(
    r'^<div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">'
    r'<a href="(\S+)" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;gap:8px;font-family:var\(--mono\);font-size:12px;color:var\(--text2\);background:rgba\(255,255,255,0\.05\);border:1px solid var\(--border\);padding:10px 20px;border-radius:8px;text-decoration:none" onmouseover="this\.style\.borderColor=&#x27;var\(--accent2\)&#x27;" onmouseout="this\.style\.borderColor=&#x27;var\(--border\)&#x27;">👁 Åpne offentlig</a> '
    r'<a href="(\S+)" target="_blank" rel="noopener noreferrer" style="display:inline-flex;align-items:center;gap:8px;font-family:var\(--mono\);font-size:12px;font-weight:700;color:#fff;background:var\(--accent2\);padding:10px 20px;border-radius:8px;text-decoration:none" onmouseover="this\.style\.opacity=&#x27;0\.85&#x27;" onmouseout="this\.style\.opacity=&#x27;1&#x27;">✏️ Rediger i Notion →</a></div>$')
LINKS_GRID = '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px">'
LINKS_A = re.compile(
    r'^<a href="(\S+)" target="_blank" rel="noopener noreferrer" style="display:flex;align-items:flex-start;gap:12px;background:rgba\(255,255,255,0\.03\);border:1px solid var\(--border\);border-radius:10px;padding:16px;text-decoration:none;transition:border-color 0\.15s" onmouseover="this\.style\.borderColor=&#x27;var\(--accent2\)&#x27;" onmouseout="this\.style\.borderColor=&#x27;var\(--border\)&#x27;">$')
LINKS_ICON = '<div style="font-size:22px;flex-shrink:0">'
LINKS_TITLE = '<div style="font-family:var(--mono);font-size:12px;font-weight:700;color:var(--text);margin-bottom:3px">'
LINKS_DESC = '<div style="font-family:var(--mono);font-size:10px;color:var(--text3);line-height:1.5">'


def inner(line, prefix, suffix='</div>'):
    if line.startswith(prefix) and line.endswith(suffix):
        return line[len(prefix):len(line) - len(suffix)]
    return None


def chunks(body, n):
    if len(body) % n:
        return None
    return [body[k:k + n] for k in range(0, len(body), n)]


def split_sub(body):
    """'**T**<br><span …>X</span>' -> ('**T**', ['X']); plain text -> (text, [])."""
    k = body.find(SUB)
    if k >= 0 and body.endswith('</span>'):
        rest = body[k + len(SUB):-len('</span>')]
        if rest and rest == rest.strip():
            return body[:k], [rest]
        return None
    return body, []


def ok_text(s):
    return s is not None and '\n' not in s and s == s.strip()


def rules(B):
    if B[0] not in ('<div class="rules">', '<div class="rules abc">') or B[-1] != '</div>':
        return None
    items = chunks(B[1:-1], 4)
    if not items:
        return None
    out, icons = [], []
    for c in items:
        m = re.match(r'^<div class="rule (ok|info|warn)">$', c[0])
        icon = inner(c[1], '<div class="icon">')
        body = inner(c[2], '<div>')
        if not m or not icon or ' ' in icon or body is None or c[3] != '</div>':
            return None
        sp = split_sub(body)
        if sp is None or not ok_text(sp[0]) and sp[0] != '':
            return None
        first, cont = sp
        icons.append(icon)
        out.append(f'- {RULE_WORD[m[1]]} {icon}' + (f' {first}' if first else ''))
        out += ['  ' + x for x in cont]
    abc = all(re.match(r'^[A-Z]\)$', i) for i in icons)
    if abc != ('abc' in B[0]):
        return None
    return out


def steg(B):
    if B[0] != '<div class="steps">' or B[-1] != '</div>':
        return None
    items = chunks(B[1:-1], 4)
    if not items:
        return None
    out = ['> [!steg]']
    for k, c in enumerate(items):
        num = inner(c[1], '<div class="step-num">')
        body = inner(c[2], '<div class="step-content">')
        if c[0] != '<div class="step">' or c[3] != '</div>' or not num or body is None or ' – ' in num:
            return None
        sp = split_sub(body)
        if sp is None:
            return None
        first, cont = sp
        if k:
            out.append('>')
        out.append(f'> {num} – {first}')
        out += ['> ' + x for x in cont]
    return out


def farger(B):
    if B[0] != '<div class="color-grid">' or B[-1] != '</div>':
        return None
    items = chunks(B[1:-1], 4)
    if not items:
        return None
    out = ['> [!farger]']
    for c in items:
        m = re.match(r'^<div class="color-swatch" style="background:(#[0-9a-fA-F]{3,8})"></div>$', c[1])
        label = inner(c[2], '<div class="color-label">')
        if c[0] != '<div class="color-item">' or not m or not label or c[3] != '</div>':
            return None
        out.append(f'> - {m[1]} {label}')
    return out


def lydkort(B):
    if B[0] != '<div class="audio-grid">' or B[-1] != '</div>':
        return None
    out = ['> [!lydkort]']
    i, body = 0, B[1:-1]
    first = True
    while i < len(body):
        if body[i] != '<div class="audio-card">':
            return None
        title = inner(body[i + 1], '<h4>', '</h4>')
        if not title or '**' in title:
            return None
        if not first:
            out.append('>')
        first = False
        out.append(f'> **{title}**')
        i += 2
        while i < len(body) and body[i] != '</div>':
            l = body[i]
            red = re.match(r'^<div class="param-row"><span class="param-name">(.+?)</span><span class="param-val" style="'
                           + re.escape(RED_VAL) + r'">(.+)</span></div>$', l)
            if red:
                out.append(f'> {red[1]} :: !{red[2]}')
            elif re.match(r'^(.+?) :: (.+)$', l) and not l.startswith('<') and not re.match(r'^.+? :: !', l):
                out.append('> ' + l)
            else:
                return None
            i += 1
        i += 1
    return out


def kommer(B):
    if len(B) != 4 or B[0] != '<div class="placeholder">' or B[3] != '</div>':
        return None
    icon = inner(B[1], '<div class="placeholder-icon">')
    text = inner(B[2], '<div class="placeholder-text">')
    if not icon or ' ' in icon or text is None:
        return None
    if text == '// INNHOLD KOMMER':
        return [f'> [!kommer] {icon}']
    if text.startswith('// INNHOLD KOMMER – '):
        return [f'> [!kommer] {icon} {text[len("// INNHOLD KOMMER – "):]}']
    return None


def notion(B):
    if len(B) != 6 or B[0] != NOTION_BOX or B[5] != '</div>':
        return None
    icon, title, desc = inner(B[1], NOTION_ICON), inner(B[2], NOTION_TITLE), inner(B[3], NOTION_DESC)
    m = NOTION_LINKS.match(B[4])
    if not (icon and title and desc and m) or ' ' in icon:
        return None
    return [f'> [!notion] {icon} {title}', f'> {desc}', f'> {m[1]}', f'> {m[2]}']


def lenker(B):
    if B[0] != LINKS_GRID or B[-1] != '</div>':
        return None
    items = chunks(B[1:-1], 7)
    if not items:
        return None
    out = ['> [!lenker]']
    for c in items:
        a = LINKS_A.match(c[0])
        icon, title, desc = inner(c[1], LINKS_ICON), inner(c[3], LINKS_TITLE), inner(c[4], LINKS_DESC)
        if not a or c[2] != '<div>' or c[5] != '</div>' or c[6] != '</a>' or not (icon and title and desc):
            return None
        if ' ' in icon or ']' in title or ' – ' not in f' – {desc}':
            return None
        out.append(f'> {icon} [{title}]({a[1]}) – {desc}')
    return out


KINDS = {'rules': rules, 'steg': steg, 'farger': farger, 'lydkort': lydkort,
         'kommer': kommer, 'notion': notion, 'lenker': lenker}


def migrate(text, kinds):
    L = text.split('\n')
    out, i, done, left = [], 0, [], []
    while i < len(L):
        m = OPEN.match(L[i])
        if not m:
            out.append(L[i]); i += 1; continue
        tag, depth, j = m[1], 1, i + 1
        while j < len(L):
            if re.match(rf'^<{tag}(\s[^>]*)?>$', L[j]):
                depth += 1
            elif L[j] == f'</{tag}>':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        B = [x for x in L[i:j + 1] if x.strip()]
        new = None
        for name in kinds:
            new = KINDS[name](B)
            if new:
                done.append(name)
                break
        if new:
            out += new
        else:
            left.append(L[i][:60])
            out += L[i:j + 1]
        i = j + 1
    return '\n'.join(out), done, left


def main():
    d = Path(sys.argv[1])
    kinds = list(KINDS)
    if '--only' in sys.argv:
        kinds = sys.argv[sys.argv.index('--only') + 1].split(',')
    for f in sorted(d.glob('*.md')):
        raw = f.read_bytes().decode('utf-8')
        nl = '\r\n' if '\r\n' in raw else '\n'
        new, done, left = migrate(raw.replace('\r\n', '\n'), kinds)
        if done:
            f.write_bytes(new.replace('\n', nl).encode('utf-8'))
        print(f'{f.name}: {len(done)} gjort ({", ".join(done)}); {len(left)} igjen')


if __name__ == '__main__':
    main()
