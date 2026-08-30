"""VRAM por processo no Windows.

nvidia-smi NAO serve aqui: com o driver em modo WDDM, que e o de toda placa de
consumo, `--query-compute-apps=used_gpu_memory` devolve [N/A]. Verificado numa
RTX 3060 com driver 616.56.

O caminho que funciona e o contador de performance que o proprio Gerenciador de
Tarefas usa. O nome da instancia carrega o pid e o LUID do adaptador:

    pid_17112_luid_0x00000000_0x00013274_phys_0

Aviso de precisao: a soma por processo passa do total que o nvidia-smi reporta,
medido em ~4% numa maquina real. Alocacao compartilhada aparece atribuida a mais
de um processo. Por isso o planejador remede entre os degraus em vez de calcular
o despejo inteiro de uma vez.
"""

import re
import subprocess

from ..model import Usage

_INSTANCE = re.compile(
    r"pid_(?P<pid>\d+)_luid_(?P<hi>0x[0-9a-fA-F]+)_(?P<lo>0x[0-9a-fA-F]+)_phys_\d+"
)

_PS = (
    "(Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage' -EA SilentlyContinue)"
    '.CounterSamples | ForEach-Object { "$($_.InstanceName)=$($_.CookedValue)" }'
)


def _run(args, timeout=30):
    return subprocess.run(  # noqa: S603 - argv fixo, sem shell
        args, capture_output=True, text=True, timeout=timeout, check=False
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
