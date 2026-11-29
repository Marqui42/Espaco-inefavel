"""Carregamento de sprites com cache, conversão alpha, escala e placeholders."""
import logging

import pygame

from config.settings import PLACEHOLDER_COLOR, SPRITE_BASE_SIZE, SPRITE_SCALE, SPRITES_DIR

logger = logging.getLogger(__name__)

# Cache indexado por (caminho relativo, escala): evita reler o arquivo do disco
_sprite_cache: dict[tuple[str, int], pygame.Surface] = {}


def load_sprite(
    relative_path: str,
    scale: int = SPRITE_SCALE,
    base_size: tuple[int, int] = (SPRITE_BASE_SIZE, SPRITE_BASE_SIZE),
) -> pygame.Surface:
    """Retorna o sprite escalado de assets/sprites/<relative_path>.

    relative_path inclui a pasta e a extensão, ex.: "robot/robo_idle_down_1.png".
    base_size é o tamanho do placeholder ANTES da escala: (24, 24) gera 48 px
    com escala 2. Exige que o modo de display já tenha sido criado.
    """
    key = (relative_path, scale)
    if key in _sprite_cache:
        return _sprite_cache[key]

    full_path = SPRITES_DIR / relative_path
    if full_path.is_file():
        image = pygame.image.load(str(full_path)).convert_alpha()
    else:
        logger.warning("Sprite ausente, usando placeholder: %s", full_path)
        image = _make_placeholder(base_size)

    # transform.scale mantém pixels nítidos (vizinho mais próximo), adequado para pixel art
    scaled = pygame.transform.scale(
        image, (image.get_width() * scale, image.get_height() * scale)
    )
    _sprite_cache[key] = scaled
    return scaled


def clear_cache() -> None:
    """Esvazia o cache de sprites (útil ao trocar de cena ou recarregar assets)."""
    _sprite_cache.clear()


def _make_placeholder(
    size: tuple[int, int] = (SPRITE_BASE_SIZE, SPRITE_BASE_SIZE),
    color: tuple[int, int, int] = PLACEHOLDER_COLOR,
) -> pygame.Surface:
    """Cria um retângulo colorido com borda preta para sinalizar sprite faltando."""
    surface = pygame.Surface(size, pygame.SRCALPHA)
    surface.fill(color)
    pygame.draw.rect(surface, (0, 0, 0), surface.get_rect(), 1)
    return surface.convert_alpha()