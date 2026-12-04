"""Localisation audit for the DHGE mod folder (read-only).

HOI4 drops every key after the first malformed line of a .yml file (observed 2026-12-03:
DHGE_gsu_l_simp_chinese.yml broke at line 128, all focus names at line 199 showed raw keys).
This script emulates that: keys after the first bad line count as missing.

Usage: python -X utf8 loc_audit.py <mod_dir> <out_dir> [<loc_root> [<hoi4_install_dir>]]
Outputs: loc_breaks.tsv, loc_missing.tsv, summary printed.
"""
import os, re, sys, collections

MOD, OUT = sys.argv[1], sys.argv[2]
LOCROOT = sys.argv[3] if len(sys.argv) > 3 else MOD   # where localisation/ is read from (e.g. the standalone package)
BASEGAME = sys.argv[4] if len(sys.argv) > 4 else None  # optional HOI4 install dir; its localisation/ counts as loaded too
os.makedirs(OUT, exist_ok=True)
KEY_RE = re.compile(r'^\s*([A-Za-z0-9_.\-]+):\d*\s*"(.*)"\s*(#.*)?$')
HDR_RE = re.compile(r'^\s*l_(english|simp_chinese)\s*:\s*$')

def load_lang(lang):
    keys, breaks = {}, []
    roots = [os.path.join(LOCROOT, 'localisation', lang)]
    if BASEGAME:
        roots.append(os.path.join(BASEGAME, 'localisation', lang))
    for dp, _, fns in (w for r in roots for w in os.walk(r)):
        for fn in fns:
            if not fn.endswith('.yml'):
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, LOCROOT).replace(os.sep, '/')
            lines = open(p, encoding='utf-8-sig', errors='replace').read().split('\n')
            broken_at = None
            for i, l in enumerate(lines, 1):
                s = l.strip()
                if not s or s.startswith('#') or HDR_RE.match(l):
                    continue
                m = KEY_RE.match(l)
                if not m:
                    broken_at = i
                    breaks.append((rel, i, s[:80]))
                    break
                keys.setdefault(m.group(1), rel)
            if broken_at:
                pass
    return keys, breaks

def strip_comments(t):
    return re.sub(r'#[^\n]*', '', t)

def blocks(t):
    """yield (name, body) for top-level `name = { ... }` blocks"""
    i, n = 0, len(t)
    while i < n:
        m = re.compile(r'([A-Za-z0-9_.\-]+)\s*=\s*\{').search(t, i)
        if not m:
            return
        depth, j = 1, m.end()
        while j < n and depth:
            c = t[j]
            depth += (c == '{') - (c == '}')
            j += 1
        yield m.group(1), t[m.end():j - 1]
        i = j

def inner_blocks(body):
    return list(blocks(body))

needed = collections.defaultdict(set)   # key -> set(source file)

def need(k, src):
    if k and not k.startswith('"') and not k.isdigit():
        needed[k].add(src)

for dp, _, fns in os.walk(os.path.join(MOD, 'common')):
    for fn in fns:
        if not fn.endswith('.txt'):
            continue
        p = os.path.join(dp, fn)
        rel = os.path.relpath(p, MOD).replace(os.sep, '/')
        t = strip_comments(open(p, encoding='utf-8-sig', errors='replace').read())
        if '/national_focus/' in '/' + rel:
            for m in re.finditer(r'\bfocus\s*=\s*\{[^{}]*?\bid\s*=\s*([A-Za-z0-9_\-]+)', t):
                need(m.group(1), rel)
        elif rel.startswith('common/decisions/categories/'):
            for name, _ in blocks(t):
                need(name, rel)
        elif rel.startswith('common/decisions/'):
            for cat, body in blocks(t):
                for name, _ in inner_blocks(body):
                    need(name, rel)
        elif rel.startswith('common/ideas/'):
            for _, body in blocks(t):                # ideas = { ... }
                for slot, sbody in inner_blocks(body):  # country = { ... }
                    for name, _ in inner_blocks(sbody):
                        if name not in ('modifier', 'allowed', 'allowed_civil_war', 'targeted_modifier', 'research_bonus', 'equipment_bonus', 'on_add', 'on_remove', 'cancel', 'allowed_to_remove', 'available', 'rule', 'visible'):
                            need(name, rel)
        elif rel.startswith('common/dynamic_modifiers/'):
            for name, _ in blocks(t):
                need(name, rel)

# Keys referenced anywhere in common/ and events/ by these fields (added 2026-12-03 after v2.0.1:
# HOI4 shows `<custom_cost_text>_blocked` when the cost cannot be paid; raw keys appeared on NAJ decisions).
REF_RE = re.compile(r'\b(custom_cost_text|custom_effect_tooltip|custom_trigger_tooltip)\s*=\s*([A-Za-z_][A-Za-z0-9_.\-]*)\b')
for sub in ('common', 'events'):
    for dp, _, fns in os.walk(os.path.join(MOD, sub)):
        for fn in fns:
            if not fn.endswith('.txt'):
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, MOD).replace(os.sep, '/')
            t = strip_comments(open(p, encoding='utf-8-sig', errors='replace').read())
            for m in REF_RE.finditer(t):
                need(m.group(2), rel)
                if m.group(1) == 'custom_cost_text':
                    need(m.group(2) + '_blocked', rel)

for dp, _, fns in os.walk(os.path.join(MOD, 'events')):
    for fn in fns:
        if not fn.endswith('.txt'):
            continue
        p = os.path.join(dp, fn)
        rel = os.path.relpath(p, MOD).replace(os.sep, '/')
        t = strip_comments(open(p, encoding='utf-8-sig', errors='replace').read())
        for m in re.finditer(r'\b(title|desc)\s*=\s*([A-Za-z0-9_.\-]+)\s', t):
            if m.group(2) not in ('yes', 'no'):
                need(m.group(2), rel)
        for m in re.finditer(r'\boption\s*=\s*\{\s*name\s*=\s*([A-Za-z0-9_.\-]+)', t):
            need(m.group(1), rel)

summary = []
with open(os.path.join(OUT, 'loc_breaks.tsv'), 'w', encoding='utf-8') as fb, \
     open(os.path.join(OUT, 'loc_missing.tsv'), 'w', encoding='utf-8') as fm:
    fb.write('lang\tfile\tfirst_bad_line\ttext\n')
    fm.write('lang\tkey\tsource_files\n')
    for lang in ('english', 'simp_chinese'):
        keys, breaks = load_lang(lang)
        for rel, i, s in breaks:
            fb.write(f'{lang}\t{rel}\t{i}\t{s}\n')
        miss = [k for k in needed if k not in keys]
        per = collections.Counter()
        for k in sorted(miss):
            srcs = sorted(needed[k])
            fm.write(f'{lang}\t{k}\t{";".join(srcs)}\n')
            for s in srcs:
                per[s] += 1
        summary.append((lang, len(keys), len(breaks), len(miss), per))

for lang, nk, nb, nm, per in summary:
    print(f'== {lang}: keys loaded {nk}, files broken {nb}, needed keys missing {nm}')
    for s, c in per.most_common(40):
        print(f'   {c:5d}  {s}')
print('needed keys total', len(needed))
