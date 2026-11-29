"""
entities/time_machine.py
Máquina do Tempo (a esfera): alvo central protegido pelo jogador.

Não tem i-frames; o HP só muda por dano e reparo. Quando chega a 0, a run
termina. O reaparecimento do jogador NÃO restaura a esfera.

SPRITES: a arte é procurada em DUAS pastas, nesta ordem de preferência:
  1. assets/sprites/machine/       (nome previsto na estrutura do projeto)
  2. assets/sprites/time_machine/  (nome alternativo em uso)
O primeiro arquivo encontrado vence. Dentro da pasta, a busca por estágio é:
  a) nomes explícitos (maquina_tempo_estagio_<i> / machine_stage_<i>);
  b) qualquer nome com "estagio<i>" ou "stage<i>";
  c) se houver UM ÚNICO png na pasta, ele serve para os quatro estágios.

Tudo é carregado UMA vez (cache de módulo). Sem arte, o desenho cai no círculo
colorido do placeholder — o jogo nunca quebra por falta de sprite.

DIAGNÓSTICO: sprite_debug_report() devolve em texto o que foi encontrado e
qual arquivo cada estágio resolveu. Ver o docstring da função.
"""

import re
from pathlib import Path

import pygame

from config import settings
from config import balance


# Raiz de sprites, derivada da localização deste arquivo (entities/ está um
# nível abaixo da raiz do projeto).
_SPRITES_ROOT = Path(__file__).resolve().parent.parent / "assets" / "sprites"

# Pastas onde a arte da máquina do tempo pode estar, em ordem de preferência.
_CANDIDATE_DIRS = (
    _SPRITES_ROOT / "machine",
    _SPRITES_ROOT / "time_machine",
)

# Extensões aceitas.
_IMAGE_SUFFIXES = (".png", ".webp", ".bmp", ".jpg", ".jpeg")

# Nomes explícitos por estágio, em ordem de preferência.
_EXPLICIT_NAMES = (
    ("maquina_tempo_estagio_0.png", "machine_stage_0.png"),
    ("maquina_tempo_estagio_1.png", "machine_stage_1.png"),
    ("maquina_tempo_estagio_2.png", "machine_stage_2.png"),
    ("maquina_tempo_estagio_3.png", "machine_stage_3.png"),
)

# Footprint do desenho: o mesmo do placeholder, para a troca de arte não
# alterar o tamanho da esfera no mapa.
_SPRITE_BASE_SIZE = (64, 64)
# Cache por estágio: None marca "já procurei e não existe".
_SPRITE_CACHE = {}

# Índice de imagens por pasta, descoberto uma única vez (None = ainda não li).
_DISCOVERY_CACHE = {}


# ---------------------------------------------------------------------------
# Descoberta e carregamento
# ---------------------------------------------------------------------------
def _images_in(folder):
    """Lista ordenada das imagens numa pasta. Vazia se a pasta não existir."""
    if folder in _DISCOVERY_CACHE:
        return _DISCOVERY_CACHE[folder]

    images = []
    if folder.is_dir():
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.suffix.lower() in _IMAGE_SUFFIXES:
                images.append(path)

    _DISCOVERY_CACHE[folder] = images
    return images


def _stage_from_name(filename, stage):
    """True se o nome do arquivo corresponde ao índice de estágio."""
    lowered = filename.lower()
    for prefix in ("estagio", "stage"):
        for separator in ("_", "-", ""):
            pattern = f"{prefix}{separator}{stage}"
            # Delimita o número: "estagio_1" não deve casar com "estagio_10".
            if re.search(re.escape(pattern) + r"(?!\d)", lowered):
                return True
    return False


def _path_for_stage(stage):
    """Arquivo do estágio, ou None. Percorre as pastas na ordem de preferência."""
    # 1) Nomes explícitos, em cada pasta candidata.
    if 0 <= stage < len(_EXPLICIT_NAMES):
        for folder in _CANDIDATE_DIRS:
            if not folder.is_dir():
                continue
            for filename in _EXPLICIT_NAMES[stage]:
                candidate = folder / filename
                if candidate.is_file():
                    return candidate

    # 2) Qualquer nome com o índice do estágio.
    for folder in _CANDIDATE_DIRS:
        for path in _images_in(folder):
            if _stage_from_name(path.name, stage):
                return path

    # 3) Um único arquivo na pasta serve para todos os estágios.
    for folder in _CANDIDATE_DIRS:
        images = _images_in(folder)
        if len(images) == 1:
            return images[0]

    return None


def _load_from_path(path):
    """Carrega e ajusta o sprite ao footprint da esfera.

    Tenta o sprite_loader do projeto; se falhar, carrega direto pelo pygame.
    Nunca levanta exceção: devolve None quando não deu.
    """
    target = _SPRITE_BASE_SIZE

    try:
        from utils.sprite_loader import load_sprite
    except Exception:
        load_sprite = None

    if load_sprite is not None:
        # O sprite_loader espera caminho relativo à raiz de sprites.
        try:
            relative = f"{path.parent.name}/{path.name}"
            sprite = load_sprite(relative, base_size=target)
            if sprite is not None and sprite.get_width() > 0:
                return sprite
        except Exception:
            pass

    # Fallback direto: lê o arquivo e escala para o footprint.
    try:
        raw = pygame.image.load(str(path))
        raw = raw.convert_alpha()
    except Exception:
        return None

    if raw.get_size() != target:
        try:
            raw = pygame.transform.smoothscale(raw, target)
        except Exception:
            raw = pygame.transform.scale(raw, target)
    return raw


