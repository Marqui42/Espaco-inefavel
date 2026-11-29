"""
utils/viewport.py
Encaixe do canvas na janela do Espaço Inefável.

UM ÚNICO CAMINHO DE ESCALA — E POR QUE ELE DEIXOU DE USAR pygame.SCALED

O jogo desenha sempre num canvas lógico de settings.WINDOW_SIZE (1280x720).
Quem amplia esse canvas é este módulo, em software, com fator UNIFORME.

ANTES: em tela cheia o Game usava pygame.SCALED e a escala era do SDL. Isso
funcionava enquanto o jogo nunca trocava de modo de janela. Ao apertar F11, o
display era recriado com flags diferentes (SCALED -> sem SCALED -> SCALED); a
flag SCALED troca o modo de vídeo interno do SDL e não aceita ser ligada,
desligada e religada no mesmo processo — a SEGUNDA entrada em tela cheia
derrubava o jogo.

AGORA: nenhum modo usa SCALED. A janela é sempre comum e a escala é feita aqui
com pygame.transform.scale. A troca de F11 vira um set_mode simples de flags,
que o SDL aceita sem reiniciar o vídeo.

PROPORÇÃO: o fator é o MENOR entre largura e altura (fit). O canvas é ampliado
até caber, preservando 16:9, e o que sobra vira MARGEM PRETA. Não existe corte:
HUD, painéis e rótulos das bordas ficam sempre inteiros. Com a janela no
tamanho de 1280x720 o fator é 1.0 e não há margem nenhuma.

A alternativa seria "cover" (o MAIOR fator), que preenche a janela inteira mas
corta as laterais ou o topo — e o HUD mora justamente nas bordas. Por isso o
padrão é fit.

MOUSE E EVENTOS: todo consumo de mouse passa por mouse_position(), que devolve
coordenadas LÓGICAS. set_window_size() é chamado pelo Game a cada frame com o
tamanho real da superfície, então a conversão inversa acompanha tanto a tela
cheia quanto uma janela redimensionada.

WINDOW_PIXEL_PERFECT = True trava o fator em número inteiro (pixels uniformes,
mais margem). Fica em False por padrão.

A API é a mesma desde a versão anterior: enable_sdl_scaling, set_window_size,
mouse_position, translate_events e present continuam existindo, então nenhum
outro módulo precisa mudar.
"""

import pygame

from config import settings


# Cor das margens quando a proporção da janela não é 16:9. Preto puro evita a
# faixa colorida que apareceria se a margem herdasse o céu do menu.
_LETTERBOX_COLOR = (0, 0, 0)

# Fator de escala e retângulo onde o canvas é desenhado, em coordenadas de tela.
_scale = 1.0
_screen_rect = pygame.Rect(0, 0, *settings.WINDOW_SIZE)
_window_size = settings.WINDOW_SIZE

# Superfície intermediária do escalonamento, reaproveitada entre frames.
_scaled_surface = None
_scaled_size = (0, 0)

# Compatibilidade: o Game atual chama enable_sdl_scaling(False) sempre. Se
# algum módulo antigo ligar, o viewport volta ao comportamento 1:1.
_sdl_scaled = False


# ---------------------------------------------------------------------------
# Modo
# ---------------------------------------------------------------------------
def enable_sdl_scaling(active):
    """Liga/desliga o modo de escala nativa do SDL.

    O jogo NÃO usa mais esse modo (era a causa do crash no F11), mas a função
    continua existindo para não quebrar chamadas antigas.
    """
    global _sdl_scaled
    _sdl_scaled = bool(active)


def is_sdl_scaled():
    """True quando o chamador declarou que o SDL está escalando."""
    return _sdl_scaled


# ---------------------------------------------------------------------------
# Tamanho
# ---------------------------------------------------------------------------
def initial_window_size(desktop_size):
    """Tamanho inicial da janela, a partir do tamanho do desktop."""
    if _sdl_scaled:
        return settings.WINDOW_SIZE

    logical_w, logical_h = settings.WINDOW_SIZE
    desktop_w, desktop_h = desktop_size
    if desktop_w <= 0 or desktop_h <= 0:
        return settings.WINDOW_SIZE

    margin = 0.90
    factor = min(desktop_w * margin / logical_w, desktop_h * margin / logical_h)
    if settings.WINDOW_PIXEL_PERFECT and factor >= 1.0:
        factor = float(int(factor))

    return (
        max(1, int(round(logical_w * factor))),
        max(1, int(round(logical_h * factor))),
    )


def set_window_size(window_size):
    """Recalcula escala e retângulo de desenho para o tamanho de janela dado.

    Chamado pelo Game a cada frame, então acompanha tela cheia, janela
    redimensionada e o primeiro frame depois de um F11.
    """
    global _screen_rect, _scale, _window_size

    if _sdl_scaled:
        _window_size = settings.WINDOW_SIZE
        _screen_rect = pygame.Rect(0, 0, *settings.WINDOW_SIZE)
        _scale = 1.0
        return

    window_w, window_h = window_size
    logical_w, logical_h = settings.WINDOW_SIZE
    if window_w <= 0 or window_h <= 0:
        return

    _window_size = (window_w, window_h)

    # FIT: o menor fator mantém o canvas inteiro visível. Com max() (cover), o
    # excedente seria cortado e o HUD das bordas desapareceria.
    factor = min(window_w / logical_w, window_h / logical_h)
    if factor <= 0:
        factor = 1.0

    if settings.WINDOW_PIXEL_PERFECT:
        factor = max(1.0, float(int(factor)))

    draw_w = max(1, int(round(logical_w * factor)))
    draw_h = max(1, int(round(logical_h * factor)))

    _screen_rect = pygame.Rect(
        (window_w - draw_w) // 2, (window_h - draw_h) // 2, draw_w, draw_h
    )
    _scale = draw_w / logical_w


def window_size():
    """Tamanho atual da janela em px."""
    if _sdl_scaled:
        return settings.WINDOW_SIZE
    return _window_size


def screen_rect():
    """Retângulo onde o canvas é desenhado, em coordenadas de tela."""
    if _sdl_scaled:
        return pygame.Rect(0, 0, *settings.WINDOW_SIZE)
    return _screen_rect


def scale():
    """Fator de escala aplicado ao canvas."""
    return 1.0 if _sdl_scaled else _scale


# ---------------------------------------------------------------------------
# Conversão de coordenadas
# ---------------------------------------------------------------------------
def to_logical(pos):
    """Converte um ponto do sistema para coordenadas lógicas.

    O resultado é preso ao interior do canvas: um clique na margem preta vira
    um clique na borda, em vez de uma coordenada negativa ou fora do mundo.
    """
    if _sdl_scaled:
        return (int(pos[0]), int(pos[1]))

    logical_w, logical_h = settings.WINDOW_SIZE
    if _scale <= 0:
        return (0, 0)

    x = (pos[0] - _screen_rect.x) / _scale
    y = (pos[1] - _screen_rect.y) / _scale
    x = max(0, min(logical_w - 1, x))
    y = max(0, min(logical_h - 1, y))
    return (int(x), int(y))


def mouse_position():
    """Posição do mouse em coordenadas lógicas."""
    if _sdl_scaled:
        return pygame.mouse.get_pos()
    return to_logical(pygame.mouse.get_pos())


def translate_event(event):
    """Devolve o evento com pos em coordenadas lógicas.

    Eventos sem `pos` (teclado, por exemplo) passam intactos.
    """
    if _sdl_scaled:
        return event

    if not hasattr(event, "pos"):
        return event

    logical = to_logical(event.pos)
    try:
        event.pos = logical
        return event
    except AttributeError:
        data = {key: value for key, value in event.dict.items() if key != "pos"}
        data["pos"] = logical
        return pygame.event.Event(event.type, data)


def translate_events(events):
    """Versão em lote de translate_event()."""
    if _sdl_scaled:
        return events
    return [translate_event(event) for event in events]


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------
def present(canvas, screen):
    """Desenha o canvas na janela, com margem preta quando sobra espaço.

    Três casos, nesta ordem:
    1. canvas do tamanho exato da janela -> blit direto, sem escala;
    2. mesmo tamanho, mas fora de origem -> blit deslocado;
    3. tamanho diferente -> escala para o retângulo calculado.

    A superfície intermediária é reaproveitada: criar uma nova a cada frame
    alocaria alguns megabytes por segundo a 60 FPS.
    """
    global _scaled_surface, _scaled_size

    set_window_size(screen.get_size())
    rect = screen_rect()
    canvas_size = canvas.get_size()

    if rect.size == canvas_size and rect.topleft == (0, 0):
        screen.blit(canvas, (0, 0))
        return

    # Margem preta. Só chega aqui quando a proporção da janela não é 16:9.
    screen.fill(_LETTERBOX_COLOR)

    if rect.size == canvas_size:
        screen.blit(canvas, rect.topleft)
        return

    if _scaled_surface is None or _scaled_size != rect.size:
        _scaled_surface = pygame.Surface(rect.size).convert()
        _scaled_size = rect.size

    try:
        pygame.transform.scale(canvas, rect.size, _scaled_surface)
    except TypeError:
        # Versões de pygame sem o terceiro argumento continuam funcionando.
        _scaled_surface = pygame.transform.scale(canvas, rect.size)

    screen.blit(_scaled_surface, rect.topleft)