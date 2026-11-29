"""
entities/bench.py
Bancada de Engenharia do Espaço Inefável.

A bancada é um objeto FIXO do cenário: não tem update, não tem HP e não
participa de combate. Este módulo cuida apenas da APARÊNCIA.

DUAS GEOMETRIAS SEPARADAS, de propósito:
- DESENHO: settings.BENCH_SIZE (tamanho do sprite) + settings.BENCH_SPRITE_OFFSET_Y
  (quanto a arte desce). Mexer aqui NÃO altera a colisão.
- COLISÃO: dois trapézios em systems/collision.py, com ajuste próprio
  (BENCH_TRAP_* e BENCH_TRAP2_*). Mexer aqui NÃO move a arte.

A separação permite alinhar a arte ao chão e, depois, encaixar a área sólida
no pé dela — que é onde o jogador deve parar.

SPRITE: assets/sprites/benches/. O carregamento DESCOBRE o arquivo em vez de
exigir um nome fixo. A ordem de busca é:
  1. nomes explícitos (bancada_engenharia.png, bench.png, bancada.png);
  2. qualquer imagem na pasta com "bancada" ou "bench" no nome;
  3. se houver UM ÚNICO arquivo na pasta, ele é usado.

O sprite é escalado para settings.BENCH_SIZE com vizinho mais próximo, para
não borrar a pixel art. Tudo é carregado UMA vez (cache de módulo). Sem arte,
o desenho cai no retângulo colorido provisório.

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
    "bancada_engenharia.png",
    "bench.png",
    "bancada.png",
)

_SPRITE_CACHE = {"loaded": False, "surface": None}
_DISCOVERY_CACHE = {"loaded": False, "images": []}


# ---------------------------------------------------------------------------
# Descoberta e carregamento
# ---------------------------------------------------------------------------
def _discover_images():
    """Lista ordenada das imagens na pasta, lida uma única vez por execução."""
    if _DISCOVERY_CACHE["loaded"]:
        return _DISCOVERY_CACHE["images"]

    images = []
    folder = settings.SPRITES_BENCHES
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in _IMAGE_SUFFIXES:
                images.append(path)

    _DISCOVERY_CACHE["images"] = images
    _DISCOVERY_CACHE["loaded"] = True
    return images


def _path_for_bench():
    """Arquivo do sprite da bancada, ou None."""
    images = _discover_images()
    if not images:
        return None

    folder = settings.SPRITES_BENCHES

    # 1) Nomes explícitos.
    for name in _EXPLICIT_NAMES:
        candidate = folder / name
        if candidate.is_file():
            return candidate

    # 2) Qualquer nome que identifique a bancada.
    for path in images:
        lowered = path.name.lower()
        if "bancada" in lowered or "bench" in lowered:
            return path

    # 3) Um único arquivo na pasta serve.
    if len(images) == 1:
        return images[0]

    return None


def _load_sprite():
    """Sprite da bancada, escalado para BENCH_SIZE. None se não há arte."""
    if _SPRITE_CACHE["loaded"]:
        return _SPRITE_CACHE["surface"]
    _SPRITE_CACHE["loaded"] = True

    path = _path_for_bench()
    if path is None:
        _SPRITE_CACHE["surface"] = None
        return None

    target = settings.BENCH_SIZE

    # Caminho preferido: o loader do projeto, por consistência.
    if load_sprite is not None:
        try:
            sprite = load_sprite(f"benches/{path.name}", base_size=target)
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
        _SPRITE_CACHE["surface"] = None
        return None

    if raw.get_size() != target:
        raw = pygame.transform.scale(raw, target)

    _SPRITE_CACHE["surface"] = raw
    return raw


def sprite_debug_report():
    """Relato em texto do que o carregamento encontrou.

    Use no terminal, na raiz do projeto:
        py -c "from entities.bench import sprite_debug_report; print(sprite_debug_report())"
    """
    images = _discover_images()
    path = _path_for_bench()
    sprite = _load_sprite()
    size = sprite.get_size() if sprite is not None else None
    return "\n".join([
        f"Pasta: {settings.SPRITES_BENCHES}",
        f"Pasta existe: {settings.SPRITES_BENCHES.is_dir()}",
        f"Imagens encontradas: {[p.name for p in images] or 'nenhuma'}",
        f"Arquivo escolhido: {path.name if path else 'NENHUM'}",
        f"Tamanho alvo: {settings.BENCH_SIZE}",
        f"Deslocamento Y do sprite: {settings.BENCH_SPRITE_OFFSET_Y}",
        f"Carregado: {'sim ' + str(size) if sprite else 'NAO'}",
    ])


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------
def sprite_center():
    """Centro onde o SPRITE é desenhado (bancada + deslocamento)."""
    return (
        settings.BENCH_ENGINE_POS[0],
        settings.BENCH_ENGINE_POS[1] + settings.BENCH_SPRITE_OFFSET_Y,
    )


def draw(surface, camera):
    """Desenha a bancada: sprite do arquivo ou o retângulo provisório.

    O sprite usa sprite_center(), que aplica BENCH_SPRITE_OFFSET_Y. A colisão
    NÃO lê esse valor: ela tem offset próprio em systems/collision.py.
    """
    pos = camera.apply(sprite_center())
    center = (int(pos[0]), int(pos[1]))

    sprite = _load_sprite()
    if sprite is not None:
        surface.blit(sprite, sprite.get_rect(center=center))
        return

    # Placeholder até o sprite existir. Usa a mesma posição do sprite, para o
    # ajuste de deslocamento valer também sem arte.
    rect = pygame.Rect(0, 0, *settings.BENCH_SIZE)
    rect.center = center
    pygame.draw.rect(surface, settings.BENCH_COLOR, rect)