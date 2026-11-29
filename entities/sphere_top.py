"""
entities/sphere_top.py
Camada de CIMA da Máquina do Tempo (a esfera).

A esfera é desenhada em DUAS camadas de arte, com papéis opostos:

- CORPO (por baixo): maquina_tempo_estagio_<i>.png, desenhado por
  entities/time_machine.py na camada de entidades. Fica atrás dos inimigos, do
  jogador, do Robô, das torres e das partículas.

- TOPO (por cima): esfera_estagio_<i>.png, desenhado AQUI em draw_top(), no fim
  do PlayingState.draw(). Fica acima de todas as entidades e de todos os
  rótulos do mundo.

POR QUE DUAS CAMADAS: o corpo da esfera FLUTUA — a colisão sólida é só na base
(elipse + dois trapézios, em systems/collision.py). Com o topo sempre na
frente, quem passa por trás da esfera aparece corretamente escondido por ela.
É a leitura de profundidade de uma visão top-down.

O estágio acompanha o HP: draw_top() recebe stage_index() da TimeMachine e
procura a arte daquele estágio. Sem o arquivo do estágio, cai no estágio 0.
Sem nenhum arquivo, NADA é desenhado — uma camada invisível é melhor que um
retângulo provisório cobrindo o centro do mapa.

POSIÇÃO: mesma âncora da esfera (settings.TIME_MACHINE_POS) mais
settings.SPHERE_TOP_OFFSET_Y. O tamanho final vem de settings.SPHERE_TOP_SIZE;
se a constante não existir, o módulo tenta o _SPRITE_BASE_SIZE de
entities/time_machine.py e, em último caso, o placeholder.

Escala com vizinho mais próximo (pygame.transform.scale), para não borrar a
pixel art. Carregado UMA vez por execução (cache de módulo).

DIAGNÓSTICO: sprite_debug_report() devolve em texto o que foi encontrado.
"""

import re

import pygame

from config import settings

try:
    from utils.sprite_loader import load_sprite
except Exception:
    load_sprite = None


_IMAGE_SUFFIXES = (".png", ".webp", ".bmp", ".jpg", ".jpeg")

# Cache por estágio: None marca "já procurei e não existe".
_SPRITE_CACHE = {}

_DISCOVERY_CACHE = {"loaded": False, "images": []}

# Quantidade de estágios visuais da esfera (cai no estágio 0 como reserva).
_MAX_STAGE_FALLBACK = 3


# ---------------------------------------------------------------------------
# Descoberta e carregamento
# ---------------------------------------------------------------------------
def _candidate_folders():
    """Pastas onde a arte do topo pode estar, em ordem de preferência."""
    folders = []
    for name in ("SPRITES_TIME_MACHINE", "SPRITES_DIR", "ASSETS_DIR"):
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


def _name_has_stage(filename, stage):
    """True se o nome do arquivo carrega o número do estágio."""
    for prefix in ("estagio", "stage"):
        for separator in ("_", "-", ""):
            pattern = f"{prefix}{separator}{stage}"
            # Delimita o número: "estagio_1" não deve casar com "estagio_10".
            if re.search(re.escape(pattern) + r"(?!\d)", filename):
                return True
    return False


def _is_top_name(filename):
    """True se o nome identifica a camada de CIMA da esfera.

    Exigir "esfera" ou "sphere" evita pegar o corpo (maquina_tempo_*) por
    engano, e evita que um atlas qualquer da pasta seja usado como topo.
    """
    lowered = filename.lower()
    return "esfera" in lowered or "sphere" in lowered


