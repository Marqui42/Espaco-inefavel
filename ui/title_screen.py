"""
ui/title_screen.py
Menu inicial (tela de título), tela de Configurações, tela de Créditos e
tutorial do Espaço Inefável.

Este módulo é AUTOSSUFICIENTE: não conhece o estado do jogo, não guarda
progresso e não altera nada. Só desenha e informa a geometria dos botões, para
o core/state_manager.py decidir o que fazer com cada clique.

DUAS CAMADAS PARA CADA ELEMENTO DA TELA INICIAL
Cada peça (fundo, lua, nuvem, título, botão) tenta primeiro um SPRITE em
assets/sprites/ui/. Se o arquivo não existir, desenha a versão procedural com
as cores e posições de config/settings.py.

NOMES DE SPRITE RECONHECIDOS (busca em sprites/ui/ e na raiz de sprites/):
    título ........ titulo_inicial.png
    nuvem ......... nuvem.png
    botões ........ botao_jogar.png / botao_configuracao.png / botao_credito.png
    fundo ......... tela_inicial.png / menu_bg.png / fundo_menu.png / ...
    lua ........... lua.png / moon.png

A NUVEM NUNCA É DISTORCIDA
O sprite da nuvem é carregado no TAMANHO NATIVO e, quando precisa crescer,
usa um multiplicador UNIFORME (`scale` da camada). Não existe par
(largura, altura) por camada justamente para não haver como esticar a arte:
largura e altura sempre andam juntas. Com scale = 1.0 o sprite é desenhado
exatamente como está no arquivo.

POR QUE AS NUVENS NÃO APARECIAM
A função de fundo RETORNava logo depois de pintar o sprite de fundo, e as
nuvens ficavam no trecho pulado. Bastava existir um tela_inicial.png em
sprites/ui/ para a cena animada desaparecer por completo. Agora o fundo é
pintado primeiro e as nuvens são desenhadas DEPOIS, sempre — controlado por
TITLE_CLOUD_ALWAYS_VISIBLE. Além disso, a nuvem procedural passou a usar cor
CLARA: antes era azul escuro sobre azul escuro, praticamente invisível.

TRÊS TEMPOS DIFERENTES, E POR QUE CADA UM MORA ONDE MORA
1. NUVENS — animam SEMPRE, com o relógio do pygame (pygame.time.get_ticks()).
   São ambiente: não dependem do mouse nem do estado do jogo.
2. HOVER DOS BOTÕES — anima SÓ no item sob o cursor, e o tempo chega de fora
   (hover_elapsed, vindo do TitleState), que zera o contador quando o cursor
   sai.
3. CAPTURA ESTÁTICA — qualquer função de desenho pode receber
   `cloud_elapsed` explicitamente, para congelar as nuvens numa posição.

ESCALA DOS BOTÕES — PROPORCIONAL
TITLE_BUTTON_SCALE multiplica os dois eixos; TITLE_BUTTON_SCALE_Y existe apenas
como ajuste opcional e fica em 1.0. Dobrar a altura sozinha esticava a arte, e
foi abandonado: agora largura e altura crescem juntas. O retângulo de clique
nasce do quadro já escalado, então hover e clique continuam batendo com o que
está desenhado.

ANIMAÇÃO DE HOVER (FOLHA DE SPRITES)
A grade de recorte vem de settings.TITLE_BUTTON_SHEETS — com `columns`, `rows`
e, opcionalmente, `frame_size` (tamanho de UM quadro), que reproduz o recorte
por passo fixo de um `tira(nome, quantidade, largura, altura, ...)`.
TITLE_BUTTON_HOVER_FPS define a velocidade e, por padrão, a sequência TOCA UMA
VEZ e congela no último quadro.

FLUXO (decidido no StateManager, não aqui):
    título -> Jogar -> tutorial (só na primeira vez) -> segundo menu -> jogo
    título -> Configurações / Créditos -> volta ao título
    ao morrer, o jogador volta ao segundo menu, não ao título.
"""

import pygame

from config import settings


# Cache de fontes por tamanho: criar fonte a cada frame é caro.
_FONT_CACHE = {}

# Cache de sprites já resolvidos. O valor None marca "procurei e não existe".
_SPRITE_CACHE = {}

_IMAGE_SUFFIXES = (".png", ".webp", ".bmp", ".jpg", ".jpeg")

