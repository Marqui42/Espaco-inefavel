"""
systems/wave_manager.py
Controla as ondas do Espaço Inefável (T11): composição, escalas de HP e dano
à esfera, boss a cada BOSS_EVERY_N_WAVES e o cronômetro entre ondas.

Não cria inimigos: entrega a fila ao Spawner, que faz o spawn nas fendas.
O contador só anda quando update() é chamado, então pausa junto com o jogo.

Excedente: se a fila de uma onda não termina antes da próxima, o restante
entra na fila da onda seguinte (acumulação feita pelo Spawner).

Boss: o HP escala pela quantidade de aparições do boss (300 x 10 x 1.15^(n-1)),
e não pela onda. O dano à esfera continua escalando pela onda.

Fim da onda (para o ímã dos drops): vale nos últimos
MAGNET_END_WAVE_WINDOW_SECONDS antes da próxima onda, em todas as ondas.

--------------------------------------------------------------------------
A PARTIDA TEM FIM: A ONDA FINAL
--------------------------------------------------------------------------
A onda FINAL_WAVE (50) é a última que existe. Depois dela, nada mais é gerado
por este módulo — quem entra em cena é o chefe final, e quem cuida disso é
systems/final_boss.py.

A TRAVA É EM DOIS LUGARES, E OS DOIS SÃO NECESSÁRIOS:

1. `update()` PARA DE CONTAR quando a onda final começa. Sem isso, o
   `countdown` continuaria correndo e chamando `start_next_wave()` a cada
   WAVE_INTERVAL_SECONDS, em looping, para sempre. O `current_wave` não
   subiria (a segunda trava impede), mas o cronômetro ficaria girando à toa
   e `seconds_until_next_wave()` devolveria lixo.

2. `start_next_wave()` RECUSA o avanço além do limite. Esta é a trava de
   fato: protege também contra chamadas externas diretas — o F6 de
   `skip_to_next_wave()` sendo o caso concreto. Sem ela, apertar F6 na onda 50
   levaria a 51 e o HUD mostraria uma onda que não existe.

POR QUE `seconds_until_next_wave()` DEVOLVE 0.0 NA ONDA FINAL
Porque não existe próxima onda. Um cronômetro parado em "45s" seria pior que
zero: sugeriria que algo está chegando. Quem precisa saber que a partida está
no finale usa `is_final_wave()`, não o cronômetro.

EFEITO NO ÍMÃ DOS DROPS: `is_end_of_wave()` devolve True durante toda a onda
final. Não há "próxima onda" para o ímã competir, e a coleta automática ajuda
justamente no combate decisivo — o jogador precisa de fragmentos para reparar
a esfera e comprar upgrades antes do chefe.
"""

from config import balance


def final_wave():
    """Onda em que a partida passa a ter fim.

    Lida daqui, e não de final_boss.py, para este módulo não depender de um
    sistema que depende dele. Os dois leem o mesmo número de balance.py, então
    o valor é sempre o mesmo.
    """
    try:
        return max(1, int(getattr(balance, "FINAL_WAVE", 50)))
    except (TypeError, ValueError):
        return 50


def _pool_for_wave(wave):
    """Chaves disponíveis na onda: as base mais os desbloqueios já alcançados."""
    pool = list(balance.WAVE_BASE_KINDS)
    # WAVE_UNLOCK_KINDS é uma tupla de pares (chave, onda de entrada).
    for kind, unlock_wave in balance.WAVE_UNLOCK_KINDS:
        if unlock_wave <= wave:
            pool.append(kind)
    return pool


def build_wave_entries(wave):
    """Monta a lista de (chave, hp_multiplier, sphere_damage_mult) da onda.

    Regulares saem em rotação pelo pool. Se a onda for múltipla de
    BOSS_EVERY_N_WAVES, o boss entra no fim da fila com HP pela sua aparição
    e dano à esfera multiplicado.

    A onda final NÃO tem tratamento especial aqui: ela é uma onda como as
    outras enquanto está viva, com uma composição normal. O que muda é que
    nenhuma onda vem depois dela.
    """
    count = balance.enemy_count_for_wave(wave)
    pool = _pool_for_wave(wave)
    hp = balance.enemy_hp_for_wave(wave)
    sphere = balance.sphere_damage_scale_for_wave(wave)

    entries = [(pool[i % len(pool)], hp, sphere) for i in range(count)]

    if wave % balance.BOSS_EVERY_N_WAVES == 0:
        # Número desta aparição do boss: onda 5 é a 1ª, onda 10 a 2ª, etc.
        appearance = wave // balance.BOSS_EVERY_N_WAVES
        entries.append((
            balance.BOSS_KIND,
            balance.boss_hp_multiplier_for_appearance(appearance),
            sphere * balance.BOSS_SPHERE_DAMAGE_MULTIPLIER,
        ))

    return entries


class WaveManager:
    """Cronômetro e composição das ondas, em cima do Spawner."""

    def __init__(self, spawner):
        self.spawner = spawner
        self.current_wave = 0
        # Contagem regressiva até a próxima onda, em segundos.
        self.countdown = balance.FIRST_WAVE_DELAY_SECONDS

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        """Reduz o cronômetro e inicia a onda quando ele chega a zero.

        NA ONDA FINAL O CRONÔMETRO PARA. Ver o bloco do docstring do módulo:
        sem este retorno antecipado, `start_next_wave()` seria chamado em
        looping a cada WAVE_INTERVAL_SECONDS, recusado pela própria trava e
        chamado de novo, indefinidamente.
        """
        if self.is_final_wave():
            return

        self.countdown -= dt
        if self.countdown <= 0:
            self.start_next_wave()

    def start_next_wave(self):
        """Avança para a próxima onda e entrega a fila ao spawner.

        A janela segue a especificação (25 + 2N). Quando ela passa do intervalo
        entre ondas (a partir da onda 18), o que sobra da onda anterior fica na
        fila e é acumulado na nova onda, sem descartar inimigos.

        TRAVA DO FINALE: recusa qualquer avanço além de FINAL_WAVE. Vale tanto
        para o caminho normal (`update`) quanto para chamadas diretas, como o
        F6 de `skip_to_next_wave()`. Sem ela, a onda 51 existiria.
        """
        if self.is_final_wave():
            return

        self.current_wave += 1
        entries = build_wave_entries(self.current_wave)
        self.spawner.start_wave(
            entries,
            balance.spawn_window_for_wave(self.current_wave),
        )
        # Soma em vez de zerar: preserva o estouro do frame.
        self.countdown += balance.WAVE_INTERVAL_SECONDS

    def skip_to_next_wave(self):
        """Pula para a próxima onda agora (uso de teste).

        Zera o cronômetro antes, para que a próxima onda venha após o intervalo
        completo, e não somado ao tempo que ainda faltava.

        Na onda final não faz nada: `start_next_wave()` recusa o avanço e o
        cronômetro não é zerado, para o HUD não mostrar uma contagem que não
        vai acabar.
        """
        if self.is_final_wave():
            return

        self.countdown = 0.0
        self.start_next_wave()

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    def is_final_wave(self):
        """True quando a onda atual chegou ao limite da partida.

        É a consulta que o resto do jogo usa para saber se está no finale.
        Antes da primeira onda (wae 0) devolve False, porque a partida ainda
        não começou.
        """
        return self.current_wave >= final_wave()

    def is_end_of_wave(self):
        """True nos últimos MAGNET_END_WAVE_WINDOW_SECONDS antes da próxima.

        NA ONDA FINAL devolve True sempre: não existe próxima onda para o ímã
        competir, e a coleta automática é a ajuda certa no combate ao chefe —
        o jogador precisa de fragmentos para reparar a esfera.

        Antes da primeira onda não há onda em andamento, então devolve False.
        """
        if self.is_final_wave():
            return True

        return (
            self.current_wave > 0
            and self.seconds_until_next_wave() <= balance.MAGNET_END_WAVE_WINDOW_SECONDS
        )

    def seconds_until_next_wave(self):
        """Segundos até a próxima onda, sem valores negativos.

        DEVOLVE 0.0 NA ONDA FINAL, porque não há próxima onda. Um cronômetro
        congelado num número positivo sugeriria que algo está chegando. Quem
        precisa saber que a partida está no finale usa `is_final_wave()`.
        """
        if self.is_final_wave():
            return 0.0
        return max(0.0, self.countdown)