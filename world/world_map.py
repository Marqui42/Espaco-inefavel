"""
world/world_map.py
Mapa do mundo: grade de tiles de 80x45 (2560x1440 px), desenhada com câmera.

Desenha só os tiles visíveis na tela. O fundo e o chão mudam por ambiente.
NÃO desenha a esfera nem o robô (ficam com o state_manager, em
core/state_manager.py). As fendas são desenhadas apenas pelo Spawner.

ZOOM: o mapa é desenhado 1:1 em coordenadas de mundo, dentro do buffer que a
câmera prepara (camera.begin_frame()). Por isso nada aqui é escalado: quem
amplia o resultado é camera.end_frame(). O que este módulo precisa saber é
apenas QUANTOS tiles desenhar — e isso vem de camera.view_size(), não de
settings.WINDOW_WIDTH, que continua sendo a medida do canvas.
"""

import math

import pygame

from config import settings


class WorldMap:
    """Gera a grade de chão e desenha o cenário conforme o ambiente e a câmera."""

    def __init__(self):
        self.cols = settings.GRID_COLS
        self.rows = settings.GRID_ROWS
        self.grid = self._build_grid()

    def _build_grid(self):
        """Cria a grade de tiles com um único tipo de tile de chão."""
        # Por enquanto só existe chão ("floor"); o layout é igual nos 3 ambientes.
        return [["floor" for _ in range(self.cols)] for _ in range(self.rows)]

    def draw(self, surface, environment_index, camera):
        """Desenha fundo e chão visíveis na paleta do ambiente informado.

        `surface` é o buffer do mundo, não o canvas: o preenchimento de fundo
        cobre exatamente a área visível, e o resto é coberto pela ampliação da
        câmera.
        """
        palette = settings.ENVIRONMENT_PALETTES[
            environment_index % len(settings.ENVIRONMENT_PALETTES)
        ]

        # Fundo.
        surface.fill(palette["background"])

        # Chão (somente tiles visíveis).
        self._draw_grid(surface, palette, camera)

    def _visible_range(self, camera):
        """Intervalo de colunas e linhas de tiles visíveis (fim exclusivo).

        Usa camera.view_size() em vez de settings.WINDOW_SIZE: com zoom 2.0 a
        área visível é 640x360, e desenhar os 1280x720 do canvas seria metade
        do trabalho jogado fora — o excedente nem chega à tela.
        """
        scroll_x, scroll_y = camera.scroll_offset()
        view_w, view_h = camera.view_size()
        tile = settings.TILE_SIZE

        first_col = max(0, int(scroll_x // tile))
        first_row = max(0, int(scroll_y // tile))
        end_col = min(self.cols, math.ceil((scroll_x + view_w) / tile))
        end_row = min(self.rows, math.ceil((scroll_y + view_h) / tile))
        return first_col, end_col, first_row, end_row

    def _draw_grid(self, surface, palette, camera):
        """Desenha os tiles de chão visíveis na cor do ambiente."""
        floor_color = palette["floor"]
        tile = settings.TILE_SIZE
        first_col, end_col, first_row, end_row = self._visible_range(camera)

        for row in range(first_row, end_row):
            for col in range(first_col, end_col):
                x, y = camera.apply((col * tile, row * tile))
                surface.fill(floor_color, pygame.Rect(x, y, tile, tile))