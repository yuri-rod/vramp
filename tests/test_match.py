"""O caso que motivou o Match combinado.

Numa maquina real existem dois `ffmpeg.exe` ao mesmo tempo: o que o Jellyfin
gerou para uma transmissao que alguem esta assistindo agora, e um lote de
reencode do dono da maquina. Mesmo nome de processo, prioridades opostas.
Caminhos medidos numa maquina Windows de verdade.
"""

import pytest

from vramp.model import Match, Priority, Step, Usage, Workload

JELLYFIN_EXE = r"C:\Program Files\Jellyfin\Server\ffmpeg.exe"
LOTE_EXE = r"C:\Users\alguem\AppData\Local\Microsoft\WinGet\Links\ffmpeg.exe"


def ff(pid, path, parent="", cmdline="", session=1):
    return Usage(
        pid=pid,
        name="ffmpeg.exe",
        adapter="0x0_0x1",
        bytes_used=1024,
        path=path,
        parent=parent,
        cmdline=cmdline,
        session=session,
    )


FAMILIA = ff(1, JELLYFIN_EXE, parent="jellyfin.exe", cmdline="-hwaccel cuda", session=0)
LOTE = ff(2, LOTE_EXE, parent="pwsh.exe", cmdline="-i entrada.mkv", session=1)


def test_so_o_nome_nao_separa_os_dois():
    """A raiz do problema: e por isso que casar por nome mata a transmissao."""
    m = Match(name=("ffmpeg",))

    assert m.matches(FAMILIA)
    assert m.matches(LOTE)


def test_caminho_separa():
    m = Match(name=("ffmpeg",), path=(r"C:\Program Files\Jellyfin",))

    assert m.matches(FAMILIA)
    assert not m.matches(LOTE)


def test_caminho_ignora_o_tipo_de_barra():
    m = Match(path=("c:/program files/jellyfin/",))

    assert m.matches(FAMILIA)


def test_processo_pai_separa():
    m = Match(name=("ffmpeg",), parent=("jellyfin",))

    assert m.matches(FAMILIA)
    assert not m.matches(LOTE)


def test_servico_separa_sem_depender_de_caminho():
    """O discriminador mais robusto: sessao 0 e fronteira do sistema, nao string,
    e sobrevive a atualizacao que muda a pasta de instalacao."""
    m = Match(name=("ffmpeg",), service=True)

    assert m.matches(FAMILIA)
    assert not m.matches(LOTE)


def test_criterios_sao_e_nao_ou():
    m = Match(name=("ffmpeg",), parent=("jellyfin",))
    quase = ff(3, JELLYFIN_EXE, parent="explorer.exe")

    assert not m.matches(quase)


def test_sinal_que_o_detector_nao_trouxe_nunca_casa():
    """Detector pobre gera menos correspondencia, nunca correspondencia errada."""
    sem_dados = Usage(pid=4, name="ffmpeg.exe", adapter="a", bytes_used=1)

    assert not Match(path=("qualquer",)).matches(sem_dados)
    assert not Match(parent=("jellyfin",)).matches(sem_dados)
    assert not Match(service=True).matches(sem_dados)
    assert Match(name=("ffmpeg",)).matches(sem_dados)


def test_match_vazio_e_recusado_na_construcao():
    """Match sem criterio casaria com todo processo da maquina."""
    with pytest.raises(ValueError, match="casaria com tudo"):
        Match()


@pytest.mark.parametrize("field", ["name", "path", "parent", "cmdline"])
def test_empty_pattern_cannot_turn_a_rule_into_a_catch_all(field):
    with pytest.raises(ValueError, match="non-empty"):
        Match(**{field: ("specific", "")})


def test_workload_sem_match_cai_no_proprio_nome():
    w = Workload("ollama", Priority.BACKGROUND, (Step.YIELD,))

    assert w.recognises(Usage(1, "ollama.exe", "a", 1))
    assert not w.recognises(Usage(2, "chrome.exe", "a", 1))
