"""
ui/hud.py
HUD do estado PLAYING (T14): onda, esfera com barra de vida, vidas, vida do
jogador, recursos, próxima onda, arma ativa, Robô coletor e a dica de controle
no rodapé.

Todos os valores chegam por parâmetro: o HUD não conhece as entidades nem o
Estado, o que o deixa testável e independente do state_manager.
"""

import math

import pygame

from config import settings
from config import balance


_FONT_CACHE = {}


def _get_font(size):
    """Retorna (e cacheia) a fonte padrão do jogo no tamanho pedido."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def _draw_line(surface, text, y, color=None):
    """Desenha uma linha de HUD alinhada à margem esquerda."""
    img = _get_font(settings.FONT_HUD_SIZE).render(
        text, True, color if color is not None else settings.UI_TEXT
    )
    surface.blit(img, (settings.HUD_MARGIN_X, y))
    return img.get_rect()


def _bar_color(ratio):
    """Cor da barra pela fração restante."""
    if ratio >= 0.60:
        return settings.HEALTH_BAR_GOOD_COLOR
    if ratio >= 0.25:
        return settings.HEALTH_BAR_WARN_COLOR
    return settings.HEALTH_BAR_BAD_COLOR


def _draw_hud_bar(surface, x, y, width, height, ratio):
    """Desenha uma barra de vida simples com fundo e preenchimento."""
    ratio = max(0.0, min(1.0, ratio))

    background = pygame.Rect(int(x), int(y), int(width), int(height))
    pygame.draw.rect(surface, settings.HUD_BAR_BG_COLOR, background)

    fill_width = int(width * ratio)
    if fill_width > 0:
        fill = pygame.Rect(int(x), int(y), fill_width, int(height))
        pygame.draw.rect(surface, _bar_color(ratio), fill)


def draw_hud(
    surface,
    wave,
    sphere_hp,
    sphere_max,
    lives,
    player_hp,
    player_max,
    fragments,
    essences,
    next_wave_seconds,
    weapon_text,
    respawn_left=None,
    robot_text=None,
    hint="",
):
    """Desenha o HUD completo do estado PLAYING."""
    wave_text = f"Onda: {wave}" if wave and wave > 0 else "Onda: -"

    _draw_line(surface, wave_text, settings.HUD_WAVE_Y)
    _draw_line(
        surface,
        f"{settings.TIME_MACHINE_NAME}: {round(sphere_hp)}/{sphere_max}",
        settings.HUD_SPHERE_Y,
    )

    # Barra da esfera logo abaixo do texto.
    if sphere_max > 0:
        _draw_hud_bar(
            surface,
            settings.HUD_MARGIN_X,
            settings.HUD_SPHERE_Y + settings.HUD_SPHERE_BAR_OFFSET_Y,
            settings.HUD_SPHERE_BAR_WIDTH,
            settings.HUD_SPHERE_BAR_HEIGHT,
            sphere_hp / sphere_max,
        )

    _draw_line(surface, f"Vidas: {lives}", settings.HUD_LIVES_Y)
    _draw_line(
        surface,
        f"Vida: {math.ceil(player_hp)}/{player_max}",
        settings.HUD_PLAYER_HP_Y,
    )
    _draw_line(surface, f"Fragmentos: {fragments}", settings.HUD_FRAGMENTS_Y)
    _draw_line(surface, f"Essências: {essences}", settings.HUD_ESSENCE_Y)
    _draw_line(
        surface,
        f"Próxima onda em {math.ceil(next_wave_seconds)} s",
        settings.HUD_NEXT_WAVE_Y,
    )
    _draw_line(surface, weapon_text, settings.HUD_WEAPON_Y)

    if robot_text:
        _draw_line(surface, robot_text, settings.HUD_ROBOT_Y, settings.LIGHT_GRAY)

    if respawn_left is not None:
        _draw_line(
            surface,
            f"Reaparece em {math.ceil(respawn_left)} s",
            settings.HUD_RESPAWN_Y,
        )

    if hint:
        img = _get_font(settings.FONT_HUD_SIZE).render(
            hint, True, settings.LIGHT_GRAY
        )
        rect = img.get_rect(
            midbottom=(settings.WINDOW_WIDTH // 2, settings.HUD_BOTTOM_HINT_Y)
        )
        surface.blit(img, rect)


def robot_hud_text(robot):
    """Texto da linha do Robô no HUD, ou None quando ele não existe."""
    if robot is None:
        return None
    if not robot.unlocked:
        return "Robô: inativo [Bancada, tecla 8]"
    bonus = balance.robot_fragment_bonus(robot.level)
    bonus_text = f"{bonus:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    suffix = " (máx)" if robot.is_max_level() else ""
    return f"Robô: Nv {robot.level}{suffix}  |  fragmentos x{bonus_text}"


def sphere_stage_color(sphere_hp, sphere_max):
    """Cor do estágio visual da esfera, pela fração de HP restante."""
    if sphere_max <= 0:
        return settings.SPHERE_STAGE_COLORS[-1]
    ratio = max(0.0, min(1.0, sphere_hp / sphere_max))
    thresholds = balance.SPHERE_STAGE_THRESHOLDS

    stage = 0
    for threshold in thresholds:
        if ratio <= threshold:
            stage += 1
    return settings.SPHERE_STAGE_COLORS[min(stage, len(settings.SPHERE_STAGE_COLORS) - 1)]