# Candidatos por elemento, em ordem de preferência. O primeiro nome de cada
# lista é a arte oficial do projeto; os seguintes são alternativas históricas.
_SPRITE_NAMES = {
    "background": (
        "tela_inicial.png",
        "menu_bg.png",
        "fundo_menu.png",
        "title_bg.png",
        "background.png",
    ),
    "moon": ("lua.png", "moon.png"),
    "cloud": (
        "nuvem.png",
        "titulo_tela_inicial_nuvem.png",
        "cloud.png",
        "nuvens.png",
    ),
    "title": (
        "titulo_inicial.png",
        "titulo.png",
        "title.png",
        "logo.png",
        "o_espaco_inefavel.png",
    ),
    "button_play": (
        "botao_jogar.png",
        "btn_jogar.png",
        "jogar.png",
    ),
    "button_settings": (
        "botao_configuracao.png",
        "botao_configracao.png",   # grafia alternativa, mantida por segurança
        "botao_configuracoes.png",
        "btn_configuracoes.png",
        "configuracoes.png",
    ),
    "button_credits": (
        "botao_credito.png",
        "botao_creditos.png",
        "btn_creditos.png",
        "creditos.png",
    ),
}

# Chaves de botão na MESMA ordem de settings.TITLE_MENU_LABELS.
_BUTTON_SPRITE_KEYS = ("button_play", "button_settings", "button_credits")

# Grade de emergência, usada quando settings.TITLE_BUTTON_SHEETS não cobre um
# índice. 1x1 significa "a arte inteira é um quadro só".
_DEFAULT_SHEET = {"columns": 1, "rows": 1, "frame_size": None}


# ---------------------------------------------------------------------------
# Carregamento de sprites
# ---------------------------------------------------------------------------
def _sprite_folders():
    """Pastas onde procurar a arte de UI, em ordem de preferência."""
    folders = []
    for name in ("SPRITES_UI", "SPRITES_DIR"):
        folder = getattr(settings, name, None)
        if folder is not None and folder not in folders:
            folders.append(folder)
    return folders


def _find_sprite(key):
    """Caminho do sprite de um elemento, ou None. Procurado uma vez por exec."""
    if key in _SPRITE_CACHE:
        return _SPRITE_CACHE[key]

    found = None
    for folder in _sprite_folders():
        if not folder.is_dir():
            continue
        for name in _SPRITE_NAMES.get(key, ()):
            candidate = folder / name
            if candidate.is_file():
                found = candidate
                break
        if found is not None:
            break

    _SPRITE_CACHE[key] = found
    return found


def _load_sprite(key, size=None):
    """Surface do elemento, opcionalmente escalada. None se não há arte.

    O cache é indexado por (chave, tamanho). Sem isso, um sprite reutilizado em
    dois tamanhos diferentes seria escalado de novo a cada frame.
    """
    cache_key = (key, tuple(size) if size is not None else None)
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    path = _find_sprite(key)
    if path is None:
        _SPRITE_CACHE[cache_key] = None
        return None

    try:
        surface = pygame.image.load(str(path))
        try:
            surface = surface.convert_alpha()
        except Exception:
            pass
    except Exception:
        _SPRITE_CACHE[cache_key] = None
        return None

    if size is not None and surface.get_size() != size:
        # pygame.transform.scale usa vizinho mais próximo, o correto para pixel
        # art: interpolação suave borraria as bordas.
        surface = pygame.transform.scale(surface, (max(1, size[0]), max(1, size[1])))

    _SPRITE_CACHE[cache_key] = surface
    return surface


def _button_scale():
    """(escala_x, escala_y) dos quadros dos botões.

    A escala vertical é o produto das duas constantes, mas TITLE_BUTTON_SCALE_Y
    fica em 1.0 por padrão: dobrar só a altura esticava a arte. Quem manda no
    tamanho é TITLE_BUTTON_SCALE, aplicado igual nos dois eixos.
    """
    scale_x = max(0.1, float(getattr(settings, "TITLE_BUTTON_SCALE", 1.0)))
    scale_y = scale_x * max(0.1, float(getattr(settings, "TITLE_BUTTON_SCALE_Y", 1.0)))
    return scale_x, scale_y


def sprite_debug_report():
    """Relato em texto do que o carregamento encontrou.

    Use no terminal, na raiz do projeto:
        py -c "from ui.title_screen import sprite_debug_report; print(sprite_debug_report())"
    """
    lines = ["Pastas: " + ", ".join(str(f) for f in _sprite_folders())]

    for key in _SPRITE_NAMES:
        path = _find_sprite(key)
        lines.append(f"{key}: {path.name if path else 'NAO ENCONTRADO'}")

    cloud_path = _find_sprite("cloud")
    cloud_native = _load_sprite("cloud")
    if cloud_native is not None:
        lines.append(f"nuvem tamanho nativo: {cloud_native.get_size()}")
    else:
        lines.append(
            f"nuvem tamanho de reserva: {getattr(settings, 'TITLE_CLOUD_FALLBACK_SIZE', (162, 63))}"
        )

    for index, key in enumerate(_BUTTON_SPRITE_KEYS):
        layout = _sheet_layout(index)
        frames = _load_button_frames(index)
        count = len(frames) if frames else 0
        size = frames[0].get_size() if frames else None
        lines.append(
            f"{key} grade: {layout['columns']}x{layout['rows']}"
            f" | quadros lidos: {count} | tamanho final: {size}"
        )

    scale_x, scale_y = _button_scale()
    lines.append(f"escala dos botões: x={scale_x} y={scale_y}")

    layers = getattr(settings, "TITLE_CLOUD_LAYERS", ())
    lines.append(
        f"nuvens: {len(layers)} camadas | "
        f"ligadas={getattr(settings, 'TITLE_CLOUD_ENABLED', True)} | "
        f"sobre o fundo={getattr(settings, 'TITLE_CLOUD_ALWAYS_VISIBLE', True)} | "
        f"sprite={'SIM' if cloud_path else 'NAO (procedural)'}"
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Folha de sprites dos botões
# ---------------------------------------------------------------------------
def _sheet_layout(index):
    """Grade da folha de um botão: colunas, linhas e tamanho do quadro."""
    sheets = getattr(settings, "TITLE_BUTTON_SHEETS", ())
    layout = sheets[index] if 0 <= index < len(sheets) else _DEFAULT_SHEET

    columns = max(1, int(layout.get("columns", 1)))
    rows = max(1, int(layout.get("rows", 1)))
    frame_size = layout.get("frame_size")
    if frame_size is not None:
        frame_size = (max(1, int(frame_size[0])), max(1, int(frame_size[1])))

    return {"columns": columns, "rows": rows, "frame_size": frame_size}


def _slice_grid(sheet, columns, rows, frame_size=None):
    """Fatia a folha em quadros, lidos em GRADE de `columns` x `rows`.

    Duas formas de recorte, e a escolha é automática:

    1. FRAME_SIZE INFORMADO (recomendado): cada quadro ocupa exatamente
       frame_size, começando no canto superior esquerdo e avançando esse passo.
    2. SEM FRAME_SIZE: a folha é dividida em partes iguais. A sobra de pixels
       fica com a última coluna e a última linha.

    Devolve [sheet] quando a grade é 1x1 — aí a arte é um quadro só.
    """
    if columns <= 1 and rows <= 1 and frame_size is None:
        return [sheet]

    sheet_width, sheet_height = sheet.get_size()
    if sheet_width <= 0 or sheet_height <= 0:
        return [sheet]

    if frame_size is not None:
        cell_width, cell_height = frame_size
    else:
        cell_width = sheet_width // columns
        cell_height = sheet_height // rows

    if cell_width <= 0 or cell_height <= 0:
        return [sheet]

    frames = []
    for row in range(rows):
        for column in range(columns):
            left = column * cell_width
            top = row * cell_height

            # Quadro que sairia da folha é descartado. Melhor perder o último
            # quadro do que estourar um índice inválido.
            if left + cell_width > sheet_width or top + cell_height > sheet_height:
                continue

            rect = pygame.Rect(left, top, cell_width, cell_height)
            frames.append(sheet.subsurface(rect).copy())

    return frames or [sheet]


def _scale_frames(frames, scale_x, scale_y):
    """Aplica a MESMA escala a todos os quadros.

    Largura e altura recebem o mesmo fator (TITLE_BUTTON_SCALE_Y = 1.0 por
    padrão), porque escalar só um eixo deforma a arte. Um fator por quadro
    faria o botão mudar de dimensão no meio da animação e o texto dançaria.
    """
    if not frames:
        return list(frames)
    if scale_x == 1.0 and scale_y == 1.0:
        return list(frames)

    return [
        pygame.transform.scale(
            frame,
            (
                max(1, int(frame.get_width() * scale_x)),
                max(1, int(frame.get_height() * scale_y)),
            ),
        )
        for frame in frames
    ]


def _load_button_frames(index):
    """Quadros de um item do menu, recortados e escalados. None se não há arte.

    O cache é por (chave, grade, escalas): o recorte roda uma vez por execução,
    nunca a cada quadro da animação.
    """
    if index >= len(_BUTTON_SPRITE_KEYS):
        return None

    key = _BUTTON_SPRITE_KEYS[index]
    native = _load_sprite(key)
    if native is None:
        return None

    layout = _sheet_layout(index)
    scale_x, scale_y = _button_scale()

    cache_key = (
        key,
        "frames",
        layout["columns"],
        layout["rows"],
        layout["frame_size"],
        scale_x,
        scale_y,
    )
    if cache_key in _SPRITE_CACHE:
        return _SPRITE_CACHE[cache_key]

    sliced = _slice_grid(
        native, layout["columns"], layout["rows"], layout["frame_size"]
    )
    frames = _scale_frames(sliced, scale_x, scale_y)

    _SPRITE_CACHE[cache_key] = frames
    return frames


def _frame_for(frames, elapsed):
    """Quadro correspondente ao tempo de hover.

    elapsed = 0 devolve o primeiro quadro, o repouso. A velocidade vem de
    TITLE_BUTTON_HOVER_FPS. Com LOOP desligado (padrão), a sequência para no
    último quadro.
    """
    if not frames:
        return None
    if len(frames) == 1:
        return frames[0]

    fps = max(0.1, getattr(settings, "TITLE_BUTTON_HOVER_FPS", 12.0))
    position = int(max(0.0, elapsed) * fps)

    if getattr(settings, "TITLE_BUTTON_HOVER_LOOP", False):
        position %= len(frames)
    else:
        position = min(position, len(frames) - 1)

    return frames[position]


# ---------------------------------------------------------------------------
# Helpers de desenho
# ---------------------------------------------------------------------------
def _font(size):
    """Fonte do tamanho pedido, com cache por tamanho."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def _wrap(text, font, max_width):
    """Quebra `text` em linhas que caibam em `max_width`, por palavra.

    Linha vazia devolve [""], para o laço de desenho ainda consumir uma linha
    de espaçamento e o bloco não colar no anterior.
    """
    if not text:
        return [""]

    words = text.split(" ")
    lines = []
    current = ""

    for word in words:
        candidate = word if not current else f"{current} {word}"
        if font.size(candidate)[0] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word

    if current:
        lines.append(current)

    return lines


def _render_outlined(text, font, fill, outline):
    """Texto com contorno, no estilo pixel art: 8 cópias deslocadas + o centro.

    Não existe contorno nativo em pygame.font, então o truque é desenhar o
    mesmo texto na cor do contorno deslocado um pixel em cada direção e o texto
    claro por cima.
    """
    base = font.render(text, True, fill)
    edge = font.render(text, True, outline)

    surface = pygame.Surface(
        (base.get_width() + 2, base.get_height() + 2), pygame.SRCALPHA
    )
    for dx, dy in (
        (0, 0), (2, 0), (0, 2), (2, 2),
        (1, 0), (1, 2), (0, 1), (2, 1),
    ):
        surface.blit(edge, (dx, dy))
    surface.blit(base, (1, 1))
    return surface


def _draw_menu_item(
    surface, rect, index, label, button_font, selected, hovered, hover_elapsed
):
    """Um item do menu: folha de sprites quando existe, senão caixa + texto.

    Dois caminhos:
    1. há sprite — o quadro da vez é desenhado. O item sob o CURSOR avança na
       animação; todos os outros ficam no primeiro quadro (repouso). Os itens
       não selecionados recebem transparência, para o ativo se destacar.
    2. não há sprite — o item selecionado ganha o bloco cinza, os demais ficam
       como texto solto sobre o céu.
    """
    frames = _load_button_frames(index)

    if frames:
        # Animação só no hover. `hovered` é o cursor, não a seleção: por isso o
        # botão não fica animando sozinho quando o mouse está longe da tela.
        elapsed = hover_elapsed if hovered else 0.0
        frame = _frame_for(frames, elapsed)

        if not selected:
            frame = frame.copy()
            frame.set_alpha(
                getattr(settings, "TITLE_BUTTON_UNSELECTED_ALPHA", 165)
            )

        surface.blit(frame, frame.get_rect(center=rect.center))
        return

    if selected:
        pygame.draw.rect(
            surface,
            settings.UI_BUTTON_FILL_SELECTED,
            rect,
            border_radius=settings.UI_BUTTON_RADIUS,
        )
        pygame.draw.rect(
            surface,
            settings.BLACK,
            rect,
            width=settings.UI_LINE_WIDTH,
            border_radius=settings.UI_BUTTON_RADIUS,
        )

    img = _render_outlined(label, button_font, settings.UI_TEXT, settings.BLACK)
    surface.blit(img, img.get_rect(center=rect.center))


def _draw_sprite_centered(surface, sprite, center):
    """Blit centralizado."""
    surface.blit(sprite, sprite.get_rect(center=center))


# ---------------------------------------------------------------------------
# Cena de fundo
# ---------------------------------------------------------------------------
def _draw_moon(surface):
    """Lua cheia, com um halo suave. Usa sprite se existir."""
    sprite = _load_sprite("moon")
    center = settings.TITLE_MOON_CENTER

    if sprite is not None:
        _draw_sprite_centered(surface, sprite, center)
        return

    radius = settings.TITLE_MOON_RADIUS
    halo = pygame.Surface((radius * 2 + 40, radius * 2 + 40), pygame.SRCALPHA)
    pygame.draw.circle(
        halo,
        (*settings.TITLE_MOON_HALO_COLOR, settings.TITLE_MOON_HALO_ALPHA),
        (radius + 20, radius + 20),
        radius + 18,
    )
    surface.blit(halo, halo.get_rect(center=center))
    pygame.draw.circle(surface, settings.TITLE_MOON_COLOR, center, radius)


def _cloud_sprite_and_size(layer):
    """Sprite da nuvem já no tamanho de desenho, e as dimensões usadas.

    O tamanho NUNCA vem de um par (largura, altura) da camada: ele nasce do
    tamanho NATIVO do arquivo multiplicado por `scale`, que é uniforme. Assim é
    impossível esticar a nuvem — largura e altura sempre crescem na mesma
    proporção.

    Devolve (None, fallback) quando o arquivo não existe, e aí o desenho de
    reserva (elipses) usa TITLE_CLOUD_FALLBACK_SIZE.
    """
    scale = max(0.05, float(layer.get("scale", 1.0)))
    native = _load_sprite("cloud")

    if native is None:
        fallback = tuple(
            getattr(settings, "TITLE_CLOUD_FALLBACK_SIZE", (162, 63))
        )
        return None, fallback

    width, height = native.get_size()
    size = (max(1, int(width * scale)), max(1, int(height * scale)))

    if size == (width, height):
        # scale 1.0: devolve o sprite original, sem tocá-lo.
        return native, size

    return _load_sprite("cloud", size), size


def _draw_cloud(surface, center, size, sprite=None):
    """Nuvem: sprite quando existe, senão três elipses sobrepostas.

    O centro pode estar fora da tela sem problema — é o que permite a nuvem
    entrar e sair pelas bordas sem "aparecer" no meio do céu.
    """
    width, height = size

    if sprite is not None:
        surface.blit(sprite, sprite.get_rect(center=center))
        return

    # Reserva procedural, com cor CLARA: sobre o céu azul-marinho, um tom escuro
    # ficaria invisível e daria a impressão de que nenhuma nuvem foi desenhada.
    left = center[0] - width // 2
    top = center[1] - height // 2

    blobs = (
        pygame.Rect(left, top + height // 4, width // 2, height * 3 // 4),
        pygame.Rect(left + width // 4, top, width // 2, height),
        pygame.Rect(left + width // 2, top + height // 3, width // 2, height * 2 // 3),
    )

    for blob in blobs:
        pygame.draw.ellipse(surface, settings.TITLE_CLOUD_OUTLINE, blob.inflate(6, 6))
    for blob in blobs:
        pygame.draw.ellipse(surface, settings.TITLE_CLOUD_COLOR, blob)


def _cloud_elapsed_seconds(cloud_elapsed=None):
    """Tempo em segundos usado para posicionar as nuvens.

    Quando `cloud_elapsed` chega por parâmetro, vale ele — é o caminho para
    congelar a cena numa captura. Sem parâmetro, usa o relógio do pygame, que
    faz as nuvens andarem continuamente sem precisar de contador externo.
    """
    if cloud_elapsed is not None:
        return max(0.0, float(cloud_elapsed))
    return pygame.time.get_ticks() / 1000.0


def _draw_animated_clouds(surface, cloud_elapsed=None):
    """As duas nuvens do fundo, cada uma atravessando o céu.

    O percurso de uma nuvem é a largura da tela MAIS a largura dela própria, e
    a posição é o RESTO da divisão pelo percurso. Com isso:

    - a nuvem fica inteiramente fora de quadro antes de reaparecer, então não
      existe "pulo" visível na emenda do laço;
    - `start` defasa cada nuvem dentro do próprio percurso;
    - não há estado acumulado, então a cena é reproduzível a partir do tempo.
    """
    layers = getattr(settings, "TITLE_CLOUD_LAYERS", ())
    if not layers:
        return

    elapsed = _cloud_elapsed_seconds(cloud_elapsed)
    screen_width = settings.WINDOW_WIDTH

    for layer in layers:
        sprite, size = _cloud_sprite_and_size(layer)
        width, height = size

        speed = float(layer.get("speed", 25.0))
        start = float(layer.get("start", 0.0))
        y = int(layer.get("y", 110))

        track = screen_width + width
        progress = (elapsed * speed + start * track) % track

        if layer.get("from_left", True):
            left = -width + progress
        else:
            left = screen_width - progress

        _draw_cloud(
            surface,
            (int(left + width // 2), y),
            (width, height),
            sprite=sprite,
        )


def _draw_background(surface, cloud_elapsed=None):
    """Cena da tela de abertura: fundo, lua e nuvens em movimento.

    ORDEM: primeiro o fundo (sprite ou céu procedural) e só então as nuvens,
    POR CIMA. Antes a função retornava ao encontrar um sprite de fundo e as
    nuvens nunca eram desenhadas. TITLE_CLOUD_ALWAYS_VISIBLE = False volta ao
    comportamento antigo (nuvens só quando não há arte de fundo).
    """
    background = _load_sprite("background", settings.WINDOW_SIZE)

    if background is not None:
        surface.blit(background, (0, 0))
    else:
        surface.fill(settings.TITLE_SKY_COLOR)
        _draw_moon(surface)

    if not getattr(settings, "TITLE_CLOUD_ENABLED", True):
        return

    if background is not None and not getattr(
        settings, "TITLE_CLOUD_ALWAYS_VISIBLE", True
    ):
        return

    _draw_animated_clouds(surface, cloud_elapsed)


def _draw_title_text(surface):
    """Título do jogo: sprite de logo, ou texto com contorno.

    O sprite é ampliado por TITLE_SPRITE_SCALE e depois limitado por
    TITLE_SPRITE_MAX_WIDTH. A ordem importa: escalar primeiro e limitar depois
    garante que o teto seja respeitado mesmo se alguém subir muito a escala.

    O centro vem de TITLE_TEXT_POS, cujo X é o meio exato da tela — é o que
    mantém o título centralizado.
    """
    sprite = _load_sprite("title")

    if sprite is not None:
        scale = max(0.1, getattr(settings, "TITLE_SPRITE_SCALE", 1.0))
        max_width = max(1, getattr(settings, "TITLE_SPRITE_MAX_WIDTH", 99999))

        width = max(1, int(sprite.get_width() * scale))
        height = max(1, int(sprite.get_height() * scale))

        if width > max_width:
            height = max(1, int(height * (max_width / width)))
            width = max_width

        sprite = pygame.transform.scale(sprite, (width, height))
        _draw_sprite_centered(surface, sprite, settings.TITLE_TEXT_POS)
        return

    font = _font(settings.TITLE_FONT_SIZE)
    img = _render_outlined(
        settings.TITLE_TEXT, font, settings.UI_TEXT, settings.BLACK
    )
    surface.blit(img, img.get_rect(center=settings.TITLE_TEXT_POS))


# ---------------------------------------------------------------------------
# Menu inicial
# ---------------------------------------------------------------------------
def menu_item_count():
    """Quantidade de itens do menu da tela de abertura."""
    return len(settings.TITLE_MENU_LABELS)


def _menu_layout():
    """Retângulos dos itens, calculados a partir do tamanho dos quadros.

    Cada item tem a largura e a ALTURA do PRÓPRIO sprite já escalado (JOGAR é
    mais estreito que CONFIGURAÇÕES), então a fila não pode usar medida fixa.
    Os itens são distribuídos a partir do centro, com gap fixo.

    O cálculo é repetido a cada chamada de propósito: `menu_item_rect` é
    consultado pelo update() (hit test do mouse) e pelo draw() (desenho), e os
    dois PRECISAM concordar. Como os quadros vêm de cache, o custo é só somar
    larguras.
    """
    gap = settings.TITLE_MENU_ITEM_GAP
    center_y = settings.TITLE_MENU_CENTER_Y
    total = menu_item_count()

    sizes = []
    for index in range(total):
        frames = _load_button_frames(index)
        if frames:
            sizes.append(frames[0].get_size())
        else:
            sizes.append(tuple(settings.TITLE_MENU_FALLBACK_SIZE))

    total_width = sum(width for width, _ in sizes) + gap * (total - 1)
    left = settings.WINDOW_WIDTH // 2 - total_width // 2

    rects = []
    for width, height in sizes:
        rects.append(
            pygame.Rect(left, center_y - height // 2, width, height)
        )
        left += width + gap

    return rects


def menu_item_rect(index):
    """Retângulo de um item do menu, pela posição na fila."""
    rects = _menu_layout()
    if 0 <= index < len(rects):
        return rects[index]
    return pygame.Rect(0, 0, 0, 0)


def menu_item_at(pos):
    """Índice do item sob a posição de tela, ou None."""
    for index in range(menu_item_count()):
        if menu_item_rect(index).collidepoint(pos):
            return index
    return None


def play_button_rect():
    """Retângulo do item JOGAR (atalho usado pelo teclado)."""
    return menu_item_rect(0)


def draw_title(surface, selected=0, hover=None, hover_elapsed=0.0, cloud_elapsed=None):
    """Desenha a tela de abertura completa.

    selected      = índice do item destacado (0 = JOGAR).
    hover         = índice do item sob o CURSOR, ou None. Só ele anima.
    hover_elapsed = há quanto tempo o cursor está naquele item, em segundos.
    cloud_elapsed = tempo das nuvens, em segundos. None (padrão) usa o relógio
                    do pygame; um valor fixo congela as nuvens numa posição.
    """
    _draw_background(surface, cloud_elapsed)
    _draw_title_text(surface)

    button_font = _font(settings.FONT_BODY_SIZE)
    labels = settings.TITLE_MENU_LABELS

    for index in range(menu_item_count()):
        _draw_menu_item(
            surface,
            menu_item_rect(index),
            index,
            labels[index],
            button_font,
            selected=(index == selected),
            hovered=(index == hover),
            hover_elapsed=hover_elapsed,
        )

    hint_font = _font(settings.FONT_SMALL_SIZE)
    hint = _render_outlined(
        settings.TITLE_MENU_HINT_TEXT,
        hint_font,
        settings.UI_BUTTON_BORDER,
        settings.BLACK,
    )
    surface.blit(
        hint,
        hint.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.TITLE_MENU_HINT_Y)),
    )


# ---------------------------------------------------------------------------
# Telas auxiliares (Configurações e Créditos)
# ---------------------------------------------------------------------------
def back_button_rect():
    """Retângulo do botão "Voltar" das telas auxiliares."""
    rect = pygame.Rect(0, 0, *settings.INFO_BACK_BUTTON_SIZE)
    rect.center = (
        settings.WINDOW_WIDTH // 2,
        settings.INFO_BACK_BUTTON_CENTER_Y,
    )
    return rect


def _draw_info_screen(surface, title_text, lines):
    """Estrutura comum das telas de leitura: título, painel, texto e Voltar."""
    _draw_background(surface)

    title_font = _font(settings.FONT_TITLE_SIZE)
    title = _render_outlined(
        title_text, title_font, settings.UI_TEXT, settings.BLACK
    )
    surface.blit(
        title,
        title.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.INFO_TITLE_Y)),
    )

    panel = pygame.Rect(0, 0, *settings.INFO_PANEL_SIZE)
    panel.center = (settings.WINDOW_WIDTH // 2, settings.INFO_PANEL_CENTER_Y)

    overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
    overlay.fill((*settings.UI_OVERLAY_COLOR, settings.OVERLAY_ALPHA))
    surface.blit(overlay, panel)

    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        panel,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )

    text_font = _font(settings.FONT_BODY_SIZE)
    max_width = panel.width - settings.INFO_TEXT_INSET_X * 2
    x = panel.left + settings.INFO_TEXT_INSET_X
    y = panel.top + settings.INFO_TEXT_START_INSET_Y

    for line in lines:
        for wrapped in _wrap(line, text_font, max_width):
            if wrapped:
                img = text_font.render(wrapped, True, settings.UI_TEXT)
                surface.blit(img, (x, y))
            y += settings.INFO_TEXT_LINE_SPACING

    back_rect = back_button_rect()
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_FILL_SELECTED,
        back_rect,
        border_radius=settings.UI_BUTTON_RADIUS,
    )
    pygame.draw.rect(
        surface,
        settings.BLACK,
        back_rect,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BUTTON_RADIUS,
    )
    back_img = _render_outlined(
        settings.INFO_BACK_LABEL,
        _font(settings.FONT_BODY_SIZE),
        settings.UI_TEXT,
        settings.BLACK,
    )
    surface.blit(back_img, back_img.get_rect(center=back_rect.center))

    hint_font = _font(settings.FONT_SMALL_SIZE)
    hint = hint_font.render(settings.INFO_HINT_TEXT, True, settings.UI_BUTTON_BORDER)
    surface.blit(
        hint,
        hint.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.INFO_HINT_Y)),
    )


def draw_settings(surface):
    """Tela de Configurações: controles do jogo, em painel."""
    _draw_info_screen(surface, settings.SETTINGS_TITLE, settings.SETTINGS_LINES)


def draw_credits(surface):
    """Tela de Créditos: painel com o texto configurado em settings."""
    _draw_info_screen(surface, settings.CREDITS_TITLE, settings.CREDITS_LINES)


# ---------------------------------------------------------------------------
# Tutorial
# ---------------------------------------------------------------------------
# Páginas do tutorial. Ordem de leitura: objetivo, controles, economia.
_TUTORIAL_PAGES = (
    {
        "title": "O Espaço Inefável",
        "lines": (
            "O salto no tempo falhou. Caleb, Eva e o Robô caíram numa dimensão",
            "fora do tempo, e a Máquina do Tempo ficou atolada no centro do mapa.",
            "",
            "Anomalias temporais surgem das fendas nas bordas e convergem para",
            "a esfera. Se a esfera chegar a 0 de HP, a run termina.",
            "",
            "Sua missão: sobreviver o máximo de ondas sem deixar isso acontecer.",
        ),
    },
    {
        "title": "Controles",
        "lines": (
            "WASD ......... mover",
            "Mouse ........ mirar",
            "Clique esq. .. atacar",
            "Espaço ....... dash (esquiva rápida)",
            "E ............ interagir (bancadas e Robô)",
            "TAB .......... Bancada de Armas",
            "B ............ modo construção (torres)",
            "7 / 8 / 9 .... trocar o tipo de torre",
            "ESC .......... pausar",
        ),
    },
    {
        "title": "Economia e defesa",
        "lines": (
            "Inimigos derrubados soltam fragmentos e essências. Junte os dois.",
            "",
            "Bancada de Armas (TAB): compra os 4 tiers de arma, mais vida e",
            "velocidade. Cada tier exige o anterior.",
            "",
            "Bancada de Engenharia (E): repara a esfera, constrói torres e",
            "melhora o Robô coletor.",
            "",
            "O Robô recolhe drops sozinho e sempre volta para casa.",
        ),
    },
)


def tutorial_page_count():
    """Quantidade de páginas do tutorial."""
    return len(_TUTORIAL_PAGES)


def tutorial_page(index):
    """Conteúdo de uma página. Índice fora da faixa é preso ao intervalo."""
    if not _TUTORIAL_PAGES:
        return {"title": "", "lines": ()}
    safe = max(0, min(index, len(_TUTORIAL_PAGES) - 1))
    return _TUTORIAL_PAGES[safe]


def tutorial_buttons(index):
    """Retângulos dos botões da página: {"back": Rect|None, "next": Rect}."""
    width, height = settings.TUTORIAL_BUTTON_SIZE
    gap = settings.TUTORIAL_BUTTON_GAP
    center_y = settings.TUTORIAL_BUTTON_CENTER_Y
    center_x = settings.WINDOW_WIDTH // 2

    next_rect = pygame.Rect(0, 0, width, height)

    if index <= 0:
        # Primeira página: só "Continuar", centralizado.
        next_rect.center = (center_x, center_y)
        return {"back": None, "next": next_rect}

    back_rect = pygame.Rect(0, 0, width, height)
    back_rect.center = (center_x - (width + gap) // 2, center_y)
    next_rect.center = (center_x + (width + gap) // 2, center_y)
    return {"back": back_rect, "next": next_rect}


def _next_label(index):
    """Rótulo do botão de avançar: o último vira "Começar"."""
    if index >= tutorial_page_count() - 1:
        return settings.TUTORIAL_FINISH_LABEL
    return settings.TUTORIAL_NEXT_LABEL


def _draw_tutorial_button(surface, rect, label, font, selected):
    """Botão do tutorial: caixa cheia quando é o avançar, contorno quando é o
    voltar. Sem sprite aqui — a arte de botão é da tela inicial."""
    if selected:
        pygame.draw.rect(
            surface,
            settings.UI_BUTTON_FILL_SELECTED,
            rect,
            border_radius=settings.UI_BUTTON_RADIUS,
        )
    pygame.draw.rect(
        surface,
        settings.BLACK if selected else settings.UI_BUTTON_BORDER,
        rect,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BUTTON_RADIUS,
    )
    img = _render_outlined(label, font, settings.UI_TEXT, settings.BLACK)
    surface.blit(img, img.get_rect(center=rect.center))


def draw_tutorial(surface, index):
    """Desenha uma página do tutorial: título, painel de texto e botões."""
    _draw_background(surface)

    page = tutorial_page(index)

    title_font = _font(settings.FONT_TITLE_SIZE)
    title = _render_outlined(
        page["title"], title_font, settings.UI_TEXT, settings.BLACK
    )
    surface.blit(
        title,
        title.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.TUTORIAL_TITLE_Y)),
    )

    panel = pygame.Rect(0, 0, *settings.TUTORIAL_PANEL_SIZE)
    panel.center = (settings.WINDOW_WIDTH // 2, settings.TUTORIAL_PANEL_CENTER_Y)

    overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
    overlay.fill((*settings.UI_OVERLAY_COLOR, 200))
    surface.blit(overlay, panel)

    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        panel,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )

    text_font = _font(settings.FONT_BODY_SIZE)
    max_width = panel.width - settings.TUTORIAL_TEXT_INSET_X * 2
    x = panel.left + settings.TUTORIAL_TEXT_INSET_X
    y = panel.top + settings.TUTORIAL_TEXT_START_INSET_Y

    for line in page["lines"]:
        for wrapped in _wrap(line, text_font, max_width):
            if wrapped:
                img = text_font.render(wrapped, True, settings.UI_TEXT)
                surface.blit(img, (x, y))
            y += settings.TUTORIAL_TEXT_LINE_SPACING

    buttons = tutorial_buttons(index)
    button_font = _font(settings.FONT_BODY_SIZE)

    if buttons["back"] is not None:
        _draw_tutorial_button(
            surface,
            buttons["back"],
            settings.TUTORIAL_BACK_LABEL,
            button_font,
            selected=False,
        )
    _draw_tutorial_button(
        surface,
        buttons["next"],
        _next_label(index),
        button_font,
        selected=True,
    )

    hint_font = _font(settings.FONT_SMALL_SIZE)
    hint_text = settings.TUTORIAL_PAGE_HINT_LABEL.format(
        atual=index + 1, total=tutorial_page_count()
    )
    hint = hint_font.render(hint_text, True, settings.UI_BUTTON_BORDER)
    surface.blit(
        hint,
        hint.get_rect(center=(settings.WINDOW_WIDTH // 2, settings.TUTORIAL_PAGE_HINT_Y)),
    )