def _path_for_stage(stage):
    """Arquivo do estágio, ou None."""
    images = _discover_images()
    if not images:
        return None

    # 1) Nomes explícitos por estágio, nas pastas candidatas.
    wanted = (
        f"esfera_estagio_{stage}.png",
        f"sphere_top_{stage}.png",
        f"esfera_top_{stage}.png",
    )
    for folder in _candidate_folders():
        if not folder.is_dir():
            continue
        for name in wanted:
            candidate = folder / name
            if candidate.is_file():
                return candidate

    # 2) Qualquer nome com "esfera"/"sphere" que carregue o número do estágio.
    for path in images:
        lowered = path.name.lower()
        if not _is_top_name(lowered):
            continue
        if _name_has_stage(lowered, stage):
            return path

    # 3) Um único arquivo com "esfera"/"sphere" serve para todos os estágios.
    candidates = [p for p in images if _is_top_name(p.name.lower())]
    if len(candidates) == 1:
        return candidates[0]

    return None


def _target_size():
    """Tamanho final do topo na tela.

    Prefere settings.SPHERE_TOP_SIZE. Se a constante não existir, herda o
    tamanho com que entities/time_machine.py desenha o corpo — é o que garante
    que as duas camadas encaixem sem ajuste manual.
    """
    size = getattr(settings, "SPHERE_TOP_SIZE", None)
    if size is not None:
        return size

    try:
        from entities import time_machine

        return time_machine._SPRITE_BASE_SIZE
    except Exception:
        side = settings.PLACEHOLDER_SPHERE_RADIUS * 2
        return (side, side)


def _load_from_path(path):
    """Carrega e escala o arquivo para o tamanho alvo. None se não deu."""
    target = _target_size()

    # Caminho preferido: o loader do projeto, por consistência.
    if load_sprite is not None:
        try:
            relative = f"{path.parent.name}/{path.name}"
            sprite = load_sprite(relative, base_size=target)
            if sprite is not None and sprite.get_width() > 0:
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
    return raw


def _load_stage(stage):
    """Sprite do estágio, carregado uma única vez. None quando não há arte."""
    if stage in _SPRITE_CACHE:
        return _SPRITE_CACHE[stage]

    sprite = None
    path = _path_for_stage(stage)
    if path is None and stage != 0:
        # Sem arte do estágio: reusa o estágio 0.
        path = _path_for_stage(0)
    if path is not None:
        sprite = _load_from_path(path)

    _SPRITE_CACHE[stage] = sprite
    return sprite


def sprite_debug_report():
    """Relato em texto do que o carregamento encontrou.

    Use no terminal, na raiz do projeto:
        py -c "from entities.sphere_top import sprite_debug_report; print(sprite_debug_report())"
    """
    candidates = [p.name for p in _discover_images() if _is_top_name(p.name.lower())]
    lines = [
        "Pastas verificadas: " + ", ".join(str(f) for f in _candidate_folders()),
        f"Candidatos com 'esfera'/'sphere': {candidates or 'nenhum'}",
        f"Tamanho alvo: {_target_size()}",
        f"Deslocamento Y: {getattr(settings, 'SPHERE_TOP_OFFSET_Y', 0)}",
    ]
    for stage in range(_MAX_STAGE_FALLBACK + 1):
        path = _path_for_stage(stage)
        sprite = _load_stage(stage)
        size = sprite.get_size() if sprite is not None else None
        lines.append(
            f"Estágio {stage}: arquivo={path.name if path else 'NENHUM'} "
            f"carregado={'sim ' + str(size) if sprite else 'NAO'}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Posição e desenho
# ---------------------------------------------------------------------------
def top_center():
    """Centro onde a camada de cima é desenhada."""
    return (
        settings.TIME_MACHINE_POS[0],
        settings.TIME_MACHINE_POS[1] + getattr(settings, "SPHERE_TOP_OFFSET_Y", 0),
    )


def draw_top(surface, camera, stage=0):
    """Desenha a camada de CIMA da esfera acima de todo o mundo.

    Chamado no fim do PlayingState.draw(), depois dos corpos e dos rótulos.
    Sem arte encontrada, não desenha nada.
    """
    try:
        index = int(stage)
    except (TypeError, ValueError):
        index = 0
    if index < 0:
        index = 0

    sprite = _load_stage(index)
    if sprite is None:
        return

    pos = camera.apply(top_center())
    center = (int(pos[0]), int(pos[1]))
    surface.blit(sprite, sprite.get_rect(center=center))