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

--------------------------------------------------------------------------
A ARTE DO PAINEL DE ENGENHARIA
--------------------------------------------------------------------------
O painel aceita uma arte própria (assets/sprites/benches/bancada_menu.png), em
pixel art. Ela já traz:
  - a moldura e a faixa de cabeçalho com "Bancada";
  - as 8 linhas, cada uma com o ícone à esquerda;
  - a barra ciano onde o texto é escrito;
  - a coluna estreita da direita, para o status.

POR ISSO NADA DISSO É REDESENHADO QUANDO A ARTE EXISTE. Este módulo escreve
APENAS o que ela não tem:

    1. o NOME de cada ação, à esquerda da barra ciano;
    2. o CUSTO, à direita da barra;
    3. o STATUS, na coluna estreita;
    4. o DESTAQUE da linha selecionada;
    5. o FEEDBACK, abaixo do painel.

O SALDO DE FRAGMENTOS NÃO É ESCRITO AQUI. Ele já aparece no HUD, no canto da
tela, e repetir o número sobre a faixa "Bancada" da arte deixava o cabeçalho
poluído. O jogador vê o saldo o tempo todo, com o painel aberto ou fechado.

--------------------------------------------------------------------------
A GEOMETRIA VERTICAL: 8 LINHAS COM ESPAÇO ENTRE ELAS
--------------------------------------------------------------------------
As linhas da arte NÃO são contíguas: existe uma faixa clara separando uma da
outra. Dividir o corpo em 8 faixas coladas (`altura / 8`) produz o sintoma que
apareceu em tela — o texto desce progressivamente, e a partir da terceira linha
ele já está fora do lugar, porque o erro de cada divisão se acumula.

O cálculo correto tem DOIS componentes:

    altura disponível = BODY_BOTTOM - BODY_TOP
    altura de linha   = (altura disponível - 7 * GAP) / 8
    topo da linha i   = BODY_TOP + i * (altura de linha + GAP)

SETE espaços existem porque oito linhas têm sete vãos entre elas. O espaço vem
de `BENCH_ENGINE_ROW_GAP_PX`, medido em px na escala final — é o número que se
lê da tela, com o grid de calibragem ligado.

--------------------------------------------------------------------------
A GEOMETRIA HORIZONTAL: FAIXA, BARRA E COLUNA
--------------------------------------------------------------------------
A faixa de cada linha pode ser recuada das bordas do painel por
`ROW_INSET_LEFT_PX` e `ROW_INSET_RIGHT_PX`. Sobre a faixa JÁ RECUADA são
aplicados, em fração da largura dela:

    TEXT_LEFT_RATIO .. TEXT_RIGHT_RATIO     barra ciano
    COST_RATIO                              parte direita da barra, do custo
    STATUS_LEFT_RATIO .. STATUS_RIGHT_RATIO  coluna estreita do status

Mexer no recuo move tudo junto: nenhum texto fica para trás.

A coluna de status tem limites PRÓPRIOS, medidos na largura da faixa. Antes ela
herdava o limite da barra e era escrita até a borda do painel — foi o que
cortava "em breve" e "inativo".

--------------------------------------------------------------------------
A BARRA CIANO É DIVIDIDA EM DUAS ZONAS
--------------------------------------------------------------------------
    [ nome ..... ][ vão ][ custo ]

`COST_RATIO` é a fração reservada ao custo; o nome fica com o resto. E
`_fit_text` REDUZ a fonte até caber na zona, então nenhum nome escreve por cima
do preço.

--------------------------------------------------------------------------
MODO DE CALIBRAGEM
--------------------------------------------------------------------------
Com `BENCH_ENGINE_DEBUG_GRID = True`, cada linha é desenhada com retângulos
marcando as zonas:

    magenta = faixa da linha
    ciano   = zona do nome
    amarelo = zona do custo
    verde   = zona do status

Serve para acertar os números contra a arte em uma passada. Não afeta o clique.

--------------------------------------------------------------------------
OS DEMAIS COMPORTAMENTOS
--------------------------------------------------------------------------
ESCALA POR VIZINHO MAIS PRÓXIMO: pygame.transform.scale, não smoothscale —
pixel art ampliada com interpolação vira borrão.

