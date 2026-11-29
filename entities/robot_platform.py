"""
entities/robot_platform.py
Plataforma do Robô — a base para onde ele sempre volta.

É uma peça de CENÁRIO: não tem update, não tem HP, não participa de combate.
Este módulo cuida da APARÊNCIA (duas camadas de arte) e informa a geometria da
sua área sólida, que vive em systems/collision.py.

DUAS CAMADAS DE ARTE, as duas ABAIXO das entidades:
- BASE (plataforma.png): draw_base(), no início do PlayingState.draw(). É a
  camada mais baixa entre os objetos — depois do piso (senão o chão a cobriria)
  e antes de drops, bancada e esfera.

- TOPO (topo_plataforma.png): draw_top(), ainda na camada de cenário, depois do
  corpo da esfera e ANTES de torres, inimigos, jogador e Robô. Assim o Robô
  fica NA FRENTE do topo da plataforma — ele pisa nela — e o topo da esfera, que
  vem na passada final, fica na frente do Robô.

COLISÃO: uma ELIPSE no pé da plataforma, resolvida por EMPURRÃO em
systems/collision.py (robot_platform_ellipse). Elipse e não círculo porque a
base é mais larga que alta. O JOGADOR não atravessa a plataforma. O ROBÔ não
colide com ela de propósito: é a casa dele.

POSIÇÃO: settings.ROBOT_POS, a mesma posição de casa do Robô. Como o Robô volta
para casa quando não há drops, a plataforma marca exatamente o ponto de
retorno.

BUSCA DAS ARTES: em assets/sprites/robot/ primeiro (a pasta do Robô), depois
em benches/ e na raiz de sprites/. Nomes reconhecidos:
  1. explícitos: plataforma.png / base.png / platform.png para a BASE,
     topo_plataforma.png / plataforma_topo.png / platform_top.png para o TOPO;
  2. qualquer imagem com "plataforma"/"platform" no nome — a palavra "topo" ou
     "top" separa o topo da base.
Não existe regra de "um único arquivo na pasta": a pasta robot/ tem os frames
do Robô, e uma regra assim pegaria um frame dele por engano. Sem arquivo
reconhecido, aquela camada simplesmente não é desenhada.

Escala com vizinho mais próximo (pygame.transform.scale), para não borrar a
pixel art. Cada camada é carregada UMA vez por execução (cache de módulo).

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
_BASE_NAMES = (
    "plataforma.png",
    "base.png",
    "platform.png",
)

_TOP_NAMES = (
    "topo_plataforma.png",
    "plataforma_topo.png",
    "platform_top.png",
)

# Cache por camada.
_SPRITE_CACHE = {"base": None, "top": None}
_LOADED_CACHE = {"base": False, "top": False}

_DISCOVERY_CACHE = {"loaded": False, "images": []}


# ---------------------------------------------------------------------------
# Descoberta
# ---------------------------------------------------------------------------
def _candidate_folders():
    """Pastas onde as artes da plataforma podem estar, em ordem."""
    folders = []
    for name in ("SPRITES_ROBOT", "SPRITES_BENCHES", "SPRITES_DIR"):
        folder = getattr(settings, name, None)
        if folder is not None and folder not in folders:
            folders.append(folder)
    return folders


def _discover_images():
    """Lista das imagens candidatas, lida uma única vez por execução."""
    if _DISCOVERY_CACHE["loaded"]:
        return _DISCOVERY_CACHE["images"]

    images = []
    for folder in _candidate_folders():
        if not folder.is_dir():
            continue
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in _IMAGE_SUFFIXES:
                images.append(path)

    _DISCOVERY_CACHE["images"] = images
    _DISCOVERY_CACHE["loaded"] = True
    return images


def _mentions_platform(filename):
    """True se o nome cita a plataforma (e não um frame do Robô)."""
    lowered = filename.lower()
    return "plataforma" in lowered or "platform" in lowered


def _is_top_name(filename):
    """True se o nome identifica a camada de CIMA da plataforma."""
    lowered = filename.lower()
    if lowered in _TOP_NAMES:
        return True
    if not _mentions_platform(lowered):
        return False
    return "topo" in lowered or "top" in lowered


def _is_base_name(filename):
    """True se o nome identifica a camada de BAIXO da plataforma."""
    lowered = filename.lower()
    if lowered in _BASE_NAMES:
        return True
    if not _mentions_platform(lowered):
        return False
    # "topo_plataforma" é do topo, não da base.
    return not ("topo" in lowered or "top" in lowered)


def _path_for(layer):
    """Arquivo da camada ('base' ou 'top'), ou None."""
    images = _discover_images()
    if not images:
        return None

    folders = _candidate_folders()
    explicit = _TOP_NAMES if layer == "top" else _BASE_NAMES
    matcher = _is_top_name if layer == "top" else _is_base_name

    # 1) Nomes explícitos.
    for folder in folders:
        if not folder.is_dir():
            continue
        for name in explicit:
            candidate = folder / name
            if candidate.is_file():
                return candidate

    # 2) Qualquer nome que identifique a camada.
    for path in images:
        if matcher(path.name):
            return path

    return None


# ---------------------------------------------------------------------------
# Carregamento
# ---------------------------------------------------------------------------
def _target_size(layer):
    """Tamanho final na tela da camada informada."""
    if layer == "top":
        return getattr(settings, "ROBOT_PLATFORM_TOP_SIZE", settings.BENCH_SIZE)
    return getattr(settings, "ROBOT_PLATFORM_SIZE", settings.BENCH_SIZE)


def _load_layer(layer):
    """Sprite da camada, escalado. None quando não há arte."""
    if _LOADED_CACHE[layer]:
        return _SPRITE_CACHE[layer]
    _LOADED_CACHE[layer] = True

    path = _path_for(layer)
    if path is None:
        return None

    target = _target_size(layer)

    # Caminho preferido: o loader do projeto, por consistência.
    if load_sprite is not None:
        try:
            relative = f"{path.parent.name}/{path.name}"
            sprite = load_sprite(relative, base_size=target)
            if sprite is not None and sprite.get_width() > 0:
                _SPRITE_CACHE[layer] = sprite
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

    _SPRITE_CACHE[layer] = raw
    return raw


def sprite_debug_report():
    """Relato em texto do que o carregamento encontrou.

    Use no terminal, na raiz do projeto:
        py -c "from entities.robot_platform import sprite_debug_report; print(sprite_debug_report())"
    """
    lines = [
        "Pastas verificadas: " + ", ".join(str(f) for f in _candidate_folders()),
    ]
    for layer, label in (("base", "BASE"), ("top", "TOPO")):
        path = _path_for(layer)
        sprite = _load_layer(layer)
        size = sprite.get_size() if sprite is not None else None
        lines.append(
            f"{label}: arquivo={path.name if path else 'NENHUM'} "
            f"carregado={'sim ' + str(size) if sprite else 'NAO'}"
        )
    lines.append(
        "Colisão: "
        f"size={getattr(settings, 'ROBOT_PLATFORM_COLLIDE_SIZE', '-')} "
        f"offset_y={getattr(settings, 'ROBOT_PLATFORM_COLLIDE_OFFSET_Y', 0)}"
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Posição
# ---------------------------------------------------------------------------
def _center_with(offset_name):
    """Centro da camada: casa do Robô mais o offset pedido."""
    offset = getattr(settings, offset_name, 0)
    return (
        settings.ROBOT_POS[0],
        settings.ROBOT_POS[1] + offset,
    )


def base_center():
    """Centro da camada de BASE."""
    return _center_with("ROBOT_PLATFORM_OFFSET_Y")


def top_center():
    """Centro da camada de TOPO."""
    return _center_with("ROBOT_PLATFORM_TOP_OFFSET_Y")


def collide_center():
    """Centro da elipse de colisão."""
    return _center_with("ROBOT_PLATFORM_COLLIDE_OFFSET_Y")


# ---------------------------------------------------------------------------
# Desenho
# ---------------------------------------------------------------------------
def draw_base(surface, camera):
    """Desenha a camada de BASE, na altura do chão.

    Chamado no início do PlayingState.draw(), depois do piso e das fendas.
    Sem arte encontrada, não desenha nada.
    """
    sprite = _load_layer("base")
    if sprite is None:
        return

    pos = camera.apply(base_center())
    center = (int(pos[0]), int(pos[1]))
    surface.blit(sprite, sprite.get_rect(center=center))


def draw_top(surface, camera):
    """Desenha a camada de TOPO, ainda na camada de cenário.

    Chamado DEPOIS do corpo da esfera e ANTES de torres, inimigos, jogador e
    Robô. É isso que coloca o Robô na frente da plataforma, enquanto o topo da
    esfera — desenhado na passada final — continua na frente do Robô.
    """
    sprite = _load_layer("top")
    if sprite is None:
        return

    pos = camera.apply(top_center())
    center = (int(pos[0]), int(pos[1]))
    surface.blit(sprite, sprite.get_rect(center=center))