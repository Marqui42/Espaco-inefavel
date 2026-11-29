"""
ui/build_menu.py
Painéis das bancadas do Espaço Inefável: Bancada de Armas (T12) e Bancada de
Engenharia (T13).

Os painéis são desenhados na tela (sem scroll), sempre centralizados na janela,
qualquer que seja a posição do jogador no mundo. O de armas abre com Tab; o de
engenharia abre com E perto da bancada.

O painel de engenharia tem 8 linhas, na ordem:
1 reparar esfera, 2 escolher construção, 3-5 construir cada torre,
6 remover torre, 7 aplicar buff, 8 Robô coletor (ativar / melhorar).

row_rect() e engine_row_rect() são usados tanto para desenhar quanto para o
clique, para que a área clicável seja exatamente a área desenhada.
"""

import pygame

from config import settings
from config import balance
from entities.tower_types import TOWER_KINDS

_TITLE = "Bancada de Armas"
_FOOTER = "1-6: comprar | Q: trocar slot | ESC ou Tab: fechar"

_ENGINE_TITLE = "Bancada de Engenharia"
_ENGINE_FOOTER = "1-8: agir | ESC: fechar"

_OVERLAY_COLOR = (*settings.UI_OVERLAY_COLOR, settings.OVERLAY_ALPHA)
_SCREEN_CENTER = (settings.WINDOW_WIDTH // 2, settings.WINDOW_HEIGHT // 2)

# Tipos de torre que já têm efeito completo. O Totem ainda não aplica lentidão
# (o inimigo não aceita modificador de velocidade), então não é comprável.
_ACTIVE_TOWER_KINDS = ("torreta_de_detritos", "besta_de_fenda")

# Total de linhas do painel de engenharia (ver o docstring do módulo).
_ENGINE_ROW_TOTAL = 8

# Fontes em cache (recriar por frame desperdiça recursos).
_FONT_CACHE = {}


def _get_font(size):
    """Retorna (e cacheia) uma fonte do Pygame com o tamanho dado."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def _render_text(text, size, color):
    """Renderiza uma linha de texto com a fonte padrão do jogo."""
    return _get_font(size).render(text, True, color)


def _draw_overlay(surface):
    """Escurece o mundo por baixo do painel."""
    overlay = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
    overlay.fill(_OVERLAY_COLOR)
    surface.blit(overlay, (0, 0))


def _draw_panel_box(surface, panel):
    """Desenha a caixa do painel com preenchimento e contorno."""
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_FILL,
        panel,
        border_radius=settings.UI_BOX_RADIUS,
    )
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        panel,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )


def _draw_panel_header(surface, panel, title, footer, row_start_y):
    """Título e dica de teclas de um painel."""
    title_img = _render_text(title, settings.FONT_BODY_SIZE, settings.UI_TEXT)
    surface.blit(
        title_img,
        title_img.get_rect(midtop=(panel.centerx, panel.top + settings.HUD_MARGIN_X)),
    )
    hint = _render_text(footer, settings.FONT_HUD_SIZE, settings.LIGHT_GRAY)
    surface.blit(
        hint,
        hint.get_rect(
            midtop=(panel.centerx, panel.top + row_start_y - settings.HUD_MARGIN_X)
        ),
    )


def _draw_row(surface, rect, number, label, cost, status, color, highlighted, selected_fill):
    """Desenha uma linha de painel: número, rótulo, custo e status."""
    pygame.draw.rect(
        surface,
        selected_fill if highlighted else settings.UI_BUTTON_FILL,
        rect,
        border_radius=settings.UI_BUTTON_RADIUS,
    )
    center_y = rect.centery
    number_img = _render_text(f"{number}", settings.FONT_HUD_SIZE, color)
    label_img = _render_text(label, settings.FONT_HUD_SIZE, color)
    cost_img = _render_text(cost, settings.FONT_HUD_SIZE, color)
    status_img = _render_text(status, settings.FONT_HUD_SIZE, color)

    surface.blit(
        number_img,
        number_img.get_rect(midleft=(rect.left + settings.HUD_MARGIN_X, center_y)),
    )
    surface.blit(
        label_img,
        label_img.get_rect(midleft=(rect.left + settings.BUTTON_GAP, center_y)),
    )
    surface.blit(
        cost_img,
        cost_img.get_rect(midright=(rect.centerx + settings.BUTTON_GAP, center_y)),
    )
    surface.blit(
        status_img,
        status_img.get_rect(midright=(rect.right - settings.HUD_MARGIN_X, center_y)),
    )


# ---------------------------------------------------------------------------
# Bancada de Armas (T12)
# ---------------------------------------------------------------------------
def panel_rect():
    """Retângulo do painel de armas, centralizado na tela."""
    rect = pygame.Rect(0, 0, *settings.BENCH_PANEL_SIZE)
    rect.center = _SCREEN_CENTER
    return rect


def row_rect(index):
    """Retângulo da linha de índice 0..5 dentro do painel de armas."""
    panel = panel_rect()
    top = panel.top + settings.BENCH_ROW_START_Y + index * settings.BENCH_ROW_HEIGHT
    return pygame.Rect(
        panel.left + settings.HUD_MARGIN_X,
        top,
        panel.width - 2 * settings.HUD_MARGIN_X,
        settings.BENCH_ROW_HEIGHT,
    )


def draw_bench_panel(surface, rows, feedback_text):
    """Desenha o painel completo da Bancada de Armas."""
    _draw_overlay(surface)
    panel = panel_rect()
    _draw_panel_box(surface, panel)
    _draw_panel_header(surface, panel, _TITLE, _FOOTER, settings.BENCH_ROW_START_Y)

    for index, row in enumerate(rows):
        rect = row_rect(index)
        color = settings.UI_TEXT if row["enabled"] else settings.LIGHT_GRAY
        _draw_row(
            surface,
            rect,
            index + 1,
            row["label"],
            row["cost"],
            row["status"],
            color,
            row["enabled"],
            settings.UI_BUTTON_FILL_SELECTED,
        )

    if feedback_text:
        rows_bottom = (
            panel.top + settings.BENCH_ROW_START_Y + len(rows) * settings.BENCH_ROW_HEIGHT
        )
        feedback = _render_text(feedback_text, settings.FONT_HUD_SIZE, settings.UI_HIGHLIGHT)
        surface.blit(
            feedback,
            feedback.get_rect(midtop=(panel.centerx, rows_bottom + settings.HUD_MARGIN_X)),
        )


# ---------------------------------------------------------------------------
# Bancada de Engenharia (T13)
# ---------------------------------------------------------------------------
def engine_panel_rect():
    """Retângulo do painel de engenharia, centralizado na tela."""
    rect = pygame.Rect(0, 0, *settings.BENCH_ENGINE_PANEL_SIZE)
    rect.center = _SCREEN_CENTER
    return rect


def engine_row_rect(index):
    """Retângulo da linha de índice 0..7 dentro do painel de engenharia."""
    panel = engine_panel_rect()
    top = (
        panel.top
        + settings.BENCH_ENGINE_ROW_START_Y
        + index * settings.BENCH_ENGINE_ROW_HEIGHT
    )
    return pygame.Rect(
        panel.left + settings.HUD_MARGIN_X,
        top,
        panel.width - 2 * settings.HUD_MARGIN_X,
        settings.BENCH_ENGINE_ROW_HEIGHT,
    )


def engine_row_count():
    """Quantidade de linhas do painel de engenharia."""
    return _ENGINE_ROW_TOTAL


def _format_cost(cost_fragments, cost_essences):
    """Texto do custo, ex.: '55 frag' ou '130 frag + 1 essência'."""
    parts = []
    if cost_fragments > 0:
        parts.append(f"{cost_fragments} frag")
    if cost_essences > 0:
        essencia = "essência" if cost_essences == 1 else "essências"
        parts.append(f"{cost_essences} {essencia}")
    return " + ".join(parts) if parts else "grátis"


def is_tower_available(kind):
    """True se o tipo de torre já tem efeito completo e pode ser comprado."""
    return kind in _ACTIVE_TOWER_KINDS


def _robot_row(robot, economy):
    """Linha 8 do painel: ativar o Robô coletor ou melhorar o nível atual."""
    if not robot.unlocked:
        cost = balance.ROBOT_UNLOCK_COST
        return {
            "label": "Ativar Robô coletor",
            "cost": f"{cost} frag",
            "status": "inativo",
            "enabled": economy.can_afford(cost),
        }

    next_cost = balance.robot_upgrade_cost(robot.level + 1)
    if next_cost is None:
        return {
            "label": "Robô coletor",
            "cost": "—",
            "status": f"Nv {robot.level} (máx)",
            "enabled": False,
        }

    return {
        "label": "Melhorar Robô coletor",
        "cost": f"{next_cost} frag",
        "status": f"Nv {robot.level}",
        "enabled": economy.can_afford(next_cost),
    }


def build_engine_rows(sphere, economy, build_system, robot, tower_names):
    """
    Monta as 8 linhas da Bancada de Engenharia. Cada linha é um dict com
    label, cost, status e enabled. Chamado pelo PlayingState (fonte única).
    """
    rows = []

    # 0 — Reparar esfera.
    if sphere.hp >= sphere.max_hp:
        rows.append(
            {
                "label": "Reparar esfera",
                "cost": "—",
                "status": "no máximo",
                "enabled": False,
            }
        )
    else:
        rows.append(
            {
                "label": "Reparar esfera",
                "cost": (
                    f"{balance.SPHERE_REPAIR_COST_FRAGMENTS} frag = "
                    f"+{balance.SPHERE_REPAIR_HP} HP"
                ),
                "status": "reparo",
                "enabled": economy.can_afford(balance.SPHERE_REPAIR_COST_FRAGMENTS),
            }
        )

    # 1 — Tipo selecionado para construção.
    selected = build_system.selected_kind
    rows.append(
        {
            "label": "Escolher construção",
            "cost": "—",
            "status": f"atual: {tower_names.get(selected, selected)}",
            "enabled": True,
        }
    )

    # 2..4 — Uma linha por tipo de torre.
    for kind in TOWER_KINDS:
        stats = balance.TOWERS[kind]
        name = tower_names.get(kind, kind)
        if not is_tower_available(kind):
            # Totem: a lentidão ainda não existe. Não cobra por torre sem efeito.
            rows.append(
                {
                    "label": f"Construir {name}",
                    "cost": "—",
                    "status": "em breve",
                    "enabled": False,
                }
            )
            continue
        rows.append(
            {
                "label": f"Construir {name}",
                "cost": _format_cost(stats["cost_fragments"], stats["cost_essences"]),
                "status": "construir",
                "enabled": economy.can_afford(
                    stats["cost_fragments"], stats["cost_essences"]
                ),
            }
        )

    # 5 — Remover torre.
    rows.append(
        {
            "label": "Remover torre",
            "cost": f"{int(balance.TOWER_REMOVAL_REFUND * 100)}% de reembolso",
            "status": "selecione a célula",
            "enabled": bool(build_system.towers),
        }
    )

    # 6 — Buff: fecha o painel e o próximo clique escolhe a torre.
    rows.append(
        {
            "label": "Aplicar buff numa construção",
            "cost": f"{balance.tower_buff_cost(1)} frag (1º nível)",
            "status": "clique numa torre",
            "enabled": bool(build_system.towers),
        }
    )

    # 7 — Robô coletor: ativar ou melhorar.
    rows.append(_robot_row(robot, economy))

    return rows


def draw_engine_panel(
    surface,
    engine_row,
    sphere,
    economy,
    build_system,
    robot,
    feedback,
    tower_names,
):
    """Desenha o painel completo da Bancada de Engenharia."""
    _draw_overlay(surface)
    panel = engine_panel_rect()
    _draw_panel_box(surface, panel)
    _draw_panel_header(
        surface, panel, _ENGINE_TITLE, _ENGINE_FOOTER, settings.BENCH_ENGINE_ROW_START_Y
    )

    rows = build_engine_rows(sphere, economy, build_system, robot, tower_names)

    for index, row in enumerate(rows):
        rect = engine_row_rect(index)
        color = settings.UI_TEXT if row["enabled"] else settings.LIGHT_GRAY
        _draw_row(
            surface,
            rect,
            index + 1,
            row["label"],
            row["cost"],
            row["status"],
            color,
            index == engine_row,
            settings.UI_HIGHLIGHT,
        )

    if feedback:
        feedback_y = panel.bottom - settings.BENCH_ENGINE_FEEDBACK_INSET_Y
        feedback_img = _render_text(feedback, settings.FONT_HUD_SIZE, settings.UI_HIGHLIGHT)
        surface.blit(
            feedback_img,
            feedback_img.get_rect(midbottom=(panel.centerx, feedback_y)),
        )