def _load_stage_sprite(stage):
    """Sprite do estágio, carregado uma única vez. None quando não há arte."""
    if stage in _SPRITE_CACHE:
        return _SPRITE_CACHE[stage]

    sprite = None
    path = _path_for_stage(stage)
    if path is not None:
        sprite = _load_from_path(path)

    _SPRITE_CACHE[stage] = sprite
    return sprite


def sprite_debug_report():
    """Relato em texto do que o carregamento encontrou.

    Use no terminal, na raiz do projeto:
        py -c "from entities.time_machine import sprite_debug_report; print(sprite_debug_report())"
    """
    lines = [f"Footprint alvo: {_SPRITE_BASE_SIZE}"]
    for folder in _CANDIDATE_DIRS:
        images = _images_in(folder)
        lines.append(
            f"{folder.name}/ -> existe={folder.is_dir()} "
            f"imagens={[p.name for p in images] or 'nenhuma'}"
        )
    for stage in range(4):
        path = _path_for_stage(stage)
        sprite = _load_stage_sprite(stage)
        size = sprite.get_size() if sprite is not None else None
        lines.append(
            f"Estágio {stage}: pasta={path.parent.name if path else '-'} "
            f"arquivo={path.name if path else 'NENHUM'} "
            f"carregado={'sim ' + str(size) if sprite else 'NAO'}"
        )
    return "\n".join(lines)


class TimeMachine:
    """Esfera central com SPHERE_MAX_HP e 4 estágios visuais."""

    def __init__(self):
        self.position = list(settings.TIME_MACHINE_POS)
        self.max_hp = balance.SPHERE_MAX_HP
        self.hp = self.max_hp

    # ------------------------------------------------------------------
    # Dano e destruição
    # ------------------------------------------------------------------
    def take_damage(self, amount):
        """Reduz o HP (mínimo 0), sem i-frames. Retorna True se aplicou."""
        if self.is_destroyed():
            return False
        self.hp = max(0, self.hp - amount)
        return True

    def is_destroyed(self):
        """True quando o HP chega a 0."""
        return self.hp <= 0

    # ------------------------------------------------------------------
    # Reparo
    # ------------------------------------------------------------------
    def can_repair(self, fragments_available):
        """True se a esfera não estiver destruída, tiver HP a recuperar e o
        jogador possuir fragmentos suficientes."""
        return (
            not self.is_destroyed()
            and self.hp < self.max_hp
            and fragments_available >= balance.SPHERE_REPAIR_COST_FRAGMENTS
        )

    def apply_repair(self):
        """Aplica o reparo, limitado ao HP máximo. Retorna o HP recuperado.
        Não repara com a esfera destruída nem cheia."""
        if self.is_destroyed() or self.hp >= self.max_hp:
            return 0
        recovered = min(balance.SPHERE_REPAIR_HP, self.max_hp - self.hp)
        self.hp += recovered
        return recovered

    # ------------------------------------------------------------------
    # Update e estágios
    # ------------------------------------------------------------------
    def update(self, dt):
        """Aplica a regeneração passiva (0 hoje, mas a regra existe)."""
        if self.is_destroyed():
            return
        self.hp = min(self.max_hp, self.hp + balance.SPHERE_REGEN_PER_SECOND * dt)

    def is_alert(self):
        """True quando o HP está abaixo do último limiar (25%)."""
        return self.hp / self.max_hp < balance.SPHERE_STAGE_THRESHOLDS[2]

    def stage_index(self):
        """Índice do estágio (0 a 3) pelos limiares de balance. Use apenas
        com a esfera viva.

        0 = cheia, 1 = abaixo do 1º limiar, 2 = abaixo do 2º, 3 = abaixo do 3º.
        """
        ratio = self.hp / self.max_hp
        for i, threshold in enumerate(balance.SPHERE_STAGE_THRESHOLDS):
            if ratio >= threshold:
                return i
        return len(balance.SPHERE_STAGE_THRESHOLDS)

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha a esfera: sprite do estágio atual ou o placeholder."""
        if self.is_destroyed():
            return

        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))

        sprite = _load_stage_sprite(self.stage_index())
        if sprite is not None:
            surface.blit(sprite, sprite.get_rect(center=center))
        else:
            self._draw_placeholder(surface, center)

        # Anel vermelho de alerta, visível também sobre o sprite.
        if self.is_alert():
            pygame.draw.circle(
                surface,
                settings.RED,
                center,
                settings.PLACEHOLDER_SPHERE_RADIUS,
                width=settings.UI_LINE_WIDTH,
            )

    def _draw_placeholder(self, surface, center):
        """Círculo provisório na cor do estágio, com contorno."""
        pygame.draw.circle(
            surface,
            settings.SPHERE_STAGE_COLORS[self.stage_index()],
            center,
            settings.PLACEHOLDER_SPHERE_RADIUS,
        )
        pygame.draw.circle(
            surface,
            settings.CYAN,
            center,
            settings.PLACEHOLDER_SPHERE_RADIUS,
            width=settings.UI_LINE_WIDTH,
        )