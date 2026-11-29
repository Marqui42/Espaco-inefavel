"""
utils/display_mode.py
Alternância entre TELA CHEIA e JANELA REDIMENSIONÁVEL (F11) do Espaço Inefável.

POR QUE ESTE MÓDULO EXISTE
O jogo abre em tela cheia (`settings.WINDOW_START_FULLSCREEN = True`), o que é
ótimo para jogar e péssimo para desenvolvimento: em tela cheia não há barra de
título, então não existe o botão de redimensionar nem o de fechar. O F11 devolve
a janela com barra; apertar de novo volta para tela cheia.

O QUE ELE NÃO FAZ
Não desenha nada e não escala nada. O canvas lógico continua sendo
`settings.WINDOW_SIZE` (1280x720) e quem escala para a janela é o
`utils/viewport.py`, como já era. Aqui só se troca o MODO DA JANELA — a única
coisa que o viewport precisa para se reajustar sozinho é que ele leia o tamanho
atual da superfície a cada frame (é o que ele já faz).

COMO USAR (dois pontos no core/game.py)
1. Na criação da janela, em vez de `pygame.display.set_mode(...)`:

       self.screen = display_mode.init_display()

2. No laço de eventos, ANTES dos outros tratamentos:

       if display_mode.handle_events(events):
           self.screen = display_mode.current_surface()

O `handle_events` devolve True quando o F11 foi pressionado, e nesse caso a
superfície mudou de identidade — por isso o `self.screen` precisa ser relido.
Se o F11 for pressionado junto com outra tecla no mesmo frame, a outra tecla é
descartada: trocar de janela e agir no jogo no mesmo frame só causa confusão.

ESTADO INTERNO
Guarda apenas duas coisas: se está em tela cheia e qual era o tamanho da janela
antes de entrar em tela cheia. Assim, ao voltar para janela, ela reaparece no
mesmo tamanho em que o jogador a deixou — não no tamanho padrão.

`settings.WINDOW_F11_TOGGLE = False` desliga o atalho por completo, caso você
queira travar o jogo em tela cheia numa apresentação.
"""

import pygame

from config import settings


# Estado do módulo. Só isto é guardado entre frames.
_fullscreen = False
_windowed_size = None


# ---------------------------------------------------------------------------
# Flags
# ---------------------------------------------------------------------------
def _windowed_flags():
    """Flags da janela normal: redimensionável (barra de título com botões)."""
    flags = 0
    if getattr(settings, "WINDOW_RESIZABLE", True):
        flags |= pygame.RESIZABLE
    return flags


def _fullscreen_flags():
    """Flags da tela cheia.

    FULLSCREEN puro (e não FULLSCREEN | SCALED) porque o escalonamento é feito
    à mão no viewport. Com SCALED, o pygame criaria uma segunda camada de
    escala e a imagem ficaria duplamente ampliada.
    """
    return pygame.FULLSCREEN


def _windowed_size():
    """Tamanho da janela normal, em px.

    Usa o tamanho que o jogador deixou na última vez que esteve em janela; na
    primeira vez, cai em settings.WINDOW_SIZE (1280x720).
    """
    if _windowed_size is not None:
        return _windowed_size
    return tuple(getattr(settings, "WINDOW_SIZE", (1280, 720)))


# ---------------------------------------------------------------------------
# Criação e troca
# ---------------------------------------------------------------------------
def init_display():
    """Cria a janela no modo indicado por settings e devolve a superfície.

    `WINDOW_START_FULLSCREEN = True` abre em tela cheia (padrão do jogo);
    `False` abre em janela redimensionável, que é o modo mais confortável para
    desenvolver.
    """
    global _fullscreen, _windowed_size

    pygame.display.set_caption(getattr(settings, "WINDOW_TITLE", "Espaço Inefável"))

    start_fullscreen = bool(getattr(settings, "WINDOW_START_FULLSCREEN", True))

    if start_fullscreen:
        _fullscreen = True
        _windowed_size = tuple(getattr(settings, "WINDOW_SIZE", (1280, 720)))
        surface = pygame.display.set_mode((0, 0), _fullscreen_flags())
    else:
        _fullscreen = False
        _windowed_size = tuple(getattr(settings, "WINDOW_SIZE", (1280, 720)))
        surface = pygame.display.set_mode(_windowed_size, _windowed_flags())

    return surface


def is_fullscreen():
    """True se a janela está em tela cheia agora."""
    return _fullscreen


def current_surface():
    """Superfície atual de desenho.

    Precisa ser relida depois de qualquer troca de modo: `set_mode` cria uma
    superfície NOVA, e a referência antiga deixa de receber os blits.
    """
    return pygame.display.get_surface()


def enter_fullscreen():
    """Entra em tela cheia, guardando o tamanho atual da janela."""
    global _fullscreen, _windowed_size

    if _fullscreen:
        return current_surface()

    surface = pygame.display.get_surface()
    if surface is not None:
        # Guarda o tamanho que o jogador escolheu, para restaurar depois.
        _windowed_size = surface.get_size()

    _fullscreen = True
    pygame.display.set_mode((0, 0), _fullscreen_flags())
    return current_surface()


def enter_windowed():
    """Volta para janela redimensionável, no último tamanho usado."""
    global _fullscreen

    if not _fullscreen:
        return current_surface()

    _fullscreen = False
    pygame.display.set_mode(_windowed_size(), _windowed_flags())
    return current_surface()


def toggle():
    """Alterna entre tela cheia e janela. Devolve a superfície resultante."""
    if _fullscreen:
        return enter_windowed()
    return enter_fullscreen()


# ---------------------------------------------------------------------------
# Eventos
# ---------------------------------------------------------------------------
def handle_events(events):
    """Trata o F11 na lista de eventos do frame.

    Devolve True quando a janela mudou de modo — e nesse caso o chamador precisa
    reler a superfície com `current_surface()`, porque a antiga foi destruída
    pelo `set_mode`.

    Devolve False em todos os outros casos, e aí o chamador segue o tratamento
    normal dos eventos.
    """
    if not getattr(settings, "WINDOW_F11_TOGGLE", True):
        return False

    for event in events:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            toggle()
            return True

    return False


def handle_event(event):
    """Versão para quem processa UM evento por vez.

    Devolve True quando aquele evento era o F11 e a janela mudou.
    """
    if not getattr(settings, "WINDOW_F11_TOGGLE", True):
        return False

    if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
        toggle()
        return True

    return False