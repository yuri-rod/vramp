"""O parser do contador do Windows, testado sem Windows.

As amostras sao copias literais do que uma RTX 3060 devolveu, incluindo a
virgula decimal do locale pt-BR, que quebra float() se ninguem tratar.
"""

from vramp.detect.windows import parse_counters

NAMES = {17112: "ffmpeg.exe", 2464: "dwm.exe", 15496: "explorer.exe"}


def test_le_pid_adaptador_e_bytes():
    texto = "pid_17112_luid_0x00000000_0x00013274_phys_0=6738051072"

    (u,) = parse_counters(texto, NAMES)

    assert u.pid == 17112
    assert u.name == "ffmpeg.exe"
    assert u.adapter == "0x00000000_0x00013274"
    assert u.bytes_used == 6738051072


def test_aceita_virgula_decimal_do_locale_ptbr():
    texto = "pid_2464_luid_0x00000000_0x00013274_phys_0=497025024,5"

    (u,) = parse_counters(texto, NAMES)

    assert u.bytes_used == 497025024


def test_soma_o_mesmo_pid_em_adaptadores_fisicos_distintos():
    texto = (
        "pid_17112_luid_0x00000000_0x00013274_phys_0=1000\n"
        "pid_17112_luid_0x00000000_0x00013274_phys_1=500\n"
    )

    (u,) = parse_counters(texto, NAMES)

    assert u.bytes_used == 1500


def test_separa_pid_igual_em_adaptadores_diferentes():
    texto = (
        "pid_17112_luid_0x00000000_0x00013274_phys_0=1000\n"
        "pid_17112_luid_0x00000000_0x00099999_phys_0=700\n"
    )

    assert {u.adapter for u in parse_counters(texto, NAMES)} == {
        "0x00000000_0x00013274",
        "0x00000000_0x00099999",
    }


def test_descarta_zeros_e_lixo():
    texto = (
        "pid_15496_luid_0x00000000_0x00013274_phys_0=0\n"
        "\\GPU Engine(pid_1_luid_0x0_0x1_phys_0_eng_0)\\Running Time=12\n"
        "linha sem sentido\n"
        "pid_2464_luid_0x00000000_0x00013274_phys_0=nao-e-numero\n"
    )

    assert parse_counters(texto, NAMES) == []


def test_processo_sem_nome_conhecido_nao_quebra():
    texto = "pid_99999_luid_0x00000000_0x00013274_phys_0=2048"

    (u,) = parse_counters(texto, NAMES)

    assert u.name == "?"