SEM ARTE, O PAINEL ANTIGO: sem o PNG, `draw_engine_panel` chama o caminho de
reserva, que é o desenho anterior por primitivas.

AS ASSINATURAS NÃO MUDAM em nenhum dos dois caminhos. `build_engine_rows`,
`draw_engine_panel`, `engine_row_rect`, `row_rect` e `draw_bench_panel` são
chamadas pelo PlayingState com os mesmos argumentos de antes.

COMO A ARTE É ENCONTRADA: `BENCHES_DIR`, depois `SPRITES_DIR / benches`,
`bench` e `ui`, depois a raiz do projeto. Em cada pasta o nome exato vence; sem
ele, qualquer imagem cujo nome comece por "bancada" é aceita — o que cobre
`bancada_menu.png.png`.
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

# ---------------------------------------------------------------------------
# Reservas da arte
# ---------------------------------------------------------------------------
_DEFAULT_PANEL_IMAGE = "bancada_menu.png"
_DEFAULT_PANEL_HEIGHT = 620
_DEFAULT_BODY_TOP_RATIO = 0.150
_DEFAULT_BODY_BOTTOM_RATIO = 0.985
_DEFAULT_ROW_GAP_PX = 3
_DEFAULT_ROW_INSET_LEFT_PX = 0
_DEFAULT_ROW_INSET_RIGHT_PX = 0
_DEFAULT_TEXT_LEFT_RATIO = 0.175
_DEFAULT_TEXT_RIGHT_RATIO = 0.862
_DEFAULT_COST_RATIO = 0.34
_DEFAULT_STATUS_LEFT_RATIO = 0.872
_DEFAULT_STATUS_RIGHT_RATIO = 0.985

_DEFAULT_LABEL_INSET_PX = 4
_DEFAULT_COST_INSET_PX = 4
_DEFAULT_NUMBER_INSET_PX = 3

# Extensões aceitas ao procurar a arte.
_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".webp"})

# Prefixo aceito quando o nome exato não existe.
_FALLBACK_PREFIX = "bancada"

# Margem vertical do texto dentro da linha, como fração da altura dela.
_ROW_TEXT_MARGIN_RATIO = 0.14

# Vão entre a zona do nome e a do custo, como fração da largura da barra.
_COST_GAP_RATIO = 0.02
_COST_GAP_MIN_PX = 4

# Tamanho mínimo da fonte, ao encolher para caber.
_FIT_MIN_FONT = 9

# Cores do TEXTO sobre a arte. Escuras de propósito: a barra da arte é ciano
# claro, e texto claro sobre ela seria ilegível.
_ART_TEXT = (18, 34, 44)
_ART_TEXT_DIM = (86, 102, 110)
_ART_COST = (58, 34, 20)
_ART_COST_POOR = (150, 42, 38)
_ART_COST_MAX = (40, 78, 42)

# Cores do modo de calibragem.
_GRID_ROW_COLOR = (255, 0, 255)
_GRID_LABEL_COLOR = (0, 230, 255)
_GRID_COST_COLOR = (255, 220, 0)
_GRID_STATUS_COLOR = (0, 255, 130)

# Largura do destaque da linha selecionada.
_SELECT_WIDTH = 3

# Fontes em cache (recriar por frame desperdiça recursos).
_FONT_CACHE = {}

# Arte em cache, por altura.
_PANEL_ART_CACHE = {}

# Garante que o aviso de arte ausente apareça uma vez, não a cada frame.
_ART_WARNED = False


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


def _fit_text(text, max_width, max_size, color, min_size=_FIT_MIN_FONT):
    """Renderiza `text` no MAIOR tamanho que caiba em `max_width`.

    Existe para o texto nunca invadir a zona vizinha. Um nome comprido perde
    alguns pixels de altura de fonte em vez de escrever por cima do preço —
    perder tamanho é feio, sobrepor é ilegível.

    O laço é decrescente e termina em `min_size`: nunca fica infinito, e no
    pior caso devolve o texto pequeno, ainda legível.
    """
    size = max(int(min_size), int(max_size))

    while size > min_size:
        image = _render_text(text, size, color)
        if image.get_width() <= max_width:
            return image
        size -= 1

    return _render_text(text, min_size, color)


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
# Arte do painel de engenharia — busca do arquivo
# ---------------------------------------------------------------------------
def _panel_image_name():
    """Nome do arquivo da arte, ou o padrão."""
    name = getattr(settings, "BENCH_ENGINE_PANEL_IMAGE", None)
    if isinstance(name, str) and name:
        return name
    return _DEFAULT_PANEL_IMAGE


