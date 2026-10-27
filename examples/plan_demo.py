"""Plan against synthetic process data without querying or controlling a GPU."""

from vramp.model import Match, Priority, Step, Usage, Workload
from vramp.plan import build

MIB = 1024 * 1024

usages = [
    Usage(101, "ollama.exe", "gpu-0", 4096 * MIB),
    Usage(202, "ffmpeg.exe", "gpu-0", 8192 * MIB, session=0),
    Usage(303, "ffmpeg.exe", "gpu-0", 6144 * MIB, session=1),
    Usage(404, "unclassified.exe", "gpu-0", 2048 * MIB),
]
workloads = [
    Workload(
        "live-transcode",
        Priority.CRITICAL,
        (Step.KILL,),
        Match(name=("ffmpeg",), service=True),
    ),
    Workload(
        "batch-encode",
        Priority.SCAVENGER,
        (Step.KILL,),
        Match(name=("ffmpeg",), service=False),
    ),
    Workload("ollama", Priority.BACKGROUND, (Step.YIELD, Step.KILL)),
]

plan = build(2048 * MIB, usages, workloads, Priority.FOREGROUND)
for action in plan.actions:
    print(
        f"{action.step.name} {action.workload} pid={action.pid} "
        f"estimate={action.frees_estimate // MIB} MiB"
    )
print(f"blocked workloads: {len(plan.blocked)}")
print(f"estimated freed: {plan.frees // MIB} MiB")
print(f"estimated budget met: {plan.enough}")
