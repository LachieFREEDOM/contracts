#!/usr/bin/env python3
"""Check the final Switchboard footer, SB-STATUS: <COMPLETE|PARTIAL|BLOCKED|FAILED> — <reason>.

Reads a file or stdin and exits 0 only for a valid COMPLETE footer.
The checker emits FAILED for an unverified input.

  status.py RESULT.md
  printf '%s\n' 'SB-STATUS: PARTIAL — 3 of 5 done' | status.py -
"""
import re
import sys

LABELS = ('COMPLETE', 'PARTIAL', 'BLOCKED', 'FAILED')
# Match Switchboard's sb/completion.py parser, including its formatting tolerance.
STATUS_RE = re.compile(r"^[\s>*_`#-]*SB-STATUS:?[\s*_`]*(COMPLETE|PARTIAL|BLOCKED|FAILED)\b[\s*_`]*(?:[—–:-]+\s*)?(.*)$",
                       re.I | re.M)


def parse(text):
    """Return (label, reason) from the final SB-STATUS line, or (None, None)."""
    lines = (text or '').rstrip().splitlines()
    match = STATUS_RE.fullmatch(lines[-1]) if lines else None
    if match is None:
        return None, None
    label, reason = match.groups()
    return label.upper(), reason.strip().strip("*_`").strip()[:300]


def verdict(text):
    """('ok'|'not_ok'|'unverified', label, reason). A missing line is 'unverified', never 'ok'."""
    label, reason = parse(text)
    if label is None:
        return 'unverified', None, 'no SB-STATUS line in the result'
    return ('ok' if label == 'COMPLETE' else 'not_ok'), label, reason


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == '-':
        text = sys.stdin.read()
    else:
        with open(argv[0], encoding='utf-8') as result:
            text = result.read()
    state, label, reason = verdict(text)
    print(f'{state}: {label or "NONE"} {reason or ""}'.strip())
    footer_label = label or 'FAILED'
    footer_reason = ' '.join(reason.splitlines()) or footer_label.lower()
    print(f'SB-STATUS: {footer_label} — {footer_reason}')
    return 0 if state == 'ok' else 1


if __name__ == '__main__':
    sys.exit(main())
