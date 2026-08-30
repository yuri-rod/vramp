"""Decide o que ceder, sem executar nada.

Separado da execucao de proposito: um governador que so age e impossivel de
testar e de confiar. Aqui entra o estado do mundo e sai um Plan, que pode ser
impresso, revisado, e so entao executado.
"""

from .model import Action, Plan, Priority, Step


def _match(usage, workloads):
    """Casa um processo com a carga declarada. O primeiro que casa ganha, entao
    a ordem da config e a desempatadora: declare a regra mais especifica antes.

    Nao ha fallback: processo que nao casa com nada fica de fora do plano. E o
    padrao seguro, e o motivo esta em plan.build."""
    for w in workloads:
        if w.recognises(usage):
            return w
    return None


def build(need_bytes, usages, workloads, demanding: Priority):
    """Monta o plano para liberar `need_bytes` em favor de `demanding`.

    Regras, em ordem:
      1. So mexe em carga de prioridade ESTRITAMENTE menor que a demandante.
         Empate nao cede: dois jogos nao se matam.
      2. Menor prioridade primeiro; empatando, quem segura mais VRAM.
      3. Para cada uma, usa o degrau MAIS BRANDO que ela suporta.
      4. Carga sem degrau brando, que so sabe morrer, nao entra no plano:
         vai para `blocked` e o humano decide.
      5. Para de planejar assim que o orcamento e atingido.
      6. Processo que nao casa com nenhuma carga declarada NAO e tocado. O pior
         caso vira "deixei de liberar memoria" em vez de "matei trabalho de
         horas", e a segunda falha e cara demais para ser o padrao.
    """
    plan = Plan(need_bytes=need_bytes)
    if need_bytes <= 0:
        return plan

    candidates = []
    for u in usages:
        w = _match(u, workloads)
        if w is None or w.priority >= demanding:
            continue
        candidates.append((w, u))

    candidates.sort(key=lambda pair: (pair[0].priority, -pair[1].bytes_used))

    for w, u in candidates:
        if plan.enough:
            break
        gentle = min(w.steps) if w.steps else Step.KILL
        if gentle is Step.KILL:
            # trabalho caro que nao sabe ceder: relatar, nunca destruir calado
            plan.blocked.append(
                f"{u.name} (pid {u.pid}) segura {u.bytes_used // 1024 // 1024} MB "
                f"e so sabe morrer"
            )
            continue
        plan.actions.append(
            Action(workload=w.name, pid=u.pid, step=gentle, frees_estimate=u.bytes_used)
        )
    return plan
