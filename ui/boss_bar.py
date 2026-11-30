"""
ui/boss_bar.py
A barra de vida do chefe final.

POR QUE UM MÓDULO PRÓPRIO
A barra é a única peça de interface que só existe nos últimos minutos do jogo.
Colocá-la dentro de ui/hud.py obrigaria a assinatura de `draw_hud()` a crescer
com parâmetros que ficam `None` em 99% das partidas — e a função que desenha o
HUD é a mais chamada do jogo.

Aqui ela é uma função separada, com entrada própria: `draw_boss_bar(surface,
info)`, onde `info` é o dicionário devolvido por
final_boss.FinalBossEncounter.boss_bar(). Nada mais.

POSIÇÃO
Centralizada no topo da tela, logo abaixo das faixas de título. A barra fica
ACIMA do HUD normal porque, durante a luta, ela é a informação mais importante
da tela — se ficasse embaixo, competiria com os números do HUD.

DESENHO
Três camadas, na ordem: moldura, preenchimento proporcional, texto. O
preenchimento é o único elemento que muda de largura, então ele é desenhado
por último entre os retângulos para não cobrir a moldura. O texto vem por
cima de tudo.
"""

import pygame

from config import settings


# Fração da largura da tela ocupada pela barra.
_BAR_WIDTH_RATIO = 0.52

# Altura da barra, em px. Fina de propósito: barra grossa demais rouba a
# atenção do combate, que é onde o jogador precisa estar olhando.
_BAR_HEIGHT = 18

# Distância do topo da tela até o topo do bloco (nome + barra).
_TOP_MARGIN = 26

# Cor do preenchimento. Vermelho de perigo, o mesmo do game over.
_FILL_COLOR = settings.RED

# Cor quando o chefe está abaixo de 20%: um tom mais claro, para o jogador
# perceber que a luta está no fim.
_FILL_COLOR_LOW = settings.UI_HIGHLIGHT

_LOW_HP_THRESHOLD = 0.20


def _font(size):
    """Fonte local, com cache próprio.

    Não usa o cache de ui/hud.py de propósito: importar aquele módulo só pela
    fonte criaria dependência entre duas peças de interface que não têm nada
    a ver.
    """
    cached = getattr(_font, "_cache", None)
    if cached is None:
        cached = {}
        _font._cache = cached

    font = cached.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        cached[size] = font
    return font


def bar_rect(hp, max_hp):
    """Retângulo do PREENCHIMENTO, proporcional à vida restante.

    Separado do desenho porque é a única geometria desta tela que varia — e
    geometria em função própria é o que permite testar a proporção sem
    desenhar nada.
    """
    total_width = int(settings.WINDOW_WIDTH * _BAR_WIDTH_RATIO)
    full = pygame.Rect(0, 0, total_width, _BAR_HEIGHT)
    full.center = (settings.WINDOW_WIDTH // 2, _TOP_MARGIN + _BAR_HEIGHT)

    try:
        ratio = 0.0 if max_hp <= 0 else max(0.0, min(1.0, hp / max_hp))
    except (TypeError, ValueError, ZeroDivisionError):
        ratio = 0.0

    width = max(0, int(round(total_width * ratio)))

    filled = pygame.Rect(full.left, full.top, width, full.height)
    return filled, full


def draw_boss_bar(surface, info):
    """Desenha nome, barra e números do chefe.

    `info` vem de final_boss.FinalBossEncounter.boss_bar(). Se vier None ou
    incompleto, a função não desenha nada — é o estado normal, fora da luta.
    """
    if not isinstance(info, dict):
        return

    name = info.get("name")
    if not isinstance(name, str) or not name:
        name = "CHEFE"

    try:
        hp = float(info.get("hp", 0.0))
        max_hp = float(info.get("max_hp", 0.0))
    except (TypeError, ValueError):
        return

    filled, full = bar_rect(hp, max_hp)

    # Nome acima da barra, centralizado.
    name_image = _font(settings.FONT_HUD_SIZE).render(
        name, True, settings.RED
    )
    surface.blit(
        name_image,
        name_image.get_rect(
            midbottom=(settings.WINDOW_WIDTH // 2, full.top - 6)
        ),
    )

    # Fundo vazio da barra: sem ele, a parte perdida da vida pareceria um
    # buraco na tela.
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_FILL,
        full,
        border_radius=settings.UI_BOX_RADIUS // 2,
    )

    if filled.width > 0:
        ratio = 0.0 if full.width <= 0 else filled.width / full.width
        color = _FILL_COLOR_LOW if ratio <= _LOW_HP_THRESHOLD else _FILL_COLOR
        pygame.draw.rect(
            surface, color, filled, border_radius=settings.UI_BOX_RADIUS // 2
        )

    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        full,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS // 2,
    )

    # "1234 / 6000" por cima da barra, com sombra para ficar legível sobre o
    # vermelho e sobre o fundo escuro.
    label = f"{int(round(hp))} / {int(round(max_hp))}"
    font = _font(settings.FONT_SMALL_SIZE)

    shadow = font.render(label, True, (0, 0, 0))
    surface.blit(shadow, shadow.get_rect(center=(full.centerx + 1, full.centery + 1)))

    image = font.render(label, True, settings.UI_TEXT)
    surface.blit(image, image.get_rect(center=full.center))