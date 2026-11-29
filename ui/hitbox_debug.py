"""
ui/hitbox_debug.py
Desenho de depuração do alcance do ataque corpo a corpo (F1).
Mostra o arco que o combat.py usa para acertar inimigos corpo a corpo:
raio = alcance da arma + HITBOX_ENEMY_RADIUS (o centro do inimigo conta até aí),
abertura = MELEE_ARC_DEGREES, centrado na mira.
Só desenha. Não altera dano nem colisão.
"""

import math

import pygame

from config import balance
from config import settings
from systems.upgrade_system import SLOT_MELEE, weapon_slot


def draw_melee_arc(surface, camera, player, weapon_key):
    """Desenha o arco de alcance da arma corpo a corpo equipada no slot ativo."""
    if weapon_key is None or player.is_down or player.is_out_of_lives():
        return
    if weapon_slot(weapon_key) != SLOT_MELEE:
        return

    reach = balance.WEAPONS[weapon_key]["range"] + balance.HITBOX_ENEMY_RADIUS
    half_arc = math.radians(balance.MELEE_ARC_DEGREES) / 2
    aim_x, aim_y = player.aim_direction()
    aim_angle = math.atan2(aim_y, aim_x)
    start_angle = aim_angle - half_arc
    end_angle = aim_angle + half_arc

    origin = camera.apply(player.position)
    points = [(int(origin[0]), int(origin[1]))]

    steps = settings.HITBOX_DEBUG_ARC_SEGMENTS
    for index in range(steps + 1):
        t = index / steps
        angle = start_angle + (end_angle - start_angle) * t
        x = origin[0] + reach * math.cos(angle)
        y = origin[1] + reach * math.sin(angle)
        points.append((int(x), int(y)))

    pygame.draw.polygon(
        surface,
        settings.HITBOX_DEBUG_COLOR,
        points,
        settings.HITBOX_DEBUG_LINE_WIDTH,
    )