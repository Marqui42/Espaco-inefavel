"""
systems/final_boss.py
O FIM DA PARTIDA: a onda final e o chefe que encerra o jogo.

O QUE ESTE MÓDULO É
Uma pequena máquina de estados que cuida APENAS do finale. Ela não desenha,
não guarda recordes e não troca de estado — recebe o mundo e devolve o que
mudou. Quem decide o que fazer com a vitória é o PlayingState.

--------------------------------------------------------------------------
AS QUATRO FASES
--------------------------------------------------------------------------
    IDLE      -> o jogo está nas ondas normais.
    CLEARING  -> chegamos na onda final e a sala está vazia há alguns segundos.
    FIGHTING  -> o chefe está em cena; nada mais é gerado.
    WON       -> o chefe morreu. Só isso.

A SEPARAÇÃO ENTRE "CHEGOU NA ONDA 50" E "LIMPOU A ONDA 50" É O PONTO CENTRAL
Da onda 50 ainda viva para a luta contra o chefe existem dois eventos
distintos, e o código precisa dos dois:

  1. o contador de ondas chegou a FINAL_WAVE  -> wave_manager.current_wave;
  2. a sala ficou vazia                       -> a lista de inimigos.

Só o primeiro não basta: convocaria o chefe junto com os inimigos da onda 50.
Só o segundo não basta: a lista fica vazia por uma fração de segundo entre
lotes do spawner, e o chefe entraria no meio da onda.

POR QUE O CONTADOR É TRAVADO AQUI TAMBÉM
A trava de verdade fica no WaveManager (é lá que o número nasce). Este módulo
repete a trava de propósito: se o WaveManager não tiver sido ajustado, o
contador continuaria subindo e a tela mostraria "onda 53" durante a luta.
Travar aqui garante que o número nunca passe do final, com ou sem o outro
ajuste. É defesa em profundidade, e o método está marcado como tal.

--------------------------------------------------------------------------
O QUE ESTE MÓDULO NÃO FAZ
--------------------------------------------------------------------------
- NÃO desenha a barra de vida: isso é ui/boss_bar.py.
- NÃO encerra a run: devolve is_won() e o PlayingState decide.
- NÃO mexe na esfera: se ela cair durante a luta, a derrota normal acontece,
  porque esse caminho continua intacto em _finish_run().
- NÃO gera inimigos comuns: quando FIGHTING começa, só o chefe existe.

--------------------------------------------------------------------------
COMO O CHEFE É CRIADO
--------------------------------------------------------------------------
`spawner.spawn_now(kind)` é a mesma porta que o jogo já usa para o boss
normal. Depois de criado, `_empower()` aplica os multiplicadores de
balance.py.

A aplicação é DEFENSIVA: o Enemy deste projeto expõe `hp`, `max_hp`,
`stats["damage"]` e `is_dead()`, mas o módulo não importa a classe nem assume
esses nomes de forma rígida. O que existir é multiplicado; o que não existir
é simplesmente ignorado. Um chefe sem os multiplicadores é mais fraco, nunca
quebrado.

--------------------------------------------------------------------------
`update()` DEVOLVE INIMIGOS
--------------------------------------------------------------------------
A assinatura imita `spawner.update(dt)`: devolve uma lista de inimigos novos,
e quem chamou faz `enemies.extend(...)`. Assim o PlayingState não precisa
saber como o chefe nasceu, e este módulo não ganha permissão de escrever na
lista de inimigos do jogo.
"""

from config import balance


# ---------------------------------------------------------------------------
# Estados
# ---------------------------------------------------------------------------
_IDLE = "idle"
_CLEARING = "clearing"
_FIGHTING = "fighting"
_WON = "won"

# Reservas, usadas se balance.py não definir os valores.
_DEFAULT_FINAL_WAVE = 50
_DEFAULT_CLEAR_DELAY = 3.0
_DEFAULT_NAME = "Devorador Primordial"


# ---------------------------------------------------------------------------
# Leitura de balance
# ---------------------------------------------------------------------------
def final_wave():
    """Onda em que a partida passa a ter fim."""
    try:
        return max(1, int(getattr(balance, "FINAL_WAVE", _DEFAULT_FINAL_WAVE)))
    except (TypeError, ValueError):
        return _DEFAULT_FINAL_WAVE


def clear_delay():
    """Segundos de sala vazia antes de o chefe entrar."""
    try:
        return max(
            0.0,
            float(getattr(balance, "FINAL_BOSS_CLEAR_DELAY", _DEFAULT_CLEAR_DELAY)),
        )
    except (TypeError, ValueError):
        return _DEFAULT_CLEAR_DELAY


def boss_kind():
    """Chave do chefe final. Vazio significa 'não há chefe configurado'."""
    kind = getattr(balance, "FINAL_BOSS_KIND", None)
    if isinstance(kind, str) and kind:
        return kind
    fallback = getattr(balance, "BOSS_KIND", "")
    return fallback if isinstance(fallback, str) else ""


def boss_name():
    """Nome exibido na barra de vida."""
    name = getattr(balance, "FINAL_BOSS_NAME", None)
    if isinstance(name, str) and name:
        return name
    return _DEFAULT_NAME


def _multiplier(name, fallback=1.0):
    """Multiplicador de balance, com piso em 0.01 e reserva segura."""
    try:
        return max(0.01, float(getattr(balance, name, fallback)))
    except (TypeError, ValueError):
        return fallback


# ---------------------------------------------------------------------------
# Aplicação dos multiplicadores
# ---------------------------------------------------------------------------
def _empower(boss):
    """Aplica vida e dano do chefe final ao inimigo recém-criado.

    Tudo por `getattr`/`hasattr`: o padrão de atributos de Enemy é conhecido,
    mas este módulo não importa a classe. Campo que não existir é ignorado.
    """
    hp_mult = _multiplier("FINAL_BOSS_HP_MULT")
    damage_mult = _multiplier("FINAL_BOSS_DAMAGE_MULT")

    max_hp = getattr(boss, "max_hp", None)
    if isinstance(max_hp, (int, float)) and max_hp > 0:
        boss.max_hp = int(max_hp * hp_mult)
        if hasattr(boss, "hp"):
            boss.hp = boss.max_hp

    stats = getattr(boss, "stats", None)
    if isinstance(stats, dict):
        try:
            stats["damage"] = int(stats.get("damage", 0) * damage_mult)
        except (TypeError, ValueError):
            pass


def _is_dead(enemy):
    """True se o inimigo se declara morto.

    `is_dead()` é opcional aqui: um objeto sem o método simplesmente nunca
    conta como morto, e a luta continua — melhor que derrubar o update.
    """
    checker = getattr(enemy, "is_dead", None)
    if not callable(checker):
        return False
    try:
        return bool(checker())
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Encontro
# ---------------------------------------------------------------------------
class FinalBossEncounter:
    """A onda final e o chefe que encerra a partida.

    Ciclo de uso (feito pelo PlayingState):
        encounter.update(dt, wave_manager, spawner, enemies)  -> inimigos novos
        encounter.is_won()                                    -> a fase acabou?

    O objeto é criado uma vez por run, em `reset_run()`.
    """

    def __init__(self):
        self.state = _IDLE
        self.boss = None
        self._clear_timer = 0.0

    # ------------------------------------------------------------------
    # Consulta
    # ------------------------------------------------------------------
    def is_active(self):
        """True quando o finale começou (limpeza ou luta)."""
        return self.state in (_CLEARING, _FIGHTING)

    def is_fighting(self):
        """True só durante a luta contra o chefe."""
        return self.state == _FIGHTING

    def is_won(self):
        """True quando o chefe morreu e o PlayingState deve encerrar."""
        return self.state == _WON

    def has_spawned(self):
        """True depois que o chefe entrou em cena."""
        return self.boss is not None

    def boss_bar(self):
        """Dados da barra de vida, ou None quando não há luta.

        Devolve um dicionário pronto para ui/boss_bar.py. `hp` nunca é
        negativo nem maior que `max_hp`, para a barra não estourar o desenho
        num caso de dano excedente.
        """
        if self.state != _FIGHTING or self.boss is None:
            return None

        try:
            hp = float(getattr(self.boss, "hp", 0.0))
        except (TypeError, ValueError):
            hp = 0.0

        try:
            max_hp = float(getattr(self.boss, "max_hp", hp))
        except (TypeError, ValueError):
            max_hp = hp

        if max_hp <= 0:
            max_hp = max(1.0, hp)

        return {
            "name": boss_name(),
            "hp": max(0.0, min(hp, max_hp)),
            "max_hp": max_hp,
        }

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt, wave_manager, spawner, enemies):
        """Avança o finale. Devolve a lista de inimigos novos (vazia quase
        sempre).

        A ordem dos testes é a ordem dos eventos do jogo: primeiro em que onda
        estamos, depois se a sala esvaziou, depois se o chefe morreu.
        """
        if self.state == _WON:
            return []

        self._hold_wave(wave_manager)

        wave = self._wave_number(wave_manager)

        if self.state == _IDLE:
            if wave < final_wave():
                return []
            self.state = _CLEARING
            self._clear_timer = 0.0
            return []

        if self.state == _CLEARING:
            return self._update_clearing(dt, spawner, enemies)

        if self.state == _FIGHTING:
            if self.boss is not None and _is_dead(self.boss):
                self.state = _WON
            return []

        return []

    def _update_clearing(self, dt, spawner, enemies):
        """Espera a sala esvaziar de verdade e então convoca o chefe."""
        if enemies:
            # Ainda há inimigos da onda final: o relógio zera. É isso que
            # impede o chefe de entrar no meio da onda 50.
            self._clear_timer = 0.0
            return []

        self._clear_timer += dt

        if self._clear_timer < clear_delay():
            return []

        return self._spawn_boss(spawner)

    def _spawn_boss(self, spawner):
        """Cria o chefe e entra em FIGHTING."""
        kind = boss_kind()

        if not kind or spawner is None:
            # Sem tipo configurado ou sem spawner não há luta possível. A run
            # continua nas ondas normais em vez de travar num vazio eterno.
            self.state = _IDLE
            self._clear_timer = 0.0
            return []

        spawner_call = getattr(spawner, "spawn_now", None)
        if not callable(spawner_call):
            self.state = _IDLE
            self._clear_timer = 0.0
            return []

        try:
            boss = spawner_call(kind)
        except Exception:
            boss = None

        if boss is None:
            self.state = _IDLE
            self._clear_timer = 0.0
            return []

        _empower(boss)

        self.boss = boss
        self.state = _FIGHTING
        return [boss]

    # ------------------------------------------------------------------
    # Trava do contador de ondas
    # ------------------------------------------------------------------
    def _hold_wave(self, wave_manager):
        """Impede o contador de passar da onda final.

        DEFESA EM PROFUNDIDADE. A trava correta fica no WaveManager, onde o
        número nasce; esta existe para o caso de o WaveManager não ter sido
        ajustado. Sem ela, o HUD mostraria "onda 53" durante a luta.

        A escrita é feita com try/except porque `current_wave` pode ser uma
        property sem setter. Se a escrita falhar, nada quebra: só o número
        exibido fica sem a trava.
        """
        limit = final_wave()
        current = self._wave_number(wave_manager)
        if current <= limit:
            return
        try:
            wave_manager.current_wave = limit
        except Exception:
            pass

    def _wave_number(self, wave_manager):
        """Onda atual, como inteiro. 0 quando não há WaveManager."""
        if wave_manager is None:
            return 0
        try:
            return max(0, int(getattr(wave_manager, "current_wave", 0)))
        except (TypeError, ValueError):
            return 0