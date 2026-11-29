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
"""

from config import balance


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
    """
    count = balance.enemy_count_for_wave(wave)
    pool = _pool_for_wave(wave)
    hp = balance.enemy_hp_for_wave(wave)
    sphere = balance.sphere_damage_scale_for_wave(wave)

    entries = [(pool[i % len(pool)], hp, sphere) for i in range(count)]

    if wave % balance.BOSS_EVERY_N_WAVES == 0:
        # Número desta aparição do boss: onda 5 é a 1ª, onda 10 a 2ª, e assim por diante.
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
        """Reduz o cronômetro e inicia a onda quando ele chega a zero."""
        self.countdown -= dt
        if self.countdown <= 0:
            self.start_next_wave()

    def start_next_wave(self):
        """Avança para a próxima onda e entrega a fila ao spawner.

        A janela segue a especificação (25 + 2N). Quando ela passa do intervalo
        entre ondas (a partir da onda 18), o que sobra da onda anterior fica na
        fila e é acumulado na nova onda, sem descartar inimigos.
        """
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
        """
        self.countdown = 0.0
        self.start_next_wave()

    # ------------------------------------------------------------------
    # Consultas
    # ------------------------------------------------------------------
    def is_end_of_wave(self):
        """True nos últimos MAGNET_END_WAVE_WINDOW_SECONDS antes da próxima onda.

        Vale em todas as ondas, mesmo com inimigos ainda na fila ou vivos.
        Antes da primeira onda não há onda em andamento, então devolve False.
        """
        return (
            self.current_wave > 0
            and self.seconds_until_next_wave() <= balance.MAGNET_END_WAVE_WINDOW_SECONDS
        )

    def seconds_until_next_wave(self):
        """Segundos até a próxima onda, sem valores negativos."""
        return max(0.0, self.countdown)