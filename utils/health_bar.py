"""
utils/health_bar.py
Desenho das barras de vida sobre entidades e construções (T13c).

Uma única função desenha todas as barras, para o estilo ficar consistente.
A barra some quando a entidade está com HP cheio? Não: o padrão é sempre
mostrar, para o jogador saber o estado de tudo. Passe always_show=False para
esconder quando estiver no máximo.
"""

import pygame

from config import settings


def _bar_color(ratio, override=None):
    """Cor da barra pela fração de HP restante."""
    if override is not None:
        return override
    if ratio >= 0.60:
        return settings.HEALTH_BAR_GOOD_COLOR
    if ratio >= 0.25:
        return settings.HEALTH_BAR_WARN_COLOR
    return settings.HEALTH_BAR_BAD_COLOR


def draw_health_bar(
    surface,
    camera,
    world_position,
    hp,
    max_hp,
    offset_y=None,
    width=None,
    height=None,
    color=None,
    always_show=True,
):
    """Desenha a barra de vida acima da entidade.

    world_position: posição (x, y) no mundo (centro da entidade).
    hp / max_hp: valores atuais e máximos.
    offset_y: distância acima do centro. None usa HEALTH_BAR_OFFSET_Y.
    width: largura da barra. None usa HEALTH_BAR_WIDTH.
    color: cor fixa (usada pelo boss). None escolhe pela fração de HP.
    """
    if max_hp <= 0:
        return

    ratio = max(0.0, min(1.0, hp / max_hp))
    if not always_show and ratio >= 1.0:
        return

    bar_width = width if width is not None else settings.HEALTH_BAR_WIDTH
    bar_height = height if height is not None else settings.HEALTH_BAR_HEIGHT
    bar_offset = offset_y if offset_y is not None else settings.HEALTH_BAR_OFFSET_Y

    pos = camera.apply(world_position)
    left = int(pos[0] - bar_width / 2)
    top = int(pos[1] - bar_offset)

    # Fundo (moldura escura) + preenchimento proporcional.
    background = pygame.Rect(left, top, bar_width, bar_height)
    pygame.draw.rect(surface, settings.HEALTH_BAR_BG_COLOR, background)

    fill_width = int(bar_width * ratio)
    if fill_width > 0:
        fill = pygame.Rect(left, top, fill_width, bar_height)
        pygame.draw.rect(surface, _bar_color(ratio, color), fill)

    # Contorno por último, para não ser coberto pelo preenchimento.
    pygame.draw.rect(
        surface,
        settings.HEALTH_BAR_BG_COLOR,
        background,
        width=settings.HEALTH_BAR_BORDER_WIDTH,
    )