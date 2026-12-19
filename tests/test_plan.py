from vramp.model import Match, Priority, Step, Usage, Workload
from vramp.plan import build

MB = 1024 * 1024


def use(pid, name, mb, adapter="0x0_0x1"):
    return Usage(pid=pid, name=name, adapter=adapter, bytes_used=mb * MB)


OLLAMA = Workload("ollama", Priority.BACKGROUND, (Step.YIELD, Step.KILL))
COMFY = Workload(
    "comfyui", Priority.BACKGROUND, (Step.YIELD, Step.KILL), Match(name=("python",))
)
FFMPEG = Workload("jellyfin", Priority.CRITICAL, (Step.KILL,), Match(name=("ffmpeg",)))
GAME = Workload("game", Priority.FOREGROUND, (Step.KILL,), Match(name=("game.exe",)))


def test_nao_faz_nada_quando_nao_falta_memoria():
    plan = build(0, [use(1, "ollama.exe", 4000)], [OLLAMA], Priority.FOREGROUND)
    assert plan.actions == []
    assert plan.enough


def test_usa_o_degrau_mais_brando_que_a_carga_suporta():
    plan = build(1000 * MB, [use(1, "ollama.exe", 4000)], [OLLAMA], Priority.FOREGROUND)

    assert [a.step for a in plan.actions] == [Step.YIELD]
    assert plan.enough


def test_nunca_toca_em_prioridade_maior_ou_igual():
    """O transcode da familia vale mais que o jogo. Foi decisao explicita do
    dono da maquina, e e a regra que o modelo antigo de lista nao expressava."""
    plan = build(6000 * MB, [use(1, "ffmpeg.exe", 6400)], [FFMPEG], Priority.FOREGROUND)

    assert plan.actions == []
    assert not plan.enough
    assert plan.blocked == []


def test_empate_de_prioridade_nao_cede():
    plan = build(500 * MB, [use(1, "game.exe", 3000)], [GAME], Priority.FOREGROUND)

    assert plan.actions == []


def test_relata_em_vez_de_destruir_trabalho_caro():
    """Uma carga de prioridade baixa que so sabe morrer vai para blocked, nao
    para actions: matar um transcode de 40 minutos calado e pior que falhar."""
    transcode = Workload("batch", Priority.SCAVENGER, (Step.KILL,), Match(name=("ffmpeg",)))
    plan = build(1000 * MB, [use(9, "ffmpeg.exe", 6400)], [transcode], Priority.FOREGROUND)

    assert plan.actions == []
    assert len(plan.blocked) == 1
    assert "6400 MB" in plan.blocked[0]
    assert not plan.enough


def test_para_assim_que_o_orcamento_e_atingido():
    plan = build(
        1000 * MB,
        [use(1, "ollama.exe", 2000), use(2, "python.exe", 3000)],
        [OLLAMA, COMFY],
        Priority.FOREGROUND,
    )

    assert len(plan.actions) == 1


def test_menor_prioridade_sai_primeiro():
    baixa = Workload("indexer", Priority.SCAVENGER, (Step.YIELD,), Match(name=("indexer",)))
    plan = build(
        9000 * MB,
        [use(1, "ollama.exe", 4000), use(2, "indexer.exe", 100)],
        [OLLAMA, baixa],
        Priority.FOREGROUND,
    )

    assert [a.workload for a in plan.actions] == ["indexer", "ollama"]


def test_processo_desconhecido_e_ignorado():
    plan = build(1000 * MB, [use(1, "dwm.exe", 500)], [OLLAMA], Priority.FOREGROUND)

    assert plan.actions == []
    assert plan.blocked == []


def test_ignora_processo_com_zero_bytes():
    plan = build(1000 * MB, [use(1, "ollama.exe", 0)], [OLLAMA], Priority.FOREGROUND)
    assert plan.actions == []
    assert not plan.enough


def test_suporta_degraus_pause_e_close():
    pause_work = Workload("pausable", Priority.BACKGROUND, (Step.PAUSE, Step.KILL))
    close_work = Workload("closable", Priority.BACKGROUND, (Step.CLOSE, Step.KILL))

    plan1 = build(1000 * MB, [use(1, "pausable.exe", 2000)], [pause_work], Priority.FOREGROUND)
    assert [a.step for a in plan1.actions] == [Step.PAUSE]

    plan2 = build(1000 * MB, [use(2, "closable.exe", 2000)], [close_work], Priority.FOREGROUND)
    assert [a.step for a in plan2.actions] == [Step.CLOSE]
