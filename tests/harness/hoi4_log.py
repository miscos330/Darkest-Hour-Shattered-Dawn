"""Summarise and compare HOI4 error.log files.

  python -I -X utf8 hoi4_log.py summary <error.log> [--out summary.json] [--grep TEXT ...]
  python -I -X utf8 hoi4_log.py diff <baseline error.log> <candidate error.log> [--out diff.json]

Lines look like "[18:06:14][1936.01.01.12]: message". The time and game-date brackets are removed;
the rest of the line is the comparison key, so the same error at the same file:line counts as one key.
"""
import argparse, collections, json, re, sys

PREFIX = re.compile(r'^\[\d\d:\d\d:\d\d\]\[[^\]]*\]:\s?')
ADDR = re.compile(r'0x[0-9a-fA-F]{6,}')
SRC = re.compile(r'^((?:common|events|history|interface|gfx|localisation|map|portraits|music|sound)/[^:\s]+)')


def keys(path):
    c = collections.Counter()
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.rstrip('\r\n')
            if not line.strip():
                continue
            c[ADDR.sub('0x?', PREFIX.sub('', line))] += 1
    return c


def by_file(c):
    out = collections.Counter()
    for k, n in c.items():
        m = SRC.match(k)
        out[m.group(1) if m else '(engine/other)'] += n
    return out


def summary(a):
    c = keys(a.log)
    res = {'log': a.log, 'lines': sum(c.values()), 'distinct': len(c),
           'top_files': by_file(c).most_common(25), 'top_messages': c.most_common(40)}
    if a.grep:
        res['grep'] = {g: sorted(((k, n) for k, n in c.items() if g in k), key=lambda x: -x[1]) for g in a.grep}
    return res


def diff(a):
    b, c = keys(a.base), keys(a.cand)
    new = {k: n for k, n in c.items() if k not in b}
    grew = {k: (b[k], n) for k, n in c.items() if k in b and n > b[k]}
    gone = {k: n for k, n in b.items() if k not in c}
    return {'base': a.base, 'cand': a.cand,
            'base_lines': sum(b.values()), 'cand_lines': sum(c.values()),
            'new_distinct': len(new), 'new_lines': sum(new.values()),
            'new_by_file': by_file(collections.Counter(new)).most_common(40),
            'new': sorted(new.items(), key=lambda x: -x[1])[:300],
            'grew': sorted(grew.items(), key=lambda x: -(x[1][1] - x[1][0]))[:100],
            'gone_distinct': len(gone)}


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest='cmd', required=True)
    p1 = s.add_parser('summary'); p1.add_argument('log'); p1.add_argument('--grep', nargs='*'); p1.add_argument('--out')
    p2 = s.add_parser('diff'); p2.add_argument('base'); p2.add_argument('cand'); p2.add_argument('--out')
    a = p.parse_args()
    res = summary(a) if a.cmd == 'summary' else diff(a)
    text = json.dumps(res, ensure_ascii=False, indent=1)
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(text)
    brief = {k: v for k, v in res.items() if not isinstance(v, (list, dict))}
    print(json.dumps(brief, ensure_ascii=False))
    for k in ('new_by_file', 'top_files'):
        for f, n in res.get(k, [])[:15]:
            print(f'  {n:7d}  {f}')


if __name__ == '__main__':
    sys.exit(main())