def _panel_height():
    """Altura do painel na tela, limitada à altura da janela."""
    try:
        height = float(
            getattr(settings, "BENCH_ENGINE_PANEL_HEIGHT", _DEFAULT_PANEL_HEIGHT)
        )
    except (TypeError, ValueError):
        height = float(_DEFAULT_PANEL_HEIGHT)
    height = max(120.0, height)
    return int(round(min(height, settings.WINDOW_HEIGHT - 20)))


def _ratio(name, fallback, minimum=0.0, maximum=1.0):
    """Fração de settings, com piso e teto."""
    try:
        value = float(getattr(settings, name, fallback))
    except (TypeError, ValueError):
        value = float(fallback)
    return max(minimum, min(maximum, value))


def _inset(name, fallback, maximum=40):
    """Medida em pixels de settings, com piso em zero."""
    try:
        value = int(getattr(settings, name, fallback))
    except (TypeError, ValueError):
        value = int(fallback)
    return max(0, min(maximum, value))


def _body_top_ratio():
    return _ratio(
        "BENCH_ENGINE_BODY_TOP_RATIO", _DEFAULT_BODY_TOP_RATIO, 0.0, 0.6
    )


def _body_bottom_ratio():
    return _ratio(
        "BENCH_ENGINE_BODY_BOTTOM_RATIO", _DEFAULT_BODY_BOTTOM_RATIO, 0.4, 1.0
    )


def _row_gap_px():
    """Espaço vertical entre duas linhas, em px na escala final.

    O teto de 40 px existe para uma configuração absurda não zerar a altura das
    linhas: com 8 linhas e 7 vãos, um gap grande demais deixaria as faixas com
    altura negativa.
    """
    return _inset("BENCH_ENGINE_ROW_GAP_PX", _DEFAULT_ROW_GAP_PX, maximum=40)


def _row_inset_left():
    return _inset(
        "BENCH_ENGINE_ROW_INSET_LEFT_PX", _DEFAULT_ROW_INSET_LEFT_PX, maximum=80
    )


def _row_inset_right():
    return _inset(
        "BENCH_ENGINE_ROW_INSET_RIGHT_PX", _DEFAULT_ROW_INSET_RIGHT_PX, maximum=80
    )


def _text_left_ratio():
    return _ratio(
        "BENCH_ENGINE_TEXT_LEFT_RATIO", _DEFAULT_TEXT_LEFT_RATIO, 0.0, 0.6
    )


def _text_right_ratio():
    return _ratio(
        "BENCH_ENGINE_TEXT_RIGHT_RATIO", _DEFAULT_TEXT_RIGHT_RATIO, 0.4, 1.0
    )


def _cost_ratio():
    """Fração da barra reservada ao custo, à direita."""
    return _ratio("BENCH_ENGINE_COST_RATIO", _DEFAULT_COST_RATIO, 0.10, 0.60)


def _status_left_ratio():
    return _ratio(
        "BENCH_ENGINE_STATUS_LEFT_RATIO", _DEFAULT_STATUS_LEFT_RATIO, 0.4, 1.0
    )


def _status_right_ratio():
    return _ratio(
        "BENCH_ENGINE_STATUS_RIGHT_RATIO", _DEFAULT_STATUS_RIGHT_RATIO, 0.5, 1.0
    )


def _label_inset():
    return _inset("BENCH_ENGINE_LABEL_INSET_PX", _DEFAULT_LABEL_INSET_PX)


def _cost_inset():
    return _inset("BENCH_ENGINE_COST_INSET_PX", _DEFAULT_COST_INSET_PX)


def _number_inset():
    return _inset(
        "BENCH_ENGINE_NUMBER_INSET_PX", _DEFAULT_NUMBER_INSET_PX, maximum=20
    )


def _debug_grid_enabled():
    """True quando o modo de calibragem está ligado."""
    return bool(getattr(settings, "BENCH_ENGINE_DEBUG_GRID", False))


