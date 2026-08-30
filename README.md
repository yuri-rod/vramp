# vramp

A VRAM governor for a desktop GPU. When something important needs memory, vramp
makes lower-priority work **yield** it, and only kills as a last resort.

Games, Ollama, ComfyUI, llama.cpp, Blender and a transcode all want the same
consumer GPU. The datacenter answer to this is a Kubernetes scheduler, which is
not a thing you run on your desktop. The desktop answer, so far, has been a
kill list.

A kill list is a blunt instrument, and this README is mostly about why.

## The idea

Two things are true at once and a list can express neither:

- **Priority is not the same as capability.** A transcode may outrank a game and
  still have no way to give memory back. An Ollama model may outrank nothing and
  unload cleanly in a second.
- **Identity is not the executable name.** More on that below, because it is the
  case that shaped the whole design.

So vramp models a workload as a priority plus a ladder of what it can actually
do, and picks the gentlest rung that frees enough:

```
YIELD → PAUSE → CLOSE → KILL
```

Ollama unloads a model through its API and the server stays up. ComfyUI frees
memory through its endpoint. A browser closes gracefully. Killing is the rung of
last resort, not the mechanism.

After each rung vramp measures again, because per-process VRAM accounting is
approximate (see Accuracy), and stops as soon as the budget is met.

## The ffmpeg problem

This is the case worth reading even if you never run vramp.

On a real machine there can be two `ffmpeg.exe` processes at the same time:

```
C:\Program Files\Jellyfin\Server\ffmpeg.exe          the family is watching, right now
C:\Users\me\AppData\...\WinGet\Links\ffmpeg.exe      a batch re-encode, restartable
```

Same process name. Opposite priorities. One of them must never be touched while
someone is watching; the other should absolutely step aside for a game.

Now put that against how a kill-list tool decides. Tools in this space, including
[gpu-game-guard](https://github.com/yuri-rod/gpu-game-guard), match on process
name and protect a list of names. `jellyfin` on that list does not protect the
transcode, because the process holding the VRAM is not `jellyfin.exe` — it is the
`ffmpeg.exe` that Jellyfin spawned. The protection lands on the wrong process and
the family's stream dies when someone launches a game.

That is not a bug you fix by adding `ffmpeg` to the list, because that also
protects the batch job that should have yielded. There is no name-based answer.

**vramp's answer** is a matcher that combines signals, so you can describe your
actual situation:

```python
Workload("jellyfin-transcode", Priority.CRITICAL,
         steps=(Step.KILL,),
         match=Match(name=("ffmpeg",), service=True))

Workload("batch-encode", Priority.SCAVENGER,
         steps=(Step.KILL,),
         match=Match(name=("ffmpeg",), path=(r"\WinGet\Links",)))
```

`name`, `path`, `parent`, `cmdline` and `service` combine with AND. Of these,
`service=True` is the sturdiest discriminator on Windows: a media server runs as
a service in session 0, your own batch job runs in your interactive session, and
that boundary is enforced by the OS rather than by a string that changes when
the app updates.

A signal the detector could not collect never matches. A poorer detector
therefore produces fewer matches, never wrong ones.

### The deeper limit, stated plainly

None of these signals answer the question that actually matters, which is
**"is this work replaceable?"** A batch encode can be restarted tomorrow. A live
stream cannot, because someone is watching now. No process attribute carries
that.

So vramp does two things instead of pretending:

- **Unclassified work is never touched.** The worst case becomes "failed to free
  memory", not "destroyed hours of work". This is the opposite of a kill-list
  default, where anything not on the protect list is fair game.
- **Work that can only die is reported, not executed.** If the only way to hit
  the budget is to kill something expensive that has no yield path, vramp puts it
  in `blocked` and hands you the decision.

## Accuracy

Per-process VRAM is approximate, and vramp is built around that rather than
around a number it wishes were exact.

`nvidia-smi --query-compute-apps=used_gpu_memory` returns `[N/A]` on Windows with
the WDDM driver, which is every consumer card. Verified on an RTX 3060, driver
616.56. vramp reads the same performance counter Task Manager uses,
`\GPU Process Memory(*)\Dedicated Usage`, whose instance name carries the pid and
the adapter LUID.

Summing that per process overshoots the adapter total that `nvidia-smi` reports
by roughly 4% on a real machine, because shared allocations are attributed to
more than one process. Hence: act one rung at a time, re-measure, stop at the
budget.

## Status

Early. The model, the planner and the Windows detector exist and are tested. The
adapters that perform the yielding, and the daemon that watches pressure, are
next.

## License

MIT. See [LICENSE](LICENSE).
