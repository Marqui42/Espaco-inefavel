"""
entities/spawner.py
Spawner do Espaço Inefável: as 8 fendas temporais das bordas, a fila de spawn
e o intervalo entre spawns.

O Spawner NÃO calcula a composição da onda nem as escalas de HP: ele recebe a
lista de entradas (chave, hp_multiplier, sphere_damage_mult) e a janela de
spawn (T11) e distribui as saídas em rotação pelas fendas.

Acumulação entre ondas: o que sobra da fila da onda anterior continua na fila
e entra na nova onda, distribuído dentro da janela da nova onda.

A criação do inimigo em si é delegada à fábrica de tipos (T8) em
entities/enemy_types.py, que resolve tanto as chaves de ENEMY_KINDS quanto as
chaves de soldado de fenda ("soldado_<nacao>_<variante>").

Marcadores das fendas são provisórios (círculos). Serão substituídos pelo
portal_fx da arte.
"""

import pygame

from config import settings
from entities.enemy_types import create_enemy


class Spawner:
    """Fila de spawn distribuída em rotação pelas fendas temporais."""

    def __init__(self, fissure_positions=settings.FISSURE_SPAWN_POSITIONS):
        self.fissure_positions = list(fissure_positions)
        if not self.fissure_positions:
            raise ValueError("Spawner precisa de pelo menos uma fenda.")

        self.queue = []              # entradas (chave, hp_mult, sphere_mult) ainda por sair
        self.spawn_interval = 0.0    # segundos entre spawns
        self.spawn_timer = 0.0       # contagem até o próximo spawn
        self.next_fissure = 0        # índice da próxima fenda (rotação)

    # ------------------------------------------------------------------
    # Fila da onda
    # ------------------------------------------------------------------
    def start_wave(self, entries, window_seconds):
        """Acrescenta a onda à fila e recalcula o intervalo entre spawns.

        entries: lista de tuplas (chave, hp_multiplier, sphere_damage_mult),
                 com repetição. A chave é de ENEMY_KINDS, "robo_vilao" ou
                 soldado de fenda ("soldado_<nacao>_<variante>").
        window_seconds: janela de spawn da nova onda.

        Os inimigos que sobraram da onda anterior NÃO são descartados: eles
        já estão na fila e entram na distribuição desta janela.
        """
        self.queue.extend(entries)

        if self.queue:
            # Toda a fila (sobra + onda nova) cabe na janela desta onda.
            self.spawn_interval = window_seconds / len(self.queue)
            self.spawn_timer = self.spawn_interval
        else:
            self.spawn_interval = 0.0
            self.spawn_timer = 0.0

    def is_wave_done(self):
        """True quando a fila está vazia (nenhum inimigo aguardando saída)."""
        return not self.queue

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        """Avança a fila e devolve a lista de inimigos criados neste frame."""
        created = []
        if not self.queue:
            return created

        # Janela sem duração útil: um spawn por frame, sem laço infinito.
        if self.spawn_interval <= 0:
            created.append(self._create_enemy(self.queue.pop(0)))
            return created

        self.spawn_timer -= dt
        while self.spawn_timer <= 0 and self.queue:
            created.append(self._create_enemy(self.queue.pop(0)))
            self.spawn_timer += self.spawn_interval

        return created

    def spawn_now(self, enemy_key):
        """Cria um inimigo imediatamente na próxima fenda (uso de teste)."""
        return self._create_enemy((enemy_key, 1.0, 1.0))

    def _create_enemy(self, entry):
        """Cria o inimigo pela fábrica, aplica os multiplicadores e liga o surgimento.

        A validação da chave e a montagem dos stats ficam em enemy_types.py;
        chave inválida lança ValueError de lá.
        """
        enemy_key, hp_multiplier, sphere_damage_mult = entry

        fissure_index = self.next_fissure % len(self.fissure_positions)
        position = list(self.fissure_positions[fissure_index])
        self.next_fissure = (self.next_fissure + 1) % len(self.fissure_positions)

        enemy = create_enemy(
            enemy_key,
            position,
            hp_multiplier=hp_multiplier,
        )

        # Cópia do dicionário: Enemy.update lê este valor a cada ataque,
        # então o novo valor vale durante toda a vida do inimigo.
        stats = dict(enemy.stats)
        stats["sphere_damage_per_second"] = (
            stats["sphere_damage_per_second"] * sphere_damage_mult
        )
        enemy.stats = stats

        enemy.spawn_timer = settings.SPAWN_EFFECT_SECONDS
        return enemy

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw_fissures(self, surface, camera):
        """Desenha os marcadores provisórios das fendas temporais."""
        # TODO: provisório — substituir pelo portal_fx das fendas (sprites ainda faltando).
        for fissure_position in self.fissure_positions:
            pos = camera.apply(fissure_position)
            pygame.draw.circle(
                surface,
                settings.FISSURE_MARKER_COLOR,
                (int(pos[0]), int(pos[1])),
                settings.FISSURE_MARKER_RADIUS,
            )