def _candidate_folders():
    """Pastas onde procurar a arte, em ordem de preferência.

    Todas as leituras de settings são por `getattr`: uma constante ausente
    apenas não entra na lista, em vez de derrubar o import do módulo.
    """
    from pathlib import Path

    folders = []

    def push(value):
        if value is None:
            return
        try:
            path = Path(value)
        except (TypeError, ValueError):
            return
        if path not in folders:
            folders.append(path)

    push(getattr(settings, "BENCHES_DIR", None))

    sprites_dir = getattr(settings, "SPRITES_DIR", None)
    if sprites_dir is not None:
        try:
            base = Path(sprites_dir)
        except (TypeError, ValueError):
            base = None
        if base is not None:
            push(base / "benches")
            push(base / "bench")
            push(base / "ui")

    # A raiz do projeto vem da posição DESTE arquivo: ui/ -> raiz.
    try:
        here = Path(__file__).resolve()
        push(here.parent.parent / "assets" / "sprites" / "benches")
    except (NameError, OSError, ValueError):
        pass

    existing = []
    for folder in folders:
        try:
            if folder.is_dir():
                existing.append(folder)
        except OSError:
            continue

    return existing


def panel_art_path():
    """Caminho da arte do painel, ou None. Diagnóstico.

    NÍVEL 1: nome exato na pasta.
    NÍVEL 2: qualquer imagem cujo nome comece por "bancada" — cobre
             bancada_menu.png.png, bancada_menu_2.png e variações de caixa.
    """
    name = _panel_image_name()

    for folder in _candidate_folders():
        path = folder / name
        try:
            if path.is_file():
                return path
        except OSError:
            pass

        try:
            entries = sorted(folder.iterdir())
        except (OSError, PermissionError):
            continue

        for entry in entries:
            try:
                if not entry.is_file():
                    continue
                if entry.suffix.lower() not in _IMAGE_SUFFIXES:
                    continue
                if entry.stem.lower().startswith(_FALLBACK_PREFIX):
                    return entry
            except (AttributeError, OSError):
                continue

    return None


def _panel_art():
    """Arte escalada para a altura do painel, ou None.

    O cache é por ALTURA: a mesma arte pedida em alturas diferentes precisa de
    imagens diferentes. A escala é por vizinho mais próximo.
    """
    global _ART_WARNED

    height = _panel_height()

    if height in _PANEL_ART_CACHE:
        return _PANEL_ART_CACHE[height]

    path = panel_art_path()
    if path is None:
        if not _ART_WARNED:
            _ART_WARNED = True
            print(
                f"[build_menu] arte do painel NAO encontrada: "
                f"{_panel_image_name()} em assets/sprites/benches/. "
                "O painel sera desenhado por primitivas."
            )
        _PANEL_ART_CACHE[height] = None
        return None

    try:
        image = pygame.image.load(str(path)).convert_alpha()
    except (pygame.error, OSError) as error:
        print(f"[build_menu] falha ao abrir {path}: {error}")
        _PANEL_ART_CACHE[height] = None
        return None

    native_w, native_h = image.get_size()
    if native_h <= 0:
        _PANEL_ART_CACHE[height] = None
        return None

    factor = height / float(native_h)
    size = (max(1, int(round(native_w * factor))), height)

    try:
        scaled = pygame.transform.scale(image, size)
    except (pygame.error, ValueError):
        _PANEL_ART_CACHE[height] = None
        return None

    _PANEL_ART_CACHE[height] = scaled
    return scaled


def clear_art_cache():
    """Descarta a arte em memória. Chamado no F4."""
    global _ART_WARNED
    _PANEL_ART_CACHE.clear()
    _ART_WARNED = False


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


def draw_bench_panel(surface, rows, feedback_text=""):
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
            panel.top
            + settings.BENCH_ROW_START_Y
            + len(rows) * settings.BENCH_ROW_HEIGHT
        )
        feedback = _render_text(
            feedback_text, settings.FONT_HUD_SIZE, settings.UI_HIGHLIGHT
        )
        surface.blit(
            feedback,
            feedback.get_rect(
                midtop=(panel.centerx, rows_bottom + settings.HUD_MARGIN_X)
            ),
        )


