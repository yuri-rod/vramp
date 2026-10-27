# vramp

Plan GPU memory reclamation using workload identity, priority and the actions
each workload supports.

vramp is a Python library for developers building desktop GPU schedulers. Given
process usage and workload rules, it proposes actions such as unloading a model
or closing an application. It leaves unknown work alone, preserves equal or
higher priorities, and reports kill-only workloads as blocked.

The current implementation contains a model, a planner and a Windows usage
reader. It does not execute actions, unload models, kill processes or run a
daemon. Execution adapters are not implemented.

## Run a synthetic plan

Python 3.10 or later is required. The model and planner use only the standard
library and run without a GPU or external services.

```sh
git clone https://github.com/yuri-rod/vramp.git
cd vramp
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python examples/plan_demo.py
```

Expected output:

```text
YIELD ollama pid=101 estimate=4096 MiB
blocked workloads: 1
estimated freed: 4096 MiB
estimated budget met: True
```

The [example](examples/plan_demo.py) uses synthetic processes on one adapter.
Two processes share the name `ffmpeg.exe`: one is a critical service, the other
is a low-priority batch job. The service is excluded, the kill-only batch job is
reported in `blocked`, and the planner selects the lower-priority model's
`YIELD` step. The unclassified process is excluded too. No action is executed.

## Matching workloads

A rule can combine `name`, `path`, `parent`, `cmdline` and `service`:

```python
from vramp.model import Match, Priority, Step, Workload

live_transcode = Workload(
    "live-transcode",
    Priority.CRITICAL,
    steps=(Step.KILL,),
    match=Match(name=("ffmpeg",), service=True),
)
```

Populated fields combine with AND; alternatives within one field combine with
OR. String fields use case-insensitive substring matching. Paths normalize slash
direction; they are not exact path or directory-boundary checks. `service=True`
requires session 0 and `service=False` requires a known nonzero session. A
missing required signal does not match. Empty rules and empty string patterns
are rejected.

The first matching workload wins. Put specific rules before broad ones. A
workload without an explicit `Match` matches its name against the process name.
Rules describe your policy; process identity alone does not establish that work
can safely be interrupted.

## Planner behavior

[plan.build](src/vramp/plan.py) takes the number of bytes needed, usage records,
workload rules and the demanding workload's priority. It considers strictly
lower priorities first, then larger memory users at the same priority. For each
candidate it picks the first supported step in `YIELD`, `PAUSE`, `CLOSE`, `KILL`
order. Kill-only candidates go into `blocked`, never `actions`.

`Plan.frees` sums estimated memory and `Plan.enough` compares that estimate with
the requested budget. They do not prove memory was released. The estimate uses
the process's entire reported allocation; pausing or unloading may release less
or no memory. A future executor must remeasure after each action and revalidate
process identity before acting.

Supply usage records for one target adapter. The planner does not distinguish
adapter budgets or deduplicate the same process across adapters.

## Windows usage reader

[detect/windows.py](src/vramp/detect/windows.py) reads
`\GPU Process Memory(*)\Dedicated Usage` through PowerShell and obtains names
with `tasklist`. `usage()` returns `Usage` records grouped by process ID and
adapter LUID. It populates PID, name, adapter and bytes, but does not collect
paths, parents, command lines or session IDs. Rules requiring those signals
need caller-supplied metadata.

`parse_counters(text, names)` can parse saved or synthetic counter text on any
platform. It supports decimal commas and ignores malformed, non-finite,
negative and zero samples. Failed commands, missing executables and timeouts
raise exceptions instead of returning an empty successful snapshot. Counter
availability and localization depend on the Windows installation; there is no
Linux detector or live hardware test in this suite.

## Development

```sh
python -m pytest -q
python -m pip install ruff==0.16.5
ruff check src tests examples
ruff format --check src tests examples
```

[Tests](tests) cover compound matching, protected priorities, blocked actions,
counter parsing and detector command failures. They use fixtures and a local
Python subprocess, without querying a GPU or controlling workloads. CI runs
Python 3.10 through 3.13 on Linux and Windows, plus the synthetic example.

For contributions, include a reproducible input and regression test when
changing matching or planning decisions. Keep execution separate from planning.

See [CHANGELOG.md](CHANGELOG.md) for version history. Licensed under [MIT](LICENSE).
