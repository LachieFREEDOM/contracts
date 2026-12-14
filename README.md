# contracts

Three small contracts that keep an agent fleet honest. Standard library only, no AI in the loop, append-only files you
can read with `cat`.

Author: **LachieFREEDOM** · [cyberfreedom.org](https://cyberfreedom.org) · License: MIT

These are cleaned copies of the contracts I run for my own agent fleet, built to sit next to the
[switchboard](https://github.com/LachieFREEDOM/switchboard) job router. Private configuration, live data and the
connectors to my own tools are not included.


![Contracts: a fixed bug that comes back reopens its lesson and rings the bell](docs/img/img1-hero.png)

![Agent honesty and verification contracts](docs/images/umbrella-agents.jpg)

*Part of the CyberFreedom agent-ops stack alongside [switchboard](https://github.com/LachieFREEDOM/switchboard), [pulse](https://github.com/LachieFREEDOM/pulse), [capacity-governor](https://github.com/LachieFREEDOM/capacity-governor), [sprint](https://github.com/LachieFREEDOM/sprint), and [skills](https://github.com/LachieFREEDOM/skills).*

## Works with / tested on

- **Harness-agnostic:** anything that can append a line to a file or run a Python script can use it, for example a Grok Bot agent, OpenClaw, Claude Code, Codex, cron or a plain script.
- **Tested on:** Debian GNU/Linux 13 (x86_64) with Python 3.13.5.
- **Author-reported use:** behind a Grok Bot agent fleet alongside the [Switchboard router](https://github.com/LachieFREEDOM/switchboard).

## The three contracts

![A failure that repeats gets one lesson, not a new ticket each time](docs/img/img2-timeout.png)


| Contract | Rule | Module |
| --- | --- | --- |
| Status | The final nonblank line is an `SB-STATUS` footer. Only `COMPLETE` passes the footer check. | `contracts/status.py` |
| Lessons | Callers log problems by category and can record cause, fix and prevention. A recurrence on a fixed lesson reopens it and triggers the notifier. | `contracts/lessons.py` |
| Promises | Callers record a promise with an owner and due time and can supply an evidence string when closing it. | `contracts/promises.py` |

## Why

The status checker validates the reported footer. The two ledgers keep an append-only history of the problems and
promises callers record.

## Quickstart

Use Python 3.13 on Linux or macOS (`fcntl` file locks). The CLI uses the standard library.

```sh
git clone https://github.com/LachieFREEDOM/contracts
cd contracts

(
    set -eu
    demo=$(mktemp -d)
    trap 'rm -rf "$demo"' EXIT
    export LESSONS_STORE="$demo/lessons.jsonl" PROMISES_LEDGER="$demo/promises.jsonl" PROMISES_TZ=UTC

    # PARTIAL is expected to exit 1. Keep going only on that exit code.
    status=0
    printf '%s\n' 'SB-STATUS: PARTIAL — 3 of 5 files done' | python3 -m contracts.status - || status=$?
    test "$status" -eq 1
    printf '%s\n' 'SB-STATUS: COMPLETE — all checks passed' | python3 -m contracts.status -

    python3 -m contracts.lessons add --bot builder --ref job-12 --category timeout --what "ran out of wall time"
    python3 -m contracts.lessons fix L-0001 --fix "raised the limit" --prevention "alert at 80% of the limit"
    python3 -m contracts.lessons add --bot builder --ref job-19 --category timeout --what "timed out again"
    python3 -m contracts.lessons stats

    promise=$(python3 -m contracts.promises add --local-only --owner builder --what "ship the report" --due 2000-01-01T00:00)
    id=$(printf '%s\n' "$promise" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
    python3 -m contracts.promises list --overdue
    python3 -m contracts.promises done "$id" --local-only --evidence "report.pdf"
)
```

Expect a `PARTIAL` check followed by a `COMPLETE` check, a recurrence alert for `L-0001`, and a promise
that is overdue before it is closed. The demo uses a past due date and isolated ledgers so it can be repeated.

### Lessons details

- A lesson is keyed by `category` plus an optional `subject`, so unrelated problems in one category stay separate.
- Every change appends the full record again with `rev+1`. Nothing is rewritten or deleted.
- A recurrence on a lesson marked `fixed` reopens it and calls the notifier. The default notifier prints to stderr;
  pass `notifier=fn(title, lines)` to `lessons.add` to page a person or a chat channel.

### Promises details

![A promise that moves keeps its reason and its due date](docs/img/img3-deadline.png)


- The ledger reuses the same ID for the same normalized owner, text and due time.
- `redate` moves a due time but must carry a note saying why the new date is realistic, and keeps the old one.
- `done --evidence "report.pdf"` records the supplied string as evidence. The CLI closes the promise without opening the file.
- Optional tracker hook: set `PROMISES_FILER` to an executable and it is called as `add <id> <owner> <due> <what> <ref>`
  and `done <id> <tracker-ref-json>`. The ledger records the promise or closure before invoking the tracker. It stores
  the add hook's JSON and records successful closure calls with `tracker_done: true`. An unrecorded hook outcome can be
  retried by repeating the command. Use the promise ID or tracker reference to deduplicate deliveries on the tracker side.
- A sample closure event in the ledger has fields like `{"id":"<promise-id>","done":true,"completed":"2026-12-11T00:00:00+00:00","evidence":"report.pdf"}`.
- The default ledger is `state/promises.jsonl`. Override it with `PROMISES_LEDGER` and set `PROMISES_TZ` for naive due times (default UTC).

## With Switchboard

![Every job ends with an explicit status receipt](docs/img/img4-complete.png)


Produce a final line of the form `SB-STATUS: <COMPLETE|PARTIAL|BLOCKED|FAILED> — <reason>`. Contracts uses
Switchboard's parser behavior, including its tolerance for case, Markdown decoration and alternate separators.
The checker matches only the final nonblank line. A plain `STATUS:` prefix or a footer split across lines yields `unverified`.
`python3 -m contracts.status RESULT.md` prints the check verdict and a canonical footer. The checker exits 0 for
`COMPLETE` and 1 for any other input verdict, emitting `FAILED` for unverified input. The check validates the footer
syntax and label. Use Switchboard's final job status for routing decisions, since the worker also considers execution
and can check delivery and artifact metadata.

### Offline job-to-receipt example

From the Contracts checkout, set `SWITCHBOARD` and `PULSE` to the absolute paths of the other two local checkouts.
The example runs a script job on Linux, checks its result with Contracts and records a Pulse receipt. The demo maps
the `contracts-demo` job to the `hourly-sync` item in Pulse's example configuration.

```bash
(
    set -euo pipefail
    SB_ROOT=$(mktemp -d)
    export SB_ROOT SB_NO_ENSURE=1
    trap 'rm -rf "$SB_ROOT"' EXIT
    cp "$SWITCHBOARD/policy.example.json" "$SB_ROOT/policy.json"
    cp "$SWITCHBOARD/agents.example.json" "$SB_ROOT/agents.json"

    id=$("$SWITCHBOARD/bin/sb" submit --kind file --backend script --from smoke --label contracts-demo \
        --prompt "Print a demo receipt" --cmd 'printf "%s\n" "SB-STATUS: COMPLETE — demo script ran"')
    PYTHONPATH="$SWITCHBOARD" python3 - "$id" <<'PY'
import sys
from sb.core import Worker

worker = Worker()
raise SystemExit(0 if worker.execute(worker.store.read(sys.argv[1])) == "done" else 1)
PY
    "$SWITCHBOARD/bin/sb" result "$id" > "$SB_ROOT/RESULT.md"
    python3 -m contracts.status "$SB_ROOT/RESULT.md"
    cp "$PULSE/pulse.example.json" "$SB_ROOT/pulse.json"
    python3 "$PULSE/pulse.py" receipt hourly-sync --config "$SB_ROOT/pulse.json" --from-result "$SB_ROOT/RESULT.md"
)
```

Expect `ok: COMPLETE demo script ran`, a `COMPLETE` footer and a Pulse receipt with `"ok": true`.

### Map notifications to lessons

`reliability.notify_cmd` substitutes the job ID for `{id}`. The hook may also run for successful jobs when
`done_wake` is enabled. A wrapper can read the persisted job metadata, filter on final status and map the job label
to the Lessons bot. Save the example as `contracts_notify.py` and configure the worker's Python environment and
`PYTHONPATH` so it can import both checkouts. Set `LESSONS_STORE` to the intended ledger path.
An example policy value for `notify_cmd` is `["python3", "/path/to/contracts_notify.py", "{id}"]`.

```python
import sys
from contracts import lessons
from sb.completion import NOT_OK
from sb.core import Store

job = Store().read(sys.argv[1])
bot = {"contracts-demo": "builder"}.get(job["label"])
if bot and job["status"] in NOT_OK:
    footer = job.get("sb_status") or {}
    lessons.add(
        bot=bot,
        ref=job["id"],
        category=footer.get("category") or job["status"],
        what=f'{job["status"]}: {footer.get("reason") or "no recorded reason"}',
    )
```

When a partial result contains a new commitment, a caller can file it with `contracts.promises add`. To track the
commitment in [Pulse](https://github.com/LachieFREEDOM/pulse), configure the item and map receipts to its ID in your
integration.

## Tests

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m pytest -q tests
```

These are the commands in the GitHub Actions workflow, verified locally with Python 3.13.5.
CI runs on every push: [![CI](https://github.com/LachieFREEDOM/contracts/actions/workflows/ci.yml/badge.svg)](https://github.com/LachieFREEDOM/contracts/actions/workflows/ci.yml)

## What is not included

My live lessons register, promise ledger and the connectors that mirror them into my own tools. Those are private; the
formats are fully described above.
