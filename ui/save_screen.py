"""
ui/save_screen.py
Aba de saves do Espaço Inefável — a tela entre o menu inicial e a seleção de
personagem.

Este módulo é AUTOSSUFICIENTE, como ui/title_screen.py e ui/menus.py: não
guarda progresso, não altera save nenhum e não conhece o StateManager. Só
desenha e informa a geometria dos cartões, para o SaveSelectState decidir o que
fazer com cada clique.

SEIS CARTÕES, EM GRADE DE 3x2
Cada cartão mostra um save ou o convite "Novo jogo". O layout vem de
settings.py (SAVE_CARD_SIZE, SAVE_CARD_GAP_*, SAVE_GRID_*), então mudar o
tamanho dos cartões não exige tocar no código.

FUNDO PRÓPRIO, E POR QUÊ
As telas de leitura (Configurações e Créditos) reaproveitam a cena do título.
Aqui não: seis cartões sobre um céu animado ficariam ilegíveis. O fundo é o
mesmo azul-marinho, escurecido por um overlay, para os cartões terem contraste.
O resultado é uma tela de menu "sólida", que é o que uma escolha de save pede.

NOMES DE PERSONAGEM
O save guarda a CHAVE ("caleb", "dr_pj"), não o rótulo. _CHARACTER_LABELS
espelha a lista de ui/menus.py para exibir o nome bonito sem criar dependência
entre os dois módulos: se um personagem novo entrar em menus.py, basta somar
uma linha aqui.
"""

import pygame
from datetime import datetime

from config import settings


_FONT_CACHE = {}

# Rótulos de exibição por chave de personagem. Espelha ui/menus.py.
_CHARACTER_LABELS = {
    "caleb": "Caleb",
    "eva": "Eva",
    "dr_pj": "Dr. PJ",
    "irina": "Irina",
    "sofia": "Sofia",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _font(size):
    """Fonte do tamanho pedido, com cache por tamanho."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def character_label(key):
    """Nome de exibição do personagem, a partir da chave do save."""
    if not key:
        return "-"
    return _CHARACTER_LABELS.get(key, str(key).replace("_", " ").title())


def _format_time(seconds):
    """Segundos totais em "2h 07min". Sem segundos: é resumo, não cronômetro."""
    try:
        total = int(max(0.0, float(seconds)))
    except (TypeError, ValueError):
        total = 0
    horas = total // 3600
    minutos = (total % 3600) // 60
    return settings.SAVE_TIME_FORMAT.format(horas=horas, minutos=minutos)


def _format_date(iso_text):
    """Data ISO do save no formato curto da tela. Texto cru se não converter."""
    if not iso_text:
        return "-"
    try:
        return datetime.fromisoformat(str(iso_text)).strftime(settings.SAVE_DATE_FORMAT)
    except (TypeError, ValueError):
        return str(iso_text)


# ---------------------------------------------------------------------------
# Geometria
# ---------------------------------------------------------------------------
def slot_count():
    """Quantidade de cartões da grade."""
    return int(settings.SAVE_SLOT_COUNT)


def card_rect(index):
    """Retângulo do cartão de um slot.

    A grade é montada a partir do centro da tela: mudar a quantidade de slots
    ou o tamanho dos cartões mantém o conjunto centralizado.
    """
    columns = max(1, int(settings.SAVE_GRID_COLUMNS))
    width, height = settings.SAVE_CARD_SIZE
    gap_x = settings.SAVE_CARD_GAP_X
    gap_y = settings.SAVE_CARD_GAP_Y

    total_width = columns * width + (columns - 1) * gap_x
    left = (settings.WINDOW_WIDTH - total_width) // 2

    column = index % columns
    row = index // columns

    return pygame.Rect(
        left + column * (width + gap_x),
        settings.SAVE_GRID_TOP_Y + row * (height + gap_y),
        width,
        height,
    )


def card_at(pos):
    """Índice do cartão sob a posição de tela, ou None."""
    for index in range(slot_count()):
        if card_rect(index).collidepoint(pos):
            return index
    return None


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------
def _draw_background(surface):
    """Céu escurecido: contraste para a grade de cartões."""
    surface.fill(settings.TITLE_SKY_COLOR)

    overlay = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
    overlay.fill((*settings.UI_OVERLAY_COLOR, settings.SAVE_OVERLAY_ALPHA))
    surface.blit(overlay, (0, 0))


def _draw_empty_card(surface, rect, index):
    """Cartão de slot vazio: convite para criar o save."""
    label_font = _font(settings.FONT_SMALL_SIZE)
    label = label_font.render(
        settings.SAVE_SLOT_LABEL.format(numero=index + 1),
        True,
        settings.UI_BUTTON_BORDER,
    )
    surface.blit(
        label,
        (rect.left + settings.SAVE_CARD_TITLE_INSET_X,
         rect.top + settings.SAVE_CARD_TITLE_INSET_Y),
    )

    title_font = _font(settings.FONT_BODY_SIZE)
    title = title_font.render(settings.SAVE_EMPTY_LABEL, True, settings.UI_TEXT)
    surface.blit(title, title.get_rect(center=(rect.centerx, rect.centery + 6)))

    hint = label_font.render(settings.SAVE_EMPTY_HINT, True, settings.UI_HIGHLIGHT)
    surface.blit(hint, hint.get_rect(center=(rect.centerx, rect.bottom - 26)))


def _draw_used_card(surface, rect, index, entry):
    """Cartão de save existente: personagem, recordes e último acesso."""
    small_font = _font(settings.FONT_SMALL_SIZE)

    label = small_font.render(
        settings.SAVE_SLOT_LABEL.format(numero=index + 1),
        True,
        settings.UI_BUTTON_BORDER,
    )
    surface.blit(
        label,
        (rect.left + settings.SAVE_CARD_TITLE_INSET_X,
         rect.top + settings.SAVE_CARD_TITLE_INSET_Y),
    )

    # Data no canto superior direito: informação de contexto, não de jogo.
    date = small_font.render(
        _format_date(entry.get("updated_at")), True, settings.UI_BUTTON_BORDER
    )
    surface.blit(
        date,
        (rect.right - settings.SAVE_CARD_TITLE_INSET_X - date.get_width(),
         rect.top + settings.SAVE_CARD_TITLE_INSET_Y),
    )

    name_font = _font(settings.FONT_BODY_SIZE)
    name = name_font.render(
        character_label(entry.get("character")), True, settings.UI_TEXT
    )
    surface.blit(
        name,
        (rect.left + settings.SAVE_CARD_TITLE_INSET_X,
         rect.top + settings.SAVE_CARD_TITLE_INSET_Y + settings.SAVE_CARD_NAME_INSET_Y),
    )

    lines = (
        settings.SAVE_STATS_WAVE.format(valor=entry.get("best_wave", 0)),
        settings.SAVE_STATS_RUNS.format(valor=entry.get("runs", 0)),
        settings.SAVE_STATS_TIME.format(valor=_format_time(entry.get("time_total", 0.0))),
    )

    y = rect.top + settings.SAVE_CARD_STATS_INSET_Y
    for line in lines:
        img = small_font.render(line, True, settings.UI_BUTTON_BORDER)
        surface.blit(img, (rect.left + settings.SAVE_CARD_TITLE_INSET_X, y))
        y += settings.SAVE_CARD_STATS_SPACING


def _draw_card(surface, rect, index, entry, selected, confirming):
    """Um cartão completo: moldura, conteúdo e estado de seleção.

    A moldura muda de cor em três situações: selecionado (destaque amarelo),
    confirmação de exclusão (vermelho) e comum (cinza claro).
    """
    fill = settings.UI_BUTTON_FILL_SELECTED if selected else settings.UI_BUTTON_FILL
    pygame.draw.rect(surface, fill, rect, border_radius=settings.SAVE_CARD_RADIUS)

    if confirming:
        border = settings.RED
    elif selected:
        border = settings.UI_HIGHLIGHT
    else:
        border = settings.UI_BUTTON_BORDER

    width = settings.SAVE_CARD_BORDER_WIDTH if selected else settings.UI_LINE_WIDTH
    pygame.draw.rect(
        surface, border, rect, width=width, border_radius=settings.SAVE_CARD_RADIUS
    )

    if entry is None:
        _draw_empty_card(surface, rect, index)
    else:
        _draw_used_card(surface, rect, index, entry)

    if confirming:
        small_font = _font(settings.FONT_SMALL_SIZE)
        warning = small_font.render(
            settings.SAVE_CONFIRM_DELETE_LABEL, True, settings.RED
        )
        surface.blit(warning, warning.get_rect(center=(rect.centerx, rect.bottom - 24)))


def draw(surface, slots, selected=0, confirming_delete=False):
    """Desenha a tela de saves inteira.

    slots             = lista de seis entradas (None nos vazios), vinda de
                        utils/save_manager.load().
    selected          = índice do cartão em foco.
    confirming_delete = True quando o cartão em foco está pedindo confirmação
                        de exclusão.
    """
    _draw_background(surface)

    title_font = _font(settings.FONT_TITLE_SIZE)
    title = title_font.render("Saves", True, settings.UI_TEXT)
    surface.blit(
        title,
        title.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.SAVE_TITLE_Y)),
    )

    subtitle_font = _font(settings.FONT_SMALL_SIZE)
    subtitle = subtitle_font.render(
        settings.SAVE_SUBTITLE_TEXT, True, settings.UI_BUTTON_BORDER
    )
    surface.blit(
        subtitle,
        subtitle.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.SAVE_SUBTITLE_Y)),
    )

    for index in range(slot_count()):
        entry = slots[index] if index < len(slots) else None
        _draw_card(
            surface,
            card_rect(index),
            index,
            entry,
            selected=(index == selected),
            confirming=(confirming_delete and index == selected),
        )

    hint = subtitle_font.render(settings.SAVE_HINT_TEXT, True, settings.UI_BUTTON_BORDER)
    surface.blit(
        hint,
        hint.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.SAVE_HINT_Y)),
    )