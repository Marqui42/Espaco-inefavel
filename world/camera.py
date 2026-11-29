"""
world/camera.py
Câmera que segue o jogador, com tremor de tela (screen shake) e ZOOM.

O mundo é maior que a janela (2560x1440 contra 1280x720). A câmera centraliza
o alvo, mas o scroll para nas bordas, então nunca mostra área fora do mundo.
O tremor é somado apenas em apply(); scroll_offset() e screen_to_world()
ignoram o tremor.

ZOOM: COMO ELE É APLICADO, E POR QUE NÃO NO apply()

Ampliar um jogo top-down tem dois caminhos, e só um serve aqui:

1. ZOOM NA PROJEÇÃO — apply() multiplica a posição pelo fator. É barato, mas
   NÃO amplia os sprites: os objetos se afastam uns dos outros e continuam do
   mesmo tamanho. Fica parecendo que o mapa esticou, não que a câmera chegou
   perto. Para funcionar de verdade, toda entidade teria de escalar o próprio
   sprite — mudança em todos os arquivos de entities/ — e o HUD ampliaria
   junto.

2. ZOOM NO RENDER — o mundo é desenhado 1:1 num buffer do tamanho da ÁREA
   VISÍVEL (1280x720 com zoom 1.0; 640x360 com zoom 2.0) e o buffer é
   ampliado de uma vez para o canvas. Um único transform.scale, e nenhuma
   entidade precisa saber que existe zoom. Como efeito colateral, quanto mais
   perto, MENOS pixels são desenhados: zoom não custa performance.

Este módulo usa o caminho 2. As consequências na API são as seguintes:

- apply() continua sendo uma SUBTRAÇÃO PURA (mundo -> buffer), sem fator.
  Ele devolve coordenada do BUFFER, não do canvas.
- screen_to_world() recebe coordenada do CANVAS — é o que
  viewport.mouse_position() entrega — e converte com o fator inverso do blit.
- Quem desenha o mundo escreve no buffer devolvido por begin_frame() e chama
  end_frame() antes do HUD. Quem desenha HUD e painéis escreve direto no
  canvas, depois de end_frame(): por isso o HUD NÃO amplia junto.

FAIXA DE ZOOM: 1.0 a 3.0, nunca abaixo de 1.0. Com zoom < 1 a área visível
passaria a ser maior que o mundo, o scroll de borda deixaria de fazer sentido e
apareceria faixa vazia em volta do mapa.

DECAIMENTO DO TREMOR: a intensidade cai linearmente até zerar no fim da
duração, em vez de ficar constante e parar de repente. É o que faz o efeito
parecer impacto e não falha de vídeo.

SOBREPOSIÇÃO: um tremor novo só substitui o atual se for MAIS FORTE. Isso
impede que dano contínuo (vários inimigos batendo na esfera) reinicie o efeito
a cada frame e deixe a tela tremendo permanentemente.
"""

import random

import pygame

from config import settings


def _clamp(value, low, high):
    """Limita um valor ao intervalo [low, high]."""
    return max(low, min(high, value))


class Camera:
    """Câmera que segue um alvo, com zoom e deslocamento temporário de tremor."""

    def __init__(self):
        self._scroll = (0.0, 0.0)  # canto superior esquerdo do visível, no mundo
        self._zoom = 1.0           # fator de ampliação (1.0 = nativo)
        self._view_size = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)

        # Buffer do render do mundo, 1:1 em coordenadas de mundo.
        self._buffer = None
        self._buffer_size = (0, 0)

        self._intensity = 0.0      # intensidade inicial do tremor (px)
        self._duration = 0.0       # duração total do tremor (s)
        self._remaining = 0.0      # duração restante do tremor (s)
        self._offset = (0.0, 0.0)  # deslocamento atual do tremor (dx, dy) em px

        # Garante view_size coerente com o zoom inicial.
        self.set_zoom(self._zoom)

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------
    def zoom(self):
        """Fator de ampliação atual."""
        return self._zoom

    def set_zoom(self, value):
        """Define o zoom, preso à faixa de settings, e recalcula a área visível.

        O scroll NÃO é recalculado aqui: quem faz isso é follow(), chamado
        todo frame em PlayingState.update. Como a troca de zoom acontece no
        tratamento de eventos (antes do update), não existe frame desenhado com
        scroll de um zoom e área de outro.
        """
        clamped = _clamp(float(value), settings.ZOOM_MIN, settings.ZOOM_MAX)
        self._zoom = clamped

        # A área visível é o canvas dividido pelo zoom. Arredondar aqui (e não
        # fatorar na hora do blit) mantém buffer e escala sempre coerentes.
        self._view_size = (
            max(1, int(round(settings.WINDOW_WIDTH / clamped))),
            max(1, int(round(settings.WINDOW_HEIGHT / clamped))),
        )

    def zoom_in(self):
        """Aproxima um passo (um entalhe da roda para cima)."""
        self.set_zoom(self._zoom + settings.ZOOM_STEP)

    def zoom_out(self):
        """Afasta um passo (um entalhe da roda para baixo)."""
        self.set_zoom(self._zoom - settings.ZOOM_STEP)

    def reset_zoom(self):
        """Volta ao zoom nativo. Chamado quando a run recomeça."""
        self.set_zoom(1.0)

    def view_size(self):
        """Tamanho, em px, que o mundo ocupa no canvas com o zoom atual."""
        return self._view_size

    # ------------------------------------------------------------------
    # Seguimento do jogador
    # ------------------------------------------------------------------
    def follow(self, target_pos):
        """Centraliza o alvo na área visível, limitado às bordas do mundo.

        A área visível encolhe quando o zoom aumenta, então o limite de scroll
        cresce junto: com zoom 2.0 dá para chegar mais perto das bordas do
        mundo do que com zoom 1.0, que é o esperado.
        """
        view_w, view_h = self._view_size
        max_scroll_x = max(0.0, settings.WORLD_WIDTH - view_w)
        max_scroll_y = max(0.0, settings.WORLD_HEIGHT - view_h)

        scroll_x = _clamp(target_pos[0] - view_w / 2.0, 0.0, max_scroll_x)
        scroll_y = _clamp(target_pos[1] - view_h / 2.0, 0.0, max_scroll_y)
        self._scroll = (scroll_x, scroll_y)

    def scroll_offset(self):
        """Retorna o scroll atual (scroll_x, scroll_y), sem tremor."""
        return self._scroll

    # ------------------------------------------------------------------
    # Conversões de coordenadas
    # ------------------------------------------------------------------
    def apply(self, pos):
        """Converte uma posição do MUNDO para coordenada do BUFFER.

        Subtração pura: o zoom não entra aqui. Quem amplia é end_frame(), de
        uma vez, sobre o buffer inteiro. Somar o tremor aqui é intencional —
        o tremor desloca tudo o que é mundo, e não o HUD.
        """
        scroll_x, scroll_y = self._scroll
        dx, dy = self._offset
        return (
            round(pos[0] - scroll_x + dx),
            round(pos[1] - scroll_y + dy),
        )

    def screen_to_world(self, screen_pos):
        """Converte uma posição do CANVAS (ex.: mouse) para o mundo.

        O fator é o INVERSO EXATO do blit de end_frame(): canvas / buffer por
        eixo. Usar o fator por eixo (em vez de self._zoom) elimina o erro de
        arredondamento do view_size em zooms fracionários, então a mira cai no
        pixel certo em 1.25 tanto quanto em 2.0.
        """
        scroll_x, scroll_y = self._scroll
        view_w, view_h = self._view_size

        factor_x = settings.WINDOW_WIDTH / max(1, view_w)
        factor_y = settings.WINDOW_HEIGHT / max(1, view_h)

        return (
            screen_pos[0] / factor_x + scroll_x,
            screen_pos[1] / factor_y + scroll_y,
        )

    # ------------------------------------------------------------------
    # Render do mundo em buffer (o que permite o zoom)
    # ------------------------------------------------------------------
    def begin_frame(self):
        """Prepara e devolve o buffer onde o mundo é desenhado 1:1.

        O buffer só é recriado quando o tamanho muda (isto é, quando o zoom
        muda): em regime normal é sempre a mesma superfície, sem alocação por
        frame.

        convert() acelera os blits e só existe depois do set_mode; por isso o
        try/except — se a câmera for criada antes do display, ela ainda
        funciona, só um pouco mais devagar.
        """
        size = self._view_size

        if self._buffer is None or self._buffer_size != size:
            surface = pygame.Surface(size)
            try:
                surface = surface.convert()
            except pygame.error:
                pass
            self._buffer = surface
            self._buffer_size = size

        return self._buffer

    def end_frame(self, canvas):
        """Amplia o buffer sobre o canvas: é aqui que o zoom acontece.

        Com zoom 1.0 o buffer tem exatamente o tamanho do canvas e o blit é
        direto, sem escala. Com zoom maior, um único transform.scale estica o
        buffer inteiro — os sprites ampliam junto, e nenhuma entidade precisou
        saber disso.

        O terceiro argumento de transform.scale escreve direto no destino, sem
        superfície intermediária. Versões antigas de pygame não o aceitam, e aí
        o fallback aloca uma surface temporária.
        """
        buffer = self._buffer
        if buffer is None:
            return

        if buffer.get_size() == canvas.get_size():
            canvas.blit(buffer, (0, 0))
            return

        try:
            pygame.transform.scale(buffer, canvas.get_size(), canvas)
        except TypeError:
            canvas.blit(
                pygame.transform.scale(buffer, canvas.get_size()), (0, 0)
            )

    # ------------------------------------------------------------------
    # Tremor de tela
    # ------------------------------------------------------------------
    def shake(self, intensity=None, duration=None):
        """Inicia um tremor. Sem argumentos, usa os valores de settings.py.

        Se já existe um tremor ativo igual ou mais forte, ele é mantido: o
        pedido é ignorado. Isso evita que uma fonte contínua de dano reinicie
        o efeito a cada frame.
        """
        if intensity is None:
            intensity = settings.SHAKE_INTENSITY_PX
        if duration is None:
            duration = settings.SHAKE_DURATION_SECONDS

        intensity = float(intensity)
        duration = max(0.0, float(duration))

        if self._remaining > 0 and self._intensity >= intensity:
            return

        if duration <= 0 or intensity <= 0:
            self._intensity = 0.0
            self._duration = 0.0
            self._remaining = 0.0
            self._offset = (0.0, 0.0)
            return

        self._intensity = intensity
        self._duration = duration
        self._remaining = duration
        self._offset = self._random_offset()

    def update(self, dt):
        """Reduz a duração restante. Ao zerar, o offset volta a (0, 0)."""
        if self._remaining > 0:
            self._remaining -= dt
            if self._remaining <= 0:
                self._remaining = 0.0
                self._intensity = 0.0
                self._duration = 0.0
                self._offset = (0.0, 0.0)
            else:
                self._offset = self._random_offset()

    def offset(self):
        """Retorna o deslocamento atual do tremor (dx, dy) em pixels."""
        return self._offset

    def is_shaking(self):
        """True enquanto o tremor está ativo (útil em depuração)."""
        return self._remaining > 0

    def _current_intensity(self):
        """Intensidade de agora: decai linearmente até zerar no fim da duração."""
        if self._duration <= 0 or self._remaining <= 0:
            return 0.0
        return self._intensity * (self._remaining / self._duration)

    def _random_offset(self):
        """Gera um deslocamento aleatório dentro da intensidade ATUAL."""
        intensity = self._current_intensity()
        if intensity <= 0:
            return (0.0, 0.0)
        dx = random.uniform(-intensity, intensity)
        dy = random.uniform(-intensity, intensity)
        return (dx, dy)