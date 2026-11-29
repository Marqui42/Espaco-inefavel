"""
entities/projectile.py
Projétil genérico do Espaço Inefável.

Guarda origem, direção, velocidade, dano, tempo de vida, raio de colisão e o
grupo de alvos válido. Existem dois tipos de tiro:
- tiro dos inimigos à distância: alvo é o grupo "player";
- tiro do jogador (T12): alvo é o grupo "enemy", com opção de atravessar
  inimigos (piercing) e registro dos inimigos já atingidos (hit_ids).

O movimento é em linha reta. O projétil some ao expirar, ao sair do mundo ou ao
acertar um alvo não perfurante (a remoção é marcada pelo CombatSystem, via kill()).

O projétil NÃO aplica dano: colisão e dano ficam em systems/combat.py.
Placeholder visual: círculo. O ângulo de rotação já é guardado para o sprite real.
"""

import math

import pygame

from config import settings
from config import balance


# Grupo de alvo válido para os tiros dos inimigos.
TARGET_GROUP_PLAYER = "player"
# Grupo de alvo válido para os tiros do jogador (T12).
TARGET_GROUP_ENEMY = "enemy"

# Direção padrão quando o vetor é nulo (evita divisão por zero).
_FALLBACK_DIRECTION = (1.0, 0.0)


def _unit_vector(dx, dy):
    """Normaliza um vetor. Vetor nulo vira a direção padrão."""
    length = math.hypot(dx, dy)
    if length <= 0:
        return _FALLBACK_DIRECTION
    return (dx / length, dy / length)


class Projectile:
    """Projétil que voa em linha reta até expirar, sair do mundo ou acertar."""

    def __init__(
        self,
        origin,
        direction,
        damage,
        speed,
        lifetime,
        radius,
        target_group,
        color=settings.PROJECTILE_PLACEHOLDER_COLOR,
        piercing=False,
    ):
        self.position = [float(origin[0]), float(origin[1])]

        # Direção unitária fixada no disparo.
        dir_x, dir_y = _unit_vector(direction[0], direction[1])
        self.velocity = (dir_x * speed, dir_y * speed)
        self.damage = damage
        self.radius = radius
        self.lifetime_left = lifetime
        self.target_group = target_group
        self.color = color

        # Tiro do jogador: perfurante atravessa inimigos. Os ids dos inimigos
        # já atingidos evitam acertar o mesmo inimigo mais de uma vez.
        self.piercing = piercing
        self.hit_ids = set()

        # Ângulo do movimento, em graus. O sprite real usará este valor para
        # girar; o placeholder circular não gira.
        # TODO: provisório (aplicar a rotação quando o sprite do projétil existir)
        self.rotation_degrees = math.degrees(math.atan2(dir_y, dir_x))

        self.alive = True

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        """Move o projétil e reduz o tempo de vida."""
        if not self.alive:
            return
        self.position[0] += self.velocity[0] * dt
        self.position[1] += self.velocity[1] * dt
        self.lifetime_left = max(0.0, self.lifetime_left - dt)

    def is_expired(self):
        """True quando o tempo de vida acabou."""
        return self.lifetime_left <= 0

    def is_outside_world(self):
        """True quando o projétil saiu inteiro do mundo (2560x1440)."""
        x, y = self.position
        r = self.radius
        return (
            x + r < 0
            or x - r > settings.WORLD_WIDTH
            or y + r < 0
            or y - r > settings.WORLD_HEIGHT
        )

    # ------------------------------------------------------------------
    # Alvos e estado
    # ------------------------------------------------------------------
    def can_hit(self, group):
        """True se o grupo informado é um alvo válido deste projétil."""
        return group == self.target_group

    def mark_hit(self, enemy):
        """Registra que este projétil já atingiu este inimigo."""
        self.hit_ids.add(id(enemy))

    def kill(self):
        """Marca o projétil para remoção."""
        self.alive = False

    def is_alive(self):
        """True enquanto o projétil ainda está ativo."""
        return self.alive

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha o placeholder circular do projétil, na posição da tela."""
        # TODO: substituir pelo sprite do projétil, girado por rotation_degrees.
        if not self.alive:
            return
        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))
        pygame.draw.circle(
            surface,
            self.color,
            center,
            self.radius,
        )


def create_enemy_shot(origin, target, damage):
    """Cria o projétil de um disparo à distância de inimigo, mirando o alvo."""
    direction = (target[0] - origin[0], target[1] - origin[1])
    return Projectile(
        origin,
        direction,
        damage,
        speed=balance.ENEMY_PROJECTILE_SPEED,
        lifetime=balance.ENEMY_PROJECTILE_LIFETIME_SECONDS,
        radius=balance.ENEMY_PROJECTILE_RADIUS,
        target_group=TARGET_GROUP_PLAYER,
    )


def create_player_shot(origin, direction, damage, reach, piercing):
    """
    Cria o tiro do jogador (arma à distância). O alcance (reach) define o tempo
    de vida: o projétil some quando percorre exatamente essa distância.
    """
    speed = balance.PLAYER_PROJECTILE_SPEED
    return Projectile(
        origin,
        direction,
        damage,
        speed=speed,
        lifetime=reach / speed,
        radius=balance.PLAYER_PROJECTILE_RADIUS,
        target_group=TARGET_GROUP_ENEMY,
        color=settings.PLAYER_PROJECTILE_PLACEHOLDER_COLOR,
        piercing=piercing,
    )