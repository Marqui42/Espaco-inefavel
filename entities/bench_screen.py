"""
entities/bench_screen.py
Tela decorativa sobre a Bancada de Engenharia.

Este módulo cuida de UMA coisa: desenhar a arte da tela na posição da bancada,
sempre acima das entidades do mundo.

CAMADA: draw_top() é chamado no fim do PlayingState.draw(), depois de TODOS os
corpos e de TODOS os rótulos. Por isso a tela cobre a esfera, os inimigos, o
jogador e os nomes — é o "por cima de tudo" pedido. HUD e painéis continuam
acima dela, de propósito: um painel aberto precisa ser legível para o jogador
comprar e construir.

POSIÇÃO: usa settings.BENCH_ENGINE_POS, a mesma da bancada, mais
settings.BENCH_SCREEN_OFFSET_Y. Mudar a bancada de lugar move a tela junto.

SPRITE: o carregamento DESCOBRE o arquivo em vez de exigir um nome fixo. A
ordem de busca é:
  1. nomes explícitos (tela.png, screen.png, tela_bench.png);
  2. qualquer imagem com "tela" ou "screen" no nome.
Pastas verificadas, nesta ordem: sprites/ui, sprites/benches, sprites, assets.

NÃO existe regra de "um único arquivo na pasta": sprites/ui e sprites/ contêm
vários PNGs, e uma regra assim acabaria desenhando um atlas inteiro por cima
do mapa. Sem arquivo reconhecido, NADA é desenhado — uma tela invisível é
melhor que um retângulo provisório cobrindo a bancada.

Escala com vizinho mais próximo (pygame.transform.scale), para não borrar a
pixel art. Carregado UMA vez por execução (cache de módulo).

DIAGNÓSTICO: sprite_debug_report() devolve em texto o que foi encontrado.
"""

import pygame

from config import settings

try:
    from utils.sprite_loader import load_sprite
except Exception:
    load_sprite = None


_IMAGE_SUFFIXES = (".png", ".webp", ".bmp", ".jpg", ".jpeg")

# Nomes explícitos, em ordem de preferência.
_EXPLICIT_NAMES = (
    "tela.png",
    "screen.png",
    "tela_bench.png",
)

_SPRITE_CACHE = {"loaded": False, "surface": None}
_DISCOVERY_CACHE = {"loaded": False, "path": None}


# ---------------------------------------------------------------------------
# Descoberta e carregamento
# ---------------------------------------------------------------------------
def _candidate_folders():
    """Pastas onde a arte da tela pode estar, em ordem de preferência."""
    folders = []
    for name in ("SPRITES_UI", "SPRITES_BENCHES", "SPRITES_DIR", "ASSETS_DIR"):
        folder = getattr(settings, name, None)
        if folder is not None and folder not in folders:
            folders.append(folder)
    return folders


def _discover_path():
    """Caminho do sprite da tela, ou None. Lido uma única vez por execução."""
    if _DISCOVERY_CACHE["loaded"]:
        return _DISCOVERY_CACHE["path"]
    _DISCOVERY_CACHE["loaded"] = True

    # 1) Nomes explícitos.
    for folder in _candidate_folders():
        if not folder.is_dir():
            continue
        for name in _EXPLICIT_NAMES:
            candidate = folder / name
            if candidate.is_file():
                _DISCOVERY_CACHE["path"] = candidate
                return candidate

    # 2) Qualquer nome que identifique a tela.
    for folder in _candidate_folders():
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if not (path.is_file() and path.suffix.lower() in _IMAGE_SUFFIXES):
                continue
            lowered = path.name.lower()
            if "tela" in lowered or "screen" in lowered:
                _DISCOVERY_CACHE["path"] = path
                return path

    _DISCOVERY_CACHE["path"] = None
    return None


def _load_sprite():
    """Sprite da tela, escalado para BENCH_SCREEN_SIZE. None se não há arte."""
    if _SPRITE_CACHE["loaded"]:
        return _SPRITE_CACHE["surface"]
    _SPRITE_CACHE["loaded"] = True

    path = _discover_path()
    if path is None:
        return None

    target = settings.BENCH_SCREEN_SIZE

    # Caminho preferido: o loader do projeto, por consistência.
    if load_sprite is not None:
        try:
            relative = f"{path.parent.name}/{path.name}"
            sprite = load_sprite(relative, base_size=target)
            if sprite is not None and sprite.get_width() > 0:
                _SPRITE_CACHE["surface"] = sprite
                return sprite
        except Exception:
            pass

    # Fallback direto, com vizinho mais próximo para preservar a pixel art.
    try:
        raw = pygame.image.load(str(path))
        try:
            raw = raw.convert_alpha()
        except Exception:
            pass
    except Exception:
        return None

    if raw.get_size() != target:
        raw = pygame.transform.scale(raw, target)

    _SPRITE_CACHE["surface"] = raw
    return raw


def sprite_debug_report():
    """Relato em texto do que o carregamento encontrou.

    Use no terminal, na raiz do projeto:
        py -c "from entities.bench_screen import sprite_debug_report; print(sprite_debug_report())"
    """
    path = _discover_path()
    sprite = _load_sprite()
    size = sprite.get_size() if sprite is not None else None
    folders = ", ".join(str(f) for f in _candidate_folders())
    return "\n".join([
        f"Pastas verificadas: {folders}",
        f"Arquivo escolhido: {path.name if path else 'NENHUM'}",
        f"Pasta do arquivo: {path.parent if path else '-'}",
        f"Tamanho alvo: {settings.BENCH_SCREEN_SIZE}",
        f"Deslocamento Y: {settings.BENCH_SCREEN_OFFSET_Y}",
        f"Carregado: {'sim ' + str(size) if sprite else 'NAO'}",
    ])


# ---------------------------------------------------------------------------
# Posição e desenho
# ---------------------------------------------------------------------------
def screen_center():
    """Centro onde a tela é desenhada (mesma âncora da bancada + offset)."""
    return (
        settings.BENCH_ENGINE_POS[0],
        settings.BENCH_ENGINE_POS[1] + settings.BENCH_SCREEN_OFFSET_Y,
    )


def draw_top(surface, camera):
    """Desenha a tela acima de todas as entidades do mundo.

    Chamado no fim do PlayingState.draw(). Sem arte encontrada, não desenha
    nada.
    """
    sprite = _load_sprite()
    if sprite is None:
        return

    pos = camera.apply(screen_center())
    center = (int(pos[0]), int(pos[1]))
    surface.blit(sprite, sprite.get_rect(center=center))