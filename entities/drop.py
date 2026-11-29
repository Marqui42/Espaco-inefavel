"""
entities/drop.py
Drops do Espaço Inefável (T10): fragmentos e essências que os inimigos soltam.
Comportamento:
- o drop tem um tempo de vida e expira após DROP_DESPAWN_SECONDS;
- quando o jogador está dentro do raio do ímã, o drop desliza até ele;
- a coleta (contato) é tratada pela Economy, em systems/economy.py.
Regras de balanceamento vivem em config/balance.py; aparência em config/settings.py.
"""
import math
import random

import pygame

from config import balance
from config import settings

KIND_FRAGMENT = "fragment"
KIND_ESSENCE = "essence"


class Drop:
    """Um fragmento ou uma essência no chão."""

    def __init__(self, kind, amount, position):
        # "fragment" ou "essence".
        self.kind = kind
        # Quantidade que o drop concede ao ser coletado.
        self.amount = amount
        # Posição no mundo (lista [x, y], mutável para o ímã).
        self.position = list(position)
        # Tempo de vida gasto, em segundos.
        self.age = 0.0

    def update(self, dt, player_pos, magnet_radius, magnet_speed):
        """Envelhece o drop e, se o jogador estiver no raio do ímã, desliza até ele."""
        self.age += dt

        dx = player_pos[0] - self.position[0]
        dy = player_pos[1] - self.position[1]
        distance = math.hypot(dx, dy)

        # Fora do ímã ou já sobre o jogador: nada a fazer.
        if distance > magnet_radius or distance <= 0:
            return

        # Não ultrapassa o jogador: o passo é no máximo a distância restante.
        step = min(magnet_speed * dt, distance)
        self.position[0] += (dx / distance) * step
        self.position[1] += (dy / distance) * step

    def is_expired(self):
        """True quando o drop já passou do tempo de despawn."""
        return self.age >= balance.DROP_DESPAWN_SECONDS

    def draw(self, surface, camera):
        """Desenha o drop como círculo placeholder."""
        # TODO: substituir pelo sprite do drop (assets/sprites/drops/).
        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))
        if self.kind == KIND_ESSENCE:
            color = settings.DROP_ESSENCE_PLACEHOLDER_COLOR
        else:
            color = settings.DROP_FRAGMENT_PLACEHOLDER_COLOR
        pygame.draw.circle(
            surface,
            color,
            center,
            settings.DROP_PLACEHOLDER_RADIUS,
        )


def update_drops(drops, dt, player_pos, end_of_wave, player_active=True):
    """
    Atualiza os drops, aplica o ímã, remove os expirados e devolve a lista restante.
    player_active: False quando o jogador está caído; nesse caso o ímã fica
    desligado e os drops só envelhecem.
    """
    magnet_radius = balance.DROP_MAGNET_RADIUS
    if end_of_wave:
        # No fim da onda o ímã fica maior.
        magnet_radius *= balance.DROP_MAGNET_RADIUS_END_WAVE_MULTIPLIER

    for drop in drops:
        if player_active:
            drop.update(dt, player_pos, magnet_radius, balance.DROP_MAGNET_SPEED)
        else:
            # Caído: o drop só envelhece, sem deslizar.
            drop.age += dt

    return [drop for drop in drops if not drop.is_expired()]


def create_drops_for_reward(position, reward, wave, roll=random.random):
    """
    Cria os drops de uma morte a partir do dicionário de Enemy.reward().
    reward: {"fragments": int, "essences": int}.
    - fragmentos do reward viram um drop "fragment";
    - essências do reward viram um drop "essence" garantido;
    - sem essência no reward, a partir da ESSENCE_DROP_MIN_WAVE há uma
      chance de ESSENCE_DROP_CHANCE de um drop "essence" de quantidade 1.
    Devolve a lista de drops criados.
    """
    created = []

    if reward["fragments"] > 0:
        created.append(Drop(KIND_FRAGMENT, reward["fragments"], position))

    if reward["essences"] > 0:
        created.append(Drop(KIND_ESSENCE, reward["essences"], position))
    elif wave >= balance.ESSENCE_DROP_MIN_WAVE and roll() < balance.ESSENCE_DROP_CHANCE:
        created.append(Drop(KIND_ESSENCE, 1, position))

    return created