"""
ui/menus.py
Telas de interface do Espaço Inefável (T14): menu principal com seleção de
personagem, pausa, game over, jogo ganho e a caixa de confirmação.

A seleção de personagem acontece SOMENTE no menu, antes da run. Reiniciar
depois de um game over mantém o personagem escolhido; para trocar, é preciso
voltar ao menu.

Cada cartão mostra o retrato do personagem (sprite idle_down ampliado) e os
três modificadores de status. O retrato vem de entities.player.character_portrait,
que devolve None quando o sprite falta — nesse caso o cartão mostra só o texto.

Este módulo é a fonte única da geometria das telas: os rects dos cartões e dos
botões são usados tanto para desenhar quanto para interpretar o clique, então
a área clicável é exatamente a área desenhada.

--------------------------------------------------------------------------
PERSONAGENS BLOQUEADOS
--------------------------------------------------------------------------
Um personagem bloqueado CONTINUA aparecendo no menu, com o cadeado e o
requisito ("Onda 20"). Ele é propaganda do que vem: é a informação que motiva
a próxima run. Esconder o cartão esconderia a própria recompensa.

A REGRA de quem está liberado NÃO mora aqui. Ela mora em
systems/unlock_system.py, e quem a aplica é o MenuState, em _start_game().
Este módulo só DESENHA o que recebe no parâmetro `unlocked`.

POR QUE ASSIM: ui/menus.py é geometria e pintura. Se a regra de bloqueio
estivesse aqui, ela ficaria duplicada entre o desenho e a validação, e as duas
cópias divergiriam — o clássico caso do cartão que parece liberado e recusa o
clique.

COMPATIBILIDADE: `unlocked=None` significa "ninguém bloqueado", que é o
comportamento antigo. Assim este arquivo funciona mesmo antes de o
state_manager passar a lista.

--------------------------------------------------------------------------
DUAS TELAS DE FIM: DERROTA E VITÓRIA
--------------------------------------------------------------------------
draw_game_over() e draw_game_won() compartilham o MESMO layout: título, caixa
de estatísticas, dois botões. A diferença é a cor e o texto do título, e uma
linha extra de fecho na vitória.

POR QUE COMPARTILHAM O LAYOUT: as duas telas fazem a mesma pergunta ("quer
jogar de novo?"), e o jogador chega nelas do mesmo jeito. Mudar a posição dos
botões entre as duas obrigaria a reaprender onde clicar no momento mais
emocional da partida.

A geometria dos botões tem funções próprias (gamewon_*_button_rect) porque o
state_manager as usa para ler o clique. Elas devolvem as MESMAS coordenadas
das de derrota — nomes diferentes, posição igual.
"""

import math

import pygame

from config import settings
from config import balance
from entities.player import character_portrait


# Ordem dos personagens na tela, derivada do balance (sem lista duplicada).
CHARACTER_ORDER = tuple(balance.PLAYER_CHARACTERS.keys())
DEFAULT_CHARACTER = CHARACTER_ORDER[0]

# Nomes exibidos (conteúdo, não balanceamento).
_CHARACTER_DISPLAY_NAMES = {
    "caleb": "Caleb",
    "eva": "Eva",
    "dr_pj": "Dr. PJ",
    "irina": "Irina",
    "sofia": "Sofia",
}

# Onda mínima quando a tabela de desbloqueio não define nada.
_DEFAULT_UNLOCK_WAVE = 1

# Cor do título da vitória. Verde de conclusão, distinto do vermelho de derrota.
_WIN_COLOR = (110, 210, 130)

_CENTER_X = settings.WINDOW_WIDTH // 2
_CENTER_Y = settings.WINDOW_HEIGHT // 2

_FONT_CACHE = {}
_PORTRAIT_CACHE = {}


# ---------------------------------------------------------------------------
# Utilidades de texto e botões
# ---------------------------------------------------------------------------
def _get_font(size):
    """Retorna (e cacheia) a fonte padrão do jogo no tamanho pedido."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def _draw_centered_text(surface, text, size, color, center):
    """Desenha um texto centralizado no ponto informado."""
    img = _get_font(size).render(text, True, color)
    rect = img.get_rect(center=center)
    surface.blit(img, rect)
    return rect


def _button_rect(center, size):
    """Retângulo de um botão centrado no ponto informado."""
    rect = pygame.Rect(0, 0, *size)
    rect.center = center
    return rect


def _draw_button(surface, rect, label, highlighted=False):
    """Desenha um botão com preenchimento, borda e rótulo centrado."""
    fill = (
        settings.UI_BUTTON_FILL_SELECTED if highlighted else settings.UI_BUTTON_FILL
    )
    border = settings.UI_HIGHLIGHT if highlighted else settings.UI_BUTTON_BORDER
    pygame.draw.rect(surface, fill, rect, border_radius=settings.UI_BUTTON_RADIUS)
    pygame.draw.rect(
        surface,
        border,
        rect,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BUTTON_RADIUS,
    )
    _draw_centered_text(
        surface, label, settings.FONT_BODY_SIZE, settings.UI_TEXT, rect.center
    )
    return rect


# ---------------------------------------------------------------------------
# Desbloqueio (leitura da tabela, para o TEXTO do requisito)
# ---------------------------------------------------------------------------
def unlock_wave(key):
    """Onda exigida pelo personagem, lida de balance. Nunca menor que 1.

    Duplicar aqui a leitura da tabela é intencional: este módulo precisa do
    NÚMERO para escrever "Onda 20" no cartão, e importar systems/unlock_system
    só por causa de uma string criaria uma dependência de ui/ para systems/.
    A tabela é a mesma, então o número é sempre o mesmo.
    """
    table = getattr(balance, "CHARACTER_UNLOCK_WAVES", None)
    if not isinstance(table, dict):
        return _DEFAULT_UNLOCK_WAVE
    try:
        return max(_DEFAULT_UNLOCK_WAVE, int(table.get(key, _DEFAULT_UNLOCK_WAVE)))
    except (TypeError, ValueError):
        return _DEFAULT_UNLOCK_WAVE


def requirement_label(key):
    """Texto do requisito no cartão bloqueado: "Onda 20"."""
    return f"Onda {unlock_wave(key)}"


def _unlocked_flags(unlocked):
    """Normaliza o parâmetro `unlocked` em uma lista de booleanos.

    Três casos tolerados:
    - None (ou lista vazia): todos liberados, comportamento anterior;
    - lista mais curta que a ordem dos personagens: o que falta conta como
      liberado, para um cartão novo nunca nascer trancado por omissão;
    - item não-booleano: convertido com bool().
    """
    total = characters_total()
    if not unlocked:
        return [True] * total

    flags = []
    for index in range(total):
        try:
            flags.append(bool(unlocked[index]))
        except (IndexError, TypeError):
            flags.append(True)
    return flags


# ---------------------------------------------------------------------------
# Personagens
# ---------------------------------------------------------------------------
def character_display_name(key):
    """Nome exibido do personagem (ou a própria chave, se desconhecida)."""
    return _CHARACTER_DISPLAY_NAMES.get(key, key)


def characters_total():
    """Quantidade de personagens selecionáveis."""
    return len(CHARACTER_ORDER)


def character_at(index):
    """Chave do personagem no índice informado, com volta circular."""
    return CHARACTER_ORDER[index % len(CHARACTER_ORDER)]


def character_index(key):
    """Índice do personagem na ordem da tela. Desconhecido cai no primeiro."""
    if key in CHARACTER_ORDER:
        return CHARACTER_ORDER.index(key)
    return 0


def _multiplier_text(multiplier):
    """Texto de um modificador: 'padrão', '+20%' ou '-10%'."""
    difference = round((multiplier - 1.0) * 100)
    if difference == 0:
        return "padrão"
    return f"{difference:+d}%"


def character_status_lines(key):
    """Três linhas (rótulo, valor) com Vida, Velocidade e Dano do personagem."""
    char = balance.PLAYER_CHARACTERS[key]
    return (
        ("Vida", _multiplier_text(char["hp_mult"])),
        ("Velocidade", _multiplier_text(char["speed_mult"])),
        ("Dano", _multiplier_text(char["damage_mult"])),
    )


def _cached_portrait(key):
    """Retrato do personagem, carregado uma vez por execução."""
    if key not in _PORTRAIT_CACHE:
        _PORTRAIT_CACHE[key] = character_portrait(key, settings.CARD_PORTRAIT_SIZE)
    return _PORTRAIT_CACHE[key]


def character_card_rect(index):
    """Retângulo do cartão de personagem no índice informado."""
    width, height = settings.MENU_CHARACTER_CARD_SIZE
    gap = settings.MENU_CHARACTER_CARD_GAP
    total = characters_total() * width + (characters_total() - 1) * gap
    left = _CENTER_X - total // 2
    return pygame.Rect(
        left + index * (width + gap),
        settings.MENU_CHARACTER_CARD_TOP_Y,
        width,
        height,
    )


def character_card_at(pos):
    """Índice do cartão sob o ponto informado, ou None."""
    for index in range(characters_total()):
        if character_card_rect(index).collidepoint(pos):
            return index
    return None


def _draw_lock_icon(surface, center, size, color):
    """Cadeado desenhado com primitivas: arco no topo, corpo arredondado.

    Sem asset novo de propósito. Um PNG a mais seria mais um arquivo para
    faltar no build; quatro chamadas de pygame.draw resolvem, escalam junto com
    o cartão e nunca aparecem como "sprite ausente".
    """
    size = max(10, int(size))

    body_w = size
    body_h = int(size * 0.72)
    body = pygame.Rect(0, 0, body_w, body_h)
    body.center = (int(center[0]), int(center[1] + size * 0.26))

    shackle_w = int(body_w * 0.60)
    shackle_h = int(body_h * 0.92)
    shackle = pygame.Rect(0, 0, shackle_w, shackle_h)
    shackle.midbottom = (int(center[0]), body.top + 2)

    # Arco de 0 a pi é a metade de CIMA do retângulo — o gancho do cadeado.
    pygame.draw.arc(surface, color, shackle, 0.0, math.pi, max(2, size // 8))
    pygame.draw.rect(surface, color, body, border_radius=max(2, size // 6))

    # Fechadura: um furo escuro no meio do corpo.
    hole_radius = max(1, size // 8)
    pygame.draw.circle(surface, settings.BACKGROUND_COLOR, body.center, hole_radius)


def _draw_locked_card_body(surface, rect, key, portrait, portrait_center_y):
    """Parte do cartão bloqueado: retrato escurecido, cadeado e requisito.

    O retrato NÃO é escondido: escurecer preserva a silhueta e dá ao jogador a
    informação de quem é. O cadeado diz "existe, mas ainda não"; o requisito diz
    o quanto falta.
    """
    if portrait is not None:
        portrait_rect = portrait.get_rect(center=(rect.centerx, portrait_center_y))
        surface.blit(portrait, portrait_rect)
    else:
        # Sem arte: um retângulo vazio mantém a área do cadeado previsível.
        portrait_rect = pygame.Rect(0, 0, *settings.CARD_PORTRAIT_SIZE)
        portrait_rect.center = (rect.centerx, portrait_center_y)

    scrim = pygame.Surface(portrait_rect.size, pygame.SRCALPHA)
    scrim.fill(
        (
            *settings.UI_OVERLAY_COLOR,
            min(255, int(settings.OVERLAY_ALPHA * 0.92)),
        )
    )
    surface.blit(scrim, portrait_rect)

    _draw_lock_icon(
        surface,
        portrait_rect.center,
        settings.CARD_PORTRAIT_SIZE[0] // 4,
        settings.UI_HIGHLIGHT,
    )

    _draw_centered_text(
        surface,
        character_display_name(key),
        settings.FONT_BODY_SIZE,
        settings.LIGHT_GRAY,
        (rect.centerx, rect.top + settings.CARD_NAME_TOP_INSET_Y),
    )

    # O requisito ocupa a linha do MEIO do bloco de status, que é onde o olho
    # procura a informação principal do cartão.
    _draw_centered_text(
        surface,
        requirement_label(key),
        settings.FONT_BODY_SIZE,
        settings.UI_HIGHLIGHT,
        (
            rect.centerx,
            rect.top + settings.CARD_STATS_START_Y + settings.CARD_STATS_LINE_SPACING,
        ),
    )


def _draw_character_card(surface, index, key, selected, unlocked=True):
    """Desenha um cartão: número do atalho, retrato, nome e os três status.

    `unlocked=False` troca os status pelo cadeado e pelo requisito. A moldura e
    o número continuam iguais: o cartão bloqueado é o MESMO cartão, então ele
    mantém a posição e a área clicável — navegar até ele continua funcionando.
    """
    rect = character_card_rect(index)

    fill = settings.UI_BUTTON_FILL_SELECTED if selected else settings.UI_BUTTON_FILL
    border = settings.UI_HIGHLIGHT if selected else settings.UI_BUTTON_BORDER
    border_width = (
        settings.CARD_SELECTED_LINE_WIDTH if selected else settings.UI_LINE_WIDTH
    )

    pygame.draw.rect(surface, fill, rect, border_radius=settings.UI_BOX_RADIUS)
    pygame.draw.rect(
        surface,
        border,
        rect,
        width=border_width,
        border_radius=settings.UI_BOX_RADIUS,
    )

    # Número do atalho de teclado no canto superior esquerdo.
    number_img = _get_font(settings.FONT_SMALL_SIZE).render(
        f"{index + 1}", True, settings.LIGHT_GRAY
    )
    surface.blit(
        number_img,
        (
            rect.left + settings.CARD_NUMBER_INSET_X,
            rect.top + settings.CARD_NUMBER_INSET_X,
        ),
    )

    portrait = _cached_portrait(key)
    portrait_center_y = (
        rect.top
        + settings.CARD_PORTRAIT_TOP_INSET_Y
        + (settings.CARD_PORTRAIT_SIZE[1] // 2)
    )

    if not unlocked:
        _draw_locked_card_body(surface, rect, key, portrait, portrait_center_y)
        return

    # --- cartão liberado: o desenho original, sem alteração ---
    if portrait is not None:
        surface.blit(
            portrait, portrait.get_rect(center=(rect.centerx, portrait_center_y))
        )

    _draw_centered_text(
        surface,
        character_display_name(key),
        settings.FONT_BODY_SIZE,
        settings.UI_TEXT,
        (rect.centerx, rect.top + settings.CARD_NAME_TOP_INSET_Y),
    )

    y = rect.top + settings.CARD_STATS_START_Y
    inset = settings.HUD_MARGIN_X
    for label, value in character_status_lines(key):
        label_img = _get_font(settings.FONT_HUD_SIZE).render(
            label, True, settings.LIGHT_GRAY
        )
        value_color = settings.UI_TEXT if value == "padrão" else settings.UI_HIGHLIGHT
        value_img = _get_font(settings.FONT_HUD_SIZE).render(value, True, value_color)
        surface.blit(label_img, (rect.left + inset, y))
        surface.blit(
            value_img,
            value_img.get_rect(topright=(rect.right - inset, y)),
        )
        y += settings.CARD_STATS_LINE_SPACING


# ---------------------------------------------------------------------------
# Botões das telas (fonte única da geometria)
# ---------------------------------------------------------------------------
def play_button_rect():
    """Botão 'Jogar' do menu principal."""
    return _button_rect(
        (_CENTER_X, settings.MENU_PLAY_BUTTON_Y), settings.PLAY_BUTTON_SIZE
    )


def pause_resume_button_rect():
    """Botão 'Continuar' da tela de pausa."""
    return _button_rect(
        (_CENTER_X, settings.PAUSE_RESUME_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def pause_menu_button_rect():
    """Botão 'Menu' da tela de pausa."""
    return _button_rect(
        (_CENTER_X, settings.PAUSE_MENU_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def gameover_restart_button_rect():
    """Botão 'Reiniciar' da tela de game over."""
    return _button_rect(
        (_CENTER_X, settings.GAMEOVER_RESTART_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def gameover_menu_button_rect():
    """Botão 'Menu' da tela de game over."""
    return _button_rect(
        (_CENTER_X, settings.GAMEOVER_MENU_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def gamewon_restart_button_rect():
    """Botão 'Jogar de novo' da tela de vitória.

    Mesmas coordenadas do botão de reinício da derrota: as duas telas têm o
    mesmo layout, e o jogador não deve reaprender onde clicar.
    """
    return gameover_restart_button_rect()


def gamewon_menu_button_rect():
    """Botão 'Menu' da tela de vitória."""
    return gameover_menu_button_rect()


# ---------------------------------------------------------------------------
# Caixa de confirmação
# ---------------------------------------------------------------------------
def confirm_box_geometry():
    """Retângulos da caixa de confirmação: caixa, botão Sim, botão Não."""
    box = pygame.Rect(0, 0, *settings.CONFIRM_BOX_SIZE)
    box.center = (_CENTER_X, _CENTER_Y)

    total_width = settings.BUTTON_SIZE[0] * 2 + settings.BUTTON_GAP
    left = box.centerx - total_width // 2
    button_y = box.bottom - settings.BUTTON_SIZE[1] - settings.CONFIRM_BUTTON_INSET_Y

    sim_rect = pygame.Rect(left, button_y, *settings.BUTTON_SIZE)
    nao_rect = pygame.Rect(
        left + settings.BUTTON_SIZE[0] + settings.BUTTON_GAP,
        button_y,
        *settings.BUTTON_SIZE,
    )
    return box, sim_rect, nao_rect


def draw_confirm_box(surface, selected, title="Deseja realmente sair?"):
    """Escurece a tela e desenha a caixa de confirmação."""
    box, sim_rect, nao_rect = confirm_box_geometry()

    overlay = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
    overlay.fill((*settings.UI_OVERLAY_COLOR, settings.OVERLAY_ALPHA))
    surface.blit(overlay, (0, 0))

    pygame.draw.rect(
        surface, settings.UI_BUTTON_FILL, box, border_radius=settings.UI_BOX_RADIUS
    )
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        box,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )

    _draw_centered_text(
        surface,
        title,
        settings.FONT_BODY_SIZE,
        settings.UI_TEXT,
        (box.centerx, box.y + settings.CONFIRM_TITLE_INSET_Y),
    )

    for rect, label, index in ((sim_rect, "Sim", 0), (nao_rect, "Não", 1)):
        _draw_button(surface, rect, label, highlighted=(index == selected))

    return sim_rect, nao_rect


def handle_confirm_event(event, selected, sim_rect, nao_rect):
    """Interpreta um evento na caixa de confirmação.

    Retorna (nova_seleção, ação), onde ação é None, 'confirm' ou 'cancel'.
    """
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            return selected, "cancel"
        if event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            return 1 - selected, None
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return selected, ("confirm" if selected == 0 else "cancel")
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        if sim_rect.collidepoint(event.pos):
            return selected, "confirm"
        if nao_rect.collidepoint(event.pos):
            return selected, "cancel"

    return selected, None


# ---------------------------------------------------------------------------
# Telas
# ---------------------------------------------------------------------------
def draw_menu(
    surface,
    selected_index,
    confirm_quit=False,
    confirm_selection=1,
    unlocked=None,
    best_wave=0,
):
    """Desenha o menu principal com a seleção de personagem.

    `unlocked` é uma lista de booleanos NA ORDEM de CHARACTER_ORDER, montada
    por systems/unlock_system.py a partir do recorde do save. None significa
    "ninguém bloqueado", que é o comportamento anterior a este sistema.

    `best_wave` é o recorde, mostrado na linha de dica. Ele NÃO decide nada
    aqui — quem decide é a lista acima. Receber os dois serve para o menu ser
    capaz de explicar o estado, não para recalcular a regra.
    """
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        settings.WINDOW_TITLE,
        settings.FONT_TITLE_SIZE,
        settings.UI_TEXT,
        (_CENTER_X, settings.MENU_TITLE_Y),
    )
    _draw_centered_text(
        surface,
        "Proteja a máquina do tempo das anomalias",
        settings.FONT_BODY_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.MENU_SUBTITLE_Y),
    )
    _draw_centered_text(
        surface,
        "Escolha o personagem",
        settings.FONT_HUD_SIZE,
        settings.UI_TEXT,
        (
            _CENTER_X,
            settings.MENU_CHARACTER_CARD_TOP_Y
            - settings.MENU_CHARACTER_LABEL_OFFSET_Y,
        ),
    )

    flags = _unlocked_flags(unlocked)

    for index, key in enumerate(CHARACTER_ORDER):
        _draw_character_card(
            surface,
            index,
            key,
            index == selected_index,
            unlocked=flags[index],
        )

    _draw_button(surface, play_button_rect(), "Jogar")

    # "ESC: voltar" — no menu o ESC sobe para o título, não fecha o jogo. A
    # única saída do programa é o ESC na tela inicial.
    _draw_centered_text(
        surface,
        "A/D ou ←/→: escolher  |  1-5: escolher  |  Enter: jogar  |  ESC: voltar",
        settings.FONT_SMALL_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.MENU_HINT_Y),
    )

    if confirm_quit:
        draw_confirm_box(surface, confirm_selection)


def draw_pause(surface, confirm_quit=False, confirm_selection=1):
    """Desenha a tela de pausa."""
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        "PAUSADO",
        settings.FONT_TITLE_SIZE,
        settings.UI_TEXT,
        (_CENTER_X, settings.PAUSE_TITLE_Y),
    )

    _draw_button(surface, pause_resume_button_rect(), "Continuar")
    _draw_button(surface, pause_menu_button_rect(), "Menu")

    _draw_centered_text(
        surface,
        "ESC: menu",
        settings.FONT_HUD_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.PAUSE_HINT_Y),
    )

    if confirm_quit:
        draw_confirm_box(surface, confirm_selection)


def format_run_stats(stats):
    """Transforma o dicionário de estatísticas da run em linhas de texto."""
    if not stats:
        stats = {}

    def value_or_dash(value):
        return "-" if value is None else str(value)

    character = character_display_name(stats.get("character") or "-")

    time_survived = stats.get("time_survived")
    time_str = "-" if time_survived is None else f"{time_survived:.1f}s"

    return [
        f"Personagem: {character}",
        f"Tempo sobrevivido: {time_str}",
        f"Onda alcançada: {value_or_dash(stats.get('wave'))}",
        f"Mortes: {value_or_dash(stats.get('deaths'))}",
        f"Abates: {value_or_dash(stats.get('kills'))}",
        f"Fragmentos: {value_or_dash(stats.get('fragments'))}",
        f"Essências: {value_or_dash(stats.get('essences'))}",
    ]


def _draw_stats_box(surface):
    """Caixa de estatísticas do fim de jogo. Devolve (rect, x, y_inicial).

    Extraída porque derrota e vitória usam a MESMA caixa. Uma cópia em cada
    função sairia de sincronia na primeira mudança de estilo.
    """
    box = pygame.Rect(0, 0, *settings.GAMEOVER_STATS_BOX_SIZE)
    box.center = (_CENTER_X, settings.GAMEOVER_STATS_BOX_CENTER_Y)

    pygame.draw.rect(
        surface, settings.UI_BUTTON_FILL, box, border_radius=settings.UI_BOX_RADIUS
    )
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        box,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )

    x = box.left + settings.GAMEOVER_STATS_TEXT_INSET_X
    y = box.top + settings.GAMEOVER_STATS_LINE1_INSET_Y
    return box, x, y


def draw_game_over(surface, stats):
    """Desenha a tela de fim de jogo por DERROTA."""
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        "FIM DE JOGO",
        settings.FONT_TITLE_SIZE,
        settings.RED,
        (_CENTER_X, settings.GAMEOVER_TITLE_Y),
    )

    _, x, y = _draw_stats_box(surface)
    for line in format_run_stats(stats):
        img = _get_font(settings.FONT_HUD_SIZE).render(line, True, settings.UI_TEXT)
        surface.blit(img, (x, y))
        y += settings.GAMEOVER_STATS_LINE_SPACING

    _draw_button(surface, gameover_restart_button_rect(), "Reiniciar")
    _draw_button(surface, gameover_menu_button_rect(), "Menu")

    _draw_centered_text(
        surface,
        "Reiniciar mantém o personagem  |  Menu para trocar",
        settings.FONT_SMALL_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.GAMEOVER_MENU_BUTTON_Y + 52),
    )


def draw_game_won(surface, stats):
    """Desenha a tela de VITÓRIA: o chefe final caiu.

    Mesmo layout da derrota, com três diferenças deliberadas:
      1. título em verde, "JOGO GANHO" — a cor é o primeiro sinal, lido antes
         de qualquer palavra;
      2. uma linha de fecho abaixo do título, que dá sentido à conquista;
      3. o botão diz "Jogar de novo" em vez de "Reiniciar", porque reiniciar
         sugere repetir uma tentativa que falhou.
    """
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        "JOGO GANHO",
        settings.FONT_TITLE_SIZE,
        _WIN_COLOR,
        (_CENTER_X, settings.GAMEOVER_TITLE_Y),
    )

    _draw_centered_text(
        surface,
        "O Devorador caiu. O tempo está a salvo.",
        settings.FONT_BODY_SIZE,
        settings.UI_TEXT,
        (_CENTER_X, settings.GAMEOVER_TITLE_Y + 46),
    )

    _, x, y = _draw_stats_box(surface)
    for line in format_run_stats(stats):
        img = _get_font(settings.FONT_HUD_SIZE).render(line, True, settings.UI_TEXT)
        surface.blit(img, (x, y))
        y += settings.GAMEOVER_STATS_LINE_SPACING

    _draw_button(surface, gamewon_restart_button_rect(), "Jogar de novo")
    _draw_button(surface, gamewon_menu_button_rect(), "Menu")

    _draw_centered_text(
        surface,
        "Escolha outro personagem ou tente outra vez",
        settings.FONT_SMALL_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.GAMEOVER_MENU_BUTTON_Y + 52),
    )