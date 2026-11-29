"""
utils/animation.py
Animação dos sprites dos inimigos do Espaço Inefável (T8b).

Convenção dos arquivos (pasta assets/sprites/enemies):
    <kind>_<estado>_<direção>_<frame>.png
Exemplo: soldado_alemao_a_walk_side_left_0.png

Estados:
- "walk": o inimigo se moveu neste frame (alterna os frames _0 e _1 a cada
  balance.ANIMATION_WALK_FRAME_SECONDS);
- "idle": o inimigo está parado (no anel, atacando, surgindo ou caçando sem
  alcançar o alvo). Usa sempre o frame _0.

Direções: down, up, side_left e side_right, escolhidas pelo eixo dominante do
vetor de movimento. Sem movimento, a última direção é mantida.

O carregamento é feito uma única vez por combinação (kind, estado, direção,
frame): o cache é compartilhado por todos os inimigos. Frame ausente não
derruba o jogo — o sprite_loader devolve o placeholder dele.
"""

import pygame

from config import balance
from utils import sprite_loader


# Estados de animação (strings: nada de número mágico no código).
STATE_IDLE = "idle"
STATE_WALK = "walk"

# Direções da convenção de nomes dos sprites.
DIRECTION_DOWN = "down"
DIRECTION_UP = "up"
DIRECTION_SIDE_LEFT = "side_left"
DIRECTION_SIDE_RIGHT = "side_right"

# As entidades são desenhadas de frente: direção assumida antes do primeiro
# movimento.
DEFAULT_DIRECTION = DIRECTION_DOWN

# Frames usados por cada estado. O idle tem só o primeiro; o walk alterna.
_WALK_FRAMES = (0, 1)
_IDLE_FRAME = 0

# Subpasta dos sprites de inimigo dentro de assets/sprites.
ENEMIES_SPRITE_FOLDER = "enemies"


def direction_from_vector(dx, dy, previous):
    """Retorna a direção do sprite a partir do vetor de movimento.

    Escolhe pelo eixo dominante: |dx| > |dy| usa side_right/side_left, senão
    up/down. Sem movimento (dx == dy == 0), devolve a direção anterior para o
    inimigo não girar quando para.
    """
    if not previous:
        previous = DEFAULT_DIRECTION

    if dx == 0 and dy == 0:
        return previous

    if abs(dx) > abs(dy):
        return DIRECTION_SIDE_LEFT if dx > 0 else DIRECTION_SIDE_RIGHT

    return DIRECTION_DOWN if dy > 0 else DIRECTION_UP


def frame_key(kind, state, direction, frame_index):
    """Monta o nome do frame: <kind>_<state>_<direction>_<frame_index>."""
    return f"{kind}_{state}_{direction}_{frame_index}"


class AnimationCache:
    """Cache dos frames já carregados (um carregamento por combinação)."""

    def __init__(self):
        self._frames = {}

    def get_frame(self, kind, state, direction, frame_index):
        """Retorna o Surface do frame, carregando e cacheando na primeira vez.

        Retorna None quando o sprite não existe e o sprite_loader não devolveu
        nenhum placeholder; nesse caso quem desenha usa o seu próprio
        placeholder. O None também fica cacheado, para não tocar no disco de
        novo a cada frame.
        """
        cache_key = (kind, state, direction, frame_index)
        if cache_key in self._frames:
            return self._frames[cache_key]

        sprite_name = f"{frame_key(kind, state, direction, frame_index)}.png"
        sprite_path = f"{ENEMIES_SPRITE_FOLDER}/{sprite_name}"

        try:
            frame = sprite_loader.load_sprite(sprite_path)
        except Exception:
            # Asset quebrado ou loader sem placeholder: segue sem sprite em vez
            # de derrubar o jogo no meio da partida.
            frame = None

        self._frames[cache_key] = frame
        return frame

    def clear(self):
        """Descarta o cache (útil se os assets mudarem em tempo de execução)."""
        self._frames.clear()


# Cache compartilhado: o mesmo frame nunca é carregado duas vezes, mesmo com
# vários inimigos do mesmo tipo na tela.
_FRAME_CACHE = AnimationCache()


class EnemyAnimator:
    """Estado, direção e frame atual de um inimigo."""

    def __init__(self, kind, cache=None):
        self.kind = kind
        self._cache = cache if cache is not None else _FRAME_CACHE

        self.direction = DEFAULT_DIRECTION
        self.state = STATE_IDLE

        # Relógio do walk e índice dentro de _WALK_FRAMES.
        self._walk_timer = 0.0
        self._walk_index = 0

    def update(self, dt, moving, dx, dy):
        """Atualiza estado, direção e o relógio do walk.

        moving: True quando o inimigo se moveu neste frame.
        dx, dy: vetor de movimento real do frame (zero quando parado).
        """
        # A direção é recalculada sempre; parado, o vetor é zero e a direção
        # anterior é preservada.
        self.direction = direction_from_vector(dx, dy, self.direction)

        if not moving:
            # Parado (anel, ataque, surgimento): idle e relógio zerado, para o
            # walk recomeçar do primeiro frame quando voltar a andar.
            self.state = STATE_IDLE
            self._walk_timer = 0.0
            self._walk_index = 0
            return

        self.state = STATE_WALK

        # Intervalo inválido (zero ou negativo): fica no primeiro frame do walk
        # em vez de entrar em laço infinito.
        if balance.ANIMATION_WALK_FRAME_SECONDS <= 0:
            self._walk_timer = 0.0
            self._walk_index = 0
            return

        self._walk_timer += dt
        while self._walk_timer >= balance.ANIMATION_WALK_FRAME_SECONDS:
            self._walk_timer -= balance.ANIMATION_WALK_FRAME_SECONDS
            self._walk_index = (self._walk_index + 1) % len(_WALK_FRAMES)

    def current_frame(self):
        """Surface do frame atual, ou None se o sprite não existir."""
        if not self.kind:
            return None

        if self.state == STATE_WALK:
            frame_index = _WALK_FRAMES[self._walk_index]
        else:
            frame_index = _IDLE_FRAME

        return self._cache.get_frame(
            self.kind,
            self.state,
            self.direction,
            frame_index,
        )