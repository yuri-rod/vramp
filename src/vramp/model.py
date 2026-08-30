"""Os tipos que o resto do vramp fala.

Duas ideias sustentam o resto do desenho.

A primeira: uma carga nao e "matavel ou protegida". Ela tem uma prioridade e um
conjunto de coisas que sabe fazer quando a memoria acaba. Um transcode vale mais
que um jogo e mesmo assim nao sabe ceder VRAM; um modelo do Ollama vale menos e
sabe descarregar sem morrer. Sao eixos independentes.

A segunda: identidade de carga NAO e nome de executavel. Numa maquina real,
`ffmpeg.exe` pode ser a transmissao que a familia esta assistindo agora ou um
lote de reencode que da pra recomecar amanha. Mesmo nome, prioridades opostas.
Por isso Match combina varios sinais em vez de casar uma string.
"""

from dataclasses import dataclass, field
from enum import IntEnum


class Priority(IntEnum):
    """Quem cede para quem. Numero maior manda."""

    SCAVENGER = 10  # roda so com sobra: batch, indexacao
    BACKGROUND = 20  # ollama ocioso, comfyui parado
    NORMAL = 30
    FOREGROUND = 40  # o jogo, a sessao interativa
    CRITICAL = 50  # transmissao da familia, gravacao ao vivo: nunca cede


class Step(IntEnum):
    """A escada. So desce um degrau se o anterior nao liberou o bastante."""

    YIELD = 1  # solta memoria e continua vivo (ollama keep_alive=0)
    PAUSE = 2  # suspende o trabalho, mantem o processo
    CLOSE = 3  # pede para fechar, com graca
    KILL = 4  # ultimo recurso


@dataclass(frozen=True)
class Usage:
    """O que um processo esta segurando numa placa, agora.

    Os campos alem de pid/name sao opcionais porque nem todo detector consegue
    todos: no Linux o caminho sai de graca, no Windows a linha de comando custa
    uma consulta WMI. Um sinal ausente nunca casa, entao um detector pobre gera
    menos correspondencia, nunca correspondencia errada.
    """

    pid: int
    name: str
    adapter: str
    bytes_used: int
    path: str = ""
    parent: str = ""
    cmdline: str = ""
    session: int | None = None


@dataclass(frozen=True)
class Match:
    """Como reconhecer uma carga. Todo criterio preenchido precisa casar.

    Combinar e o ponto: `name=("ffmpeg",)` sozinho pega o transcode da familia e
    o lote da madrugada juntos. Somando `path` ou `service` os dois se separam
    sem depender de um caminho que muda a cada atualizacao.
    """

    name: tuple[str, ...] = ()  # substring do nome do processo
    path: tuple[str, ...] = ()  # prefixo do caminho do executavel
    parent: tuple[str, ...] = ()  # nome do processo pai
    cmdline: tuple[str, ...] = ()  # substring da linha de comando
    service: bool | None = None  # True = roda como servico (sessao 0)

    def __post_init__(self):
        if not any((self.name, self.path, self.parent, self.cmdline)) and self.service is None:
            raise ValueError("Match vazio casaria com tudo; declare ao menos um criterio")

    def matches(self, u: Usage) -> bool:
        def any_in(needles, haystack):
            if not needles:
                return True
            if not haystack:
                return False  # sinal que o detector nao trouxe nunca casa
            low = haystack.lower()
            return any(n.lower() in low for n in needles)

        if not any_in(self.name, u.name):
            return False
        if not any_in(self.parent, u.parent):
            return False
        if not any_in(self.cmdline, u.cmdline):
            return False
        if self.path:
            if not u.path:
                return False
            low = u.path.lower().replace("\\", "/")
            if not any(p.lower().replace("\\", "/") in low for p in self.path):
                return False
        if self.service is not None:
            if u.session is None:
                return False
            if (u.session == 0) is not self.service:
                return False
        return True


@dataclass(frozen=True)
class Workload:
    """Uma carga que o vramp sabe governar."""

    name: str
    priority: Priority
    # Degraus que ESTA carga suporta. Um transcode normalmente so tem KILL, e e
    # justamente por isso que o vramp prefere avisar a executar (ver Plan).
    steps: tuple[Step, ...] = (Step.KILL,)
    match: Match | None = None

    def recognises(self, u: Usage) -> bool:
        m = self.match or Match(name=(self.name,))
        return m.matches(u)

    @property
    def can_yield(self) -> bool:
        return Step.YIELD in self.steps


@dataclass
class Action:
    workload: str
    pid: int
    step: Step
    frees_estimate: int


@dataclass
class Plan:
    """O que o vramp faria, antes de fazer.

    `blocked` existe porque a alternativa e pior: quando a unica saida seria
    destruir trabalho caro que nao sabe ceder, o vramp relata e nao age. Um
    governador que mata um transcode de 40 minutos em silencio nao e util, e
    perigoso.
    """

    need_bytes: int
    actions: list[Action] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)

    @property
    def frees(self) -> int:
        return sum(a.frees_estimate for a in self.actions)

    @property
    def enough(self) -> bool:
        return self.frees >= self.need_bytes