# ---------------------------------------------------------------------------
# Bancada de Engenharia (T13) — geometria
# ---------------------------------------------------------------------------
def engine_header_height(panel):
    """Altura da faixa de cabeçalho do painel.

    COM ARTE: é o mesmo ponto onde a primeira linha começa, lido de
    BODY_TOP_RATIO. Não existe mais uma constante de cabeçalho separada — foi
    a diferença entre as duas que fez o texto cair uma faixa acima do ícone.

    SEM ARTE: é o BENCH_ENGINE_ROW_START_Y do painel antigo.
    """
    if _panel_art() is not None:
        return int(round(panel.height * _body_top_ratio()))
    return int(settings.BENCH_ENGINE_ROW_START_Y)


def engine_panel_rect():
    """Retângulo do painel de engenharia, centralizado na tela.

    A largura vem da PROPORÇÃO da arte, não de um número fixo: assim trocar o
    PNG por um mais largo não deixa o texto fora do painel. Sem arte, usa a
    caixa de BENCH_ENGINE_PANEL_SIZE, como antes.
    """
    art = _panel_art()

    if art is not None:
        rect = pygame.Rect(0, 0, art.get_width(), art.get_height())
    else:
        rect = pygame.Rect(0, 0, *settings.BENCH_ENGINE_PANEL_SIZE)

    rect.center = _SCREEN_CENTER
    return rect


def engine_row_rect(index):
    """Retângulo da linha de índice 0..7 dentro do painel de engenharia.

    COM ARTE: as 8 linhas ficam entre BODY_TOP_RATIO e BODY_BOTTOM_RATIO, com
    `ROW_GAP_PX` de espaço entre uma e outra. São SETE vãos para oito linhas:

        altura de linha = (disponível - 7 * gap) / 8
        topo da linha i = BODY_TOP + i * (altura de linha + gap)

    É o desconto do gap que impede o erro de acumular: sem ele, a linha 8
    termina quase um vão inteiro abaixo do lugar.

    Horizontalmente a faixa pode ser recuada das bordas por
    ROW_INSET_LEFT_PX e ROW_INSET_RIGHT_PX.

    SEM ARTE: a geometria antiga, com margem lateral e altura fixa do settings.

    Nos dois casos esta é a MESMA geometria usada no desenho, então a área
    clicável é exatamente a área pintada.
    """
    panel = engine_panel_rect()

    if _panel_art() is not None:
        index = int(index)
        if index < 0 or index >= _ENGINE_ROW_TOTAL:
            return pygame.Rect(panel.right + 1, panel.bottom + 1, 0, 0)

        top_px = panel.top + panel.height * _body_top_ratio()
        bottom_px = panel.top + panel.height * _body_bottom_ratio()

        gap = float(_row_gap_px())
        gaps_total = gap * (_ENGINE_ROW_TOTAL - 1)
        available = max(
            float(_ENGINE_ROW_TOTAL), (bottom_px - top_px) - gaps_total
        )
        row_height = available / float(_ENGINE_ROW_TOTAL)

        row_top = top_px + (row_height + gap) * index
        row_bottom = row_top + row_height

        left = panel.left + _row_inset_left()
        right = panel.right - _row_inset_right()

        return pygame.Rect(
            int(round(left)),
            int(round(row_top)),
            max(1, int(round(right)) - int(round(left))),
            max(1, int(round(row_bottom)) - int(round(row_top))),
        )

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


def _engine_zone_rects(index):
    """Retângulos (nome, custo, status) dentro da linha `index`, no modo ARTE.

    A barra ciano é dividida em DUAS ZONAS, com um vão entre elas:

        [ nome .......... ][ vão ][ custo ]        [ status ]

    Nome e custo nunca compartilham espaço. E o status tem limites PRÓPRIOS
    (STATUS_LEFT_RATIO / STATUS_RIGHT_RATIO), medidos na largura da FAIXA já
    recuada — não herda mais o limite da barra, que era o que cortava
    "em breve" e "inativo" no fim do painel.
    """
    row = engine_row_rect(index)
    width = row.width
    margin_y = int(round(row.height * _ROW_TEXT_MARGIN_RATIO))
    top = row.top + margin_y
    height = max(1, row.height - margin_y * 2)

    bar_left = row.left + int(round(width * _text_left_ratio()))
    bar_right = row.left + int(round(width * _text_right_ratio()))
    bar_width = max(1, bar_right - bar_left)

    gap = max(_COST_GAP_MIN_PX, int(round(bar_width * _COST_GAP_RATIO)))
    cost_width = max(1, int(round(bar_width * _cost_ratio())))
    label_width = max(1, bar_width - cost_width - gap)

    label_rect = pygame.Rect(
        bar_left + _label_inset(),
        top,
        max(1, label_width - _label_inset()),
        height,
    )

    cost_right = bar_left + bar_width - _cost_inset()
    cost_rect = pygame.Rect(
        max(label_rect.right + gap, cost_right - cost_width),
        top,
        cost_width,
        height,
    )

    status_left = row.left + int(round(width * _status_left_ratio()))
    status_right = row.left + int(round(width * _status_right_ratio()))
    status_rect = pygame.Rect(
        status_left,
        top,
        max(1, status_right - status_left),
        height,
    )

    return label_rect, cost_rect, status_rect


def engine_row_count():
    """Quantidade de linhas do painel de engenharia."""
    return _ENGINE_ROW_TOTAL


# ---------------------------------------------------------------------------
# Bancada de Engenharia (T13) — conteúdo
# ---------------------------------------------------------------------------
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

    # 1 — Tipo selecionado para construção. O status é SÓ o nome da torre: o
    # rótulo já diz "Escolher construção", e "atual: " não cabia na coluna
    # estreita sem encolher a fonte até ficar ilegível.
    selected = build_system.selected_kind
    rows.append(
        {
            "label": "Escolher construção",
            "cost": "—",
            "status": tower_names.get(selected, selected),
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
            "cost": f"{int(balance.TOWER_REMOVAL_REFUND * 100)}% reembolso",
            "status": "selecione",
            "enabled": bool(build_system.towers),
        }
    )

    # 6 — Buff: fecha o painel e o próximo clique escolhe a torre.
    rows.append(
        {
            "label": "Aplicar buff",
            "cost": f"{balance.tower_buff_cost(1)} frag",
            "status": "numa torre",
            "enabled": bool(build_system.towers),
        }
    )

    # 7 — Robô coletor: ativar ou melhorar.
    rows.append(_robot_row(robot, economy))

    return rows


# ---------------------------------------------------------------------------
# Bancada de Engenharia (T13) — desenho
# ---------------------------------------------------------------------------
def _cost_color(row):
    """Cor do custo, conforme o estado da linha.

    `no máximo` e `em breve` são estados de conclusão, não de falta de
    dinheiro: ficam na cor de repouso. Só `enabled=False` com custo real é
    "sem recursos".
    """
    status = row.get("status", "")
    if status in ("no máximo", "em breve", "máx", "Nv"):
        return _ART_COST_MAX
    if not row.get("enabled", True):
        return _ART_COST_POOR
    return _ART_COST


def _draw_debug_grid(surface, engine_row):
    """Desenha os retângulos das zonas, para calibragem.

    Ligado por settings.BENCH_ENGINE_DEBUG_GRID. Não interfere no clique: é só
    desenho, e engine_row_rect() continua sendo a fonte da geometria.
    """
    for index in range(_ENGINE_ROW_TOTAL):
        row = engine_row_rect(index)
        label_rect, cost_rect, status_rect = _engine_zone_rects(index)

        pygame.draw.rect(surface, _GRID_ROW_COLOR, row, width=1)
        pygame.draw.rect(surface, _GRID_LABEL_COLOR, label_rect, width=1)
        pygame.draw.rect(surface, _GRID_COST_COLOR, cost_rect, width=1)
        pygame.draw.rect(surface, _GRID_STATUS_COLOR, status_rect, width=1)

        font = _get_font(11)
        tag = font.render(f"{index + 1}", True, _GRID_ROW_COLOR)
        surface.blit(tag, (row.left + 2, row.top + 1))

    if 0 <= engine_row < _ENGINE_ROW_TOTAL:
        pygame.draw.rect(
            surface,
            settings.UI_HIGHLIGHT,
            engine_row_rect(engine_row),
            width=_SELECT_WIDTH,
            border_radius=4,
        )


def _draw_engine_art_rows(surface, rows, engine_row):
    """Escreve as 8 linhas SOBRE a arte, sem redesenhar moldura nem ícones."""
    for index, row in enumerate(rows):
        if index >= _ENGINE_ROW_TOTAL:
            break

        label_rect, cost_rect, status_rect = _engine_zone_rects(index)
        row_abs = engine_row_rect(index)

        enabled = bool(row.get("enabled", True))
        color = _ART_TEXT if enabled else _ART_TEXT_DIM

        # Nome da ação, dentro da zona dele. _fit_text encolhe a fonte até
        # caber, então nenhum nome invade a zona do custo.
        label_max = max(12, int(label_rect.height * 0.60))
        label_img = _fit_text(
            row.get("label", ""), label_rect.width, label_max, color
        )
        surface.blit(
            label_img,
            label_img.get_rect(midleft=(label_rect.left, label_rect.centery)),
        )

        # Custo, dentro da zona dele.
        cost_text = row.get("cost", "")
        if cost_text and cost_text not in ("—",):
            cost_max = max(11, int(cost_rect.height * 0.52))
            cost_img = _fit_text(
                cost_text, cost_rect.width, cost_max, _cost_color(row)
            )
            surface.blit(
                cost_img,
                cost_img.get_rect(midright=(cost_rect.right, cost_rect.centery)),
            )

        # Status, dentro da COLUNA do status.
        status_text = row.get("status", "")
        if status_text:
            status_max = max(10, int(status_rect.height * 0.50))
            status_img = _fit_text(
                status_text, status_rect.width, status_max, color
            )
            surface.blit(status_img, status_img.get_rect(center=status_rect.center))

        # Número do atalho de teclado, no canto do ícone.
        number_size = max(10, int(label_rect.height * 0.42))
        number_img = _render_text(f"{index + 1}", number_size, _ART_TEXT_DIM)
        inset = _number_inset()
        surface.blit(number_img, (row_abs.left + inset, row_abs.top + inset))

        # Destaque da linha selecionada: borda sobre a faixa inteira.
        if index == engine_row:
            pygame.draw.rect(
                surface,
                settings.UI_HIGHLIGHT,
                row_abs.inflate(-2, -2),
                width=_SELECT_WIDTH,
                border_radius=4,
            )


def _draw_engine_legacy(surface, rows, engine_row, feedback):
    """Caminho de reserva: o painel por primitivas, como era antes da arte."""
    _draw_overlay(surface)

    panel = engine_panel_rect()
    _draw_panel_box(surface, panel)
    _draw_panel_header(
        surface,
        panel,
        _ENGINE_TITLE,
        _ENGINE_FOOTER,
        settings.BENCH_ENGINE_ROW_START_Y,
    )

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
        feedback_img = _render_text(
            feedback, settings.FONT_HUD_SIZE, settings.UI_HIGHLIGHT
        )
        surface.blit(
            feedback_img,
            feedback_img.get_rect(midbottom=(panel.centerx, feedback_y)),
        )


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
    """Desenha o painel completo da Bancada de Engenharia.

    COM ARTE: a arte entra e cobre o painel inteiro; por cima dela vão só o
    texto das linhas, o destaque e o feedback.

    SEM ARTE: cai no desenho por primitivas, idêntico ao anterior.

    O SALDO DE FRAGMENTOS NÃO É ESCRITO AQUI: ele já está no HUD do jogo, e
    repetir o número sobre a faixa "Bancada" poluía o cabeçalho da arte. Por
    isso o parâmetro `economy` continua na assinatura (o PlayingState o passa),
    mas este módulo só o usa indiretamente, via build_engine_rows.
    """
    rows = build_engine_rows(sphere, economy, build_system, robot, tower_names)

    art = _panel_art()

    if art is None:
        _draw_engine_legacy(surface, rows, engine_row, feedback)
        return

    _draw_overlay(surface)

    panel = engine_panel_rect()
    surface.blit(art, panel.topleft)

    # --- as 8 linhas ---------------------------------------------------
    _draw_engine_art_rows(surface, rows, engine_row)

    # --- calibragem ----------------------------------------------------
    if _debug_grid_enabled():
        _draw_debug_grid(surface, engine_row)

    # --- feedback, abaixo do painel ------------------------------------
    if feedback:
        feedback_img = _render_text(
            feedback, settings.FONT_HUD_SIZE, settings.UI_HIGHLIGHT
        )
        surface.blit(
            feedback_img,
            feedback_img.get_rect(midtop=(panel.centerx, panel.bottom + 8)),
        )