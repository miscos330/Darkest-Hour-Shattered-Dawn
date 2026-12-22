"""Summarise, compare and gate HOI4 error.log files.

  python -I -X utf8 hoi4_log.py summary <error.log> [--out summary.json] [--grep TEXT ...]
  python -I -X utf8 hoi4_log.py diff <baseline error.log> <candidate error.log> [--out diff.json]
  python -I -X utf8 hoi4_log.py check <error.log> [--allowlist startup_log_allowlist.json] [--out report.json] [--startup-only]
                                      [--game-log game.log]

Lines look like "[18:06:14][1936.01.01.12]: message", optionally with a "[file.cpp:N]" bracket after the
date. The brackets are removed; the rest of the line is the comparison key, so the same error at the same
file:line counts as one key.

check: every [no_game_date] line (phase "startup") must fully match an allowlist entry and no entry may match
more lines than its max_count. The phase comes from the date alone, so a [no_game_date] line written at the
main menu after quitting a game counts as a startup line too; the verdict therefore says "[no_game_date]
lines", not "startup lines". An entry with min_count must match at least that many lines: lines that every
launch writes prove the log is complete (the DH font block early on, the two DHGE context_type errors at
the very end of script loading), so an empty or cut-off log is an ERROR, not a PASS. The allowlist's
load_complete names a [no_game_date] line in game.log (default: the game.log next to the error.log,
or --game-log) that the engine writes only after all startup script loading: without it the game died
or the copy was cut during loading, which is an ERROR too. --game-log with an allowlist that has no
load_complete is an ERROR: the caller asked for a load check the allowlist cannot make. Any other prefixed line (a game date, or
no date at all) is a runtime line and fails unless a phase "runtime" entry allows it; --startup-only
ignores runtime lines. A line without a prefix continues the previous line and takes its phase. The
first stdout line is the verdict. The JSON runtime list samples the first 500 lines for compatibility.
runtime_failing and unmatched contain all unmatched runtime and startup lines, respectively, even
when --startup-only ignores runtime failures. Matched entries exceeding their quota stay in over_max.
Exit 0 = PASS, 1 = FAIL, 2 = ERROR: the check could not run (missing log, bad allowlist) or the log is
empty or incomplete (an entry below its min_count, or no load_complete line).
"""
import argparse, collections, json, os, re, sys

PREFIX = re.compile(r'^\[\d\d:\d\d:\d\d\]((?:\[[^\]\n]*\]){0,2}):\s?')
BRACKET = re.compile(r'\[([^\]]*)\]')
GAME_DATE = re.compile(r'^\d{1,4}\.\d{1,2}\.\d{1,2}(?:\.\d{1,2})?$')
ADDR = re.compile(r'0x[0-9a-fA-F]{6,}')
SRC = re.compile(r'^((?:common|events|history|interface|gfx|localisation|map|portraits|music|sound)/[^:\s]+)')

DEFAULT_ALLOWLIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'startup_log_allowlist.json')
OWNERS = ('DH base', 'other mod', 'DHGE known', 'engine')
PHASES = ('startup', 'runtime')
LIST_CAP = 500   # Only the mixed runtime sample is capped.


class CheckError(Exception):
    pass


def split_line(line):
    """Return (has_prefix, date, message); date is 'no_game_date', a game date, or None."""
    m = PREFIX.match(line)
    if not m:
        return False, None, line
    date = None
    for b in BRACKET.findall(m.group(1)):
        if b == 'no_game_date' or GAME_DATE.match(b):
            date = b
    return True, date, line[m.end():]


def keys(path):
    c = collections.Counter()
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            line = line.rstrip('\r\n')
            if not line.strip():
                continue
            c[ADDR.sub('0x?', split_line(line)[2])] += 1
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


def load_allowlist(path):
    return load_config(path)[0]


def _load_marker(data, path):
    lc = data.get('load_complete')
    if lc is None:
        return None
    where = f'allowlist {path}: load_complete'
    if not isinstance(lc, dict):
        raise CheckError(f'{where}: not an object')
    f = lc.get('file')
    if not isinstance(f, str) or not f or os.path.basename(f) != f:
        raise CheckError(f'{where}: file must be a plain file name next to the error.log')
    if not isinstance(lc.get('reason'), str) or not lc['reason'].strip():
        raise CheckError(f'{where}: reason is required')
    if not isinstance(lc.get('regex'), str) or not lc['regex']:
        raise CheckError(f'{where}: regex is required')
    try:
        rx = re.compile(lc['regex'])
    except re.error as err:
        raise CheckError(f'{where}: bad regex: {err}')
    return {'file': f, 'regex': lc['regex'], 'rx': rx}


def load_config(path):
    """Return (entries, load_complete marker or None)."""
    try:
        with open(path, encoding='utf-8-sig') as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        raise CheckError(f'cannot read allowlist {path}: {e}')
    entries = data.get('entries') if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise CheckError(f'allowlist {path}: "entries" must be a non-empty list')
    out, seen = [], set()
    for i, e in enumerate(entries):
        where = f'allowlist entry {i}'
        if not isinstance(e, dict):
            raise CheckError(f'{where}: not an object')
        eid = e.get('id') or f'entry_{i}'
        where = f'allowlist entry {i} ({eid})'
        if eid in seen:
            raise CheckError(f'{where}: duplicate id')
        seen.add(eid)
        mc = e.get('max_count')
        if isinstance(mc, bool) or not isinstance(mc, int) or mc < 0:
            raise CheckError(f'{where}: max_count must be an integer >= 0')
        mn = e.get('min_count', 0)
        if isinstance(mn, bool) or not isinstance(mn, int) or mn < 0 or mn > mc:
            raise CheckError(f'{where}: min_count must be an integer between 0 and max_count')
        if not isinstance(e.get('reason'), str) or not e['reason'].strip():
            raise CheckError(f'{where}: reason is required')
        if e.get('owner') not in OWNERS:
            raise CheckError(f'{where}: owner must be one of {", ".join(OWNERS)}')
        phase = e.get('phase', 'startup')
        if phase not in PHASES:
            raise CheckError(f'{where}: phase must be one of {", ".join(PHASES)}')
        if not isinstance(e.get('regex'), str) or not e['regex']:
            raise CheckError(f'{where}: regex is required')
        try:
            rx = re.compile(e['regex'])
        except re.error as err:
            raise CheckError(f'{where}: bad regex: {err}')
        out.append({'id': eid, 'rx': rx, 'min_count': mn, 'max_count': mc, 'owner': e['owner'], 'phase': phase})
    return out, _load_marker(data, path)


def read_log(path):
    """Yield (line_no, phase, date, message) for every non-blank line."""
    try:
        f = open(path, encoding='utf-8-sig', errors='replace')
    except OSError as e:
        raise CheckError(f'cannot read log {path}: {e}')
    phase, date = 'startup', 'no_game_date'
    with f:
        for no, line in enumerate(f, 1):
            line = line.rstrip()
            if not line:
                continue
            has_prefix, d, msg = split_line(line)
            if has_prefix:
                date = d
                phase = 'startup' if d == 'no_game_date' else 'runtime'
            yield no, phase, date, msg


def find_marker(marker, log, game_log=None):
    """Look for the load_complete line: status found (with its line number), missing, or no_file."""
    path = os.path.abspath(game_log or os.path.join(os.path.dirname(os.path.abspath(log)), marker['file']))
    res = {'file': path, 'name': marker['file'], 'regex': marker['regex'], 'status': 'no_file', 'line': None}
    if not os.path.isfile(path):
        return res
    res['status'] = 'missing'
    for no, phase, _date, msg in read_log(path):
        if phase == 'startup' and marker['rx'].fullmatch(msg):
            res.update(status='found', line=no)
            break
    return res


def check(log, allowlist, startup_only=False, game_log=None):
    entries, marker = load_config(allowlist)
    if game_log and not marker:
        raise CheckError(f'--game-log given, but allowlist {allowlist} has no load_complete to look for in it')
    counts = collections.Counter()
    unmatched, runtime, runtime_failing = [], [], []
    lines = {'startup': 0, 'runtime': 0}
    for no, phase, date, msg in read_log(log):
        lines[phase] += 1
        hit = next((e for e in entries if e['phase'] == phase and e['rx'].fullmatch(msg)), None)
        if hit:
            counts[hit['id']] += 1
        if phase == 'runtime':
            if not hit or len(runtime) < LIST_CAP:
                record = {'line': no, 'date': date, 'text': msg, 'allowed_by': hit['id'] if hit else None}
                if not hit:
                    runtime_failing.append(record)
                if len(runtime) < LIST_CAP:
                    runtime.append(record)
        elif not hit:
            unmatched.append({'line': no, 'text': msg})
    n_unmatched, n_runtime_bad = len(unmatched), len(runtime_failing)
    over = [{'id': e['id'], 'owner': e['owner'], 'count': counts[e['id']], 'max_count': e['max_count']}
            for e in entries if counts[e['id']] > e['max_count']]
    under = [{'id': e['id'], 'owner': e['owner'], 'count': counts[e['id']], 'min_count': e['min_count']}
             for e in entries if counts[e['id']] < e['min_count']]
    loaded = find_marker(marker, log, game_log) if marker else None
    unfinished = loaded is not None and loaded['status'] != 'found'
    incomplete = bool(under) or unfinished
    ok = not incomplete and not n_unmatched and not over and (startup_only or not n_runtime_bad)
    name = os.path.basename(os.path.dirname(os.path.abspath(log))) + '/' + os.path.basename(log)
    ignored = ' (ignored, --startup-only)' if startup_only and lines['runtime'] else ''
    if incomplete:
        why = []
        if under:
            why.append('log looks empty' if not lines['startup'] and not lines['runtime'] else 'log looks cut off')
        if loaded is not None and loaded['status'] == 'missing':
            why.append(f'startup did not finish: no "{loaded["regex"]}" line in {loaded["name"]}')
        elif loaded is not None and loaded['status'] == 'no_file':
            why.append(f'cannot confirm startup finished: no {loaded["name"]} next to the log')
        below = ''
        if under:
            below = '; below min_count: ' + ', '.join(f'{u["id"]} {u["count"]} < {u["min_count"]}' for u in under)
        verdict = (f'ERROR log check {name}: {"; ".join(why)} ({lines["startup"]} [no_game_date] lines, '
                   f'{lines["runtime"]} runtime lines{below})')
    elif ok:
        verdict = (f'PASS log check {name}: {lines["startup"]} [no_game_date] lines all allowlisted, '
                   f'{lines["runtime"]} runtime lines{ignored}')
    else:
        verdict = (f'FAIL log check {name}: {n_unmatched} unmatched [no_game_date] lines, {len(over)} entries over max_count, '
                   f'{n_runtime_bad} runtime lines not allowed{ignored}')
    return {'verdict': verdict, 'ok': ok, 'incomplete': incomplete, 'log': os.path.abspath(log), 'allowlist': os.path.abspath(allowlist),
            'startup_only': startup_only, 'startup_lines': lines['startup'], 'runtime_lines': lines['runtime'],
            'unmatched_count': n_unmatched, 'runtime_failing_count': n_runtime_bad,
            'entries': [{'id': e['id'], 'owner': e['owner'], 'phase': e['phase'], 'count': counts[e['id']],
                         'min_count': e['min_count'], 'max_count': e['max_count']} for e in entries],
            'load_complete': loaded, 'under_min': under, 'over_max': over, 'unmatched': unmatched,
            'runtime': runtime, 'runtime_failing': runtime_failing}


def run_check(a):
    try:
        res = check(a.log, a.allowlist, a.startup_only, a.game_log)
    except CheckError as e:
        print(f'ERROR log check could not run: {e}')
        return 2
    if a.out:
        with open(a.out, 'w', encoding='utf-8') as f:
            f.write(json.dumps(res, ensure_ascii=False, indent=1))
    print(res['verdict'])
    has_lines = res['startup_lines'] or res['runtime_lines']
    for u in res['under_min']:
        # A partial count is not the same story as an empty log: say which one it is.
        if u['count']:
            note = ' (partly there: cut off inside this block, or the engine now writes fewer of these lines)'
        elif has_lines:
            note = ' (absent: cut off before it, or its cause was fixed; then lower min_count)'
        else:
            note = ''
        print(f'  under min_count {u["id"]} ({u["owner"]}): {u["count"]} < {u["min_count"]}{note}')
    lc = res['load_complete']
    if lc and lc['status'] == 'missing':
        print(f'  load marker missing: no "{lc["regex"]}" [no_game_date] line in {lc["file"]}')
    elif lc and lc['status'] == 'no_file':
        print(f'  load marker not checked: {lc["file"]} not found (pass --game-log)')
    for o in res['over_max']:
        print(f'  over max_count  {o["id"]} ({o["owner"]}): {o["count"]} > {o["max_count"]}')
    for u in res['unmatched'][:40]:
        print(f'  unmatched  line {u["line"]}: {u["text"]}')
    if res['unmatched_count'] > 40:
        print(f'  ... {res["unmatched_count"] - 40} more unmatched lines')
    if not a.startup_only:
        for r in res['runtime_failing'][:40]:
            print(f'  runtime    line {r["line"]} [{r["date"]}]: {r["text"]}')
        if res['runtime_failing_count'] > 40:
            print(f'  ... {res["runtime_failing_count"] - 40} more runtime lines')
    if res['incomplete']:
        return 2
    return 0 if res['ok'] else 1


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest='cmd', required=True)
    p1 = s.add_parser('summary'); p1.add_argument('log'); p1.add_argument('--grep', nargs='*'); p1.add_argument('--out')
    p2 = s.add_parser('diff'); p2.add_argument('base'); p2.add_argument('cand'); p2.add_argument('--out')
    p3 = s.add_parser('check'); p3.add_argument('log'); p3.add_argument('--allowlist', default=DEFAULT_ALLOWLIST)
    p3.add_argument('--out'); p3.add_argument('--startup-only', action='store_true')
    p3.add_argument('--game-log', help='game.log holding the load_complete line (default: next to the error.log)')
    a = p.parse_args()
    if a.cmd == 'check':
        return run_check(a)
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
