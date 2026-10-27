"""Read Windows dedicated GPU-memory counters by process and adapter.

    pid_17112_luid_0x00000000_0x00013274_phys_0

The parser also accepts synthetic counter output for tests on other platforms.
"""

import math
import re
import subprocess

from ..model import Usage

_INSTANCE = re.compile(
    r"pid_(?P<pid>\d+)_luid_(?P<hi>0x[0-9a-fA-F]+)_(?P<lo>0x[0-9a-fA-F]+)_phys_\d+"
)

_PS = (
    "(Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage' -EA Stop)"
    '.CounterSamples | ForEach-Object { "$($_.InstanceName)=$($_.CookedValue)" }'
)


def _run(args, timeout=30):
    return subprocess.run(  # noqa: S603 - argv fixo, sem shell
        args, capture_output=True, text=True, timeout=timeout, check=True
    ).stdout


def parse_counters(text, names):
    """Agrega o contador bruto por (pid, adaptador). Separado para poder testar
    sem Windows."""
    totals = {}
    for line in text.splitlines():
        raw, _, value = line.strip().rpartition("=")
        m = _INSTANCE.fullmatch(raw)
        if not m:
            continue
        try:
            # o PowerShell usa a virgula decimal em locale pt-BR
            used = float(value.replace(",", "."))
        except ValueError:
            continue
        if not math.isfinite(used) or used <= 0:
            continue
        pid = int(m.group("pid"))
        adapter = f"{m.group('hi')}_{m.group('lo')}"
        # o mesmo pid aparece uma vez por adaptador fisico
        totals[(pid, adapter)] = totals.get((pid, adapter), 0.0) + used
    return [
        Usage(pid=pid, name=names.get(pid, "?"), adapter=adapter, bytes_used=int(used))
        for (pid, adapter), used in totals.items()
        if used > 0
    ]


def process_names():
    names = {}
    for line in _run(["tasklist", "/fo", "csv", "/nh"]).splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[1].isdigit():
            names[int(parts[1])] = parts[0]
    return names


def usage():
    return parse_counters(_run(["powershell", "-NoProfile", "-Command", _PS]), process_names())
