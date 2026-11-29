"""
entities/player.py
Jogador: movimento WASD, mira com o mouse (no mundo), dash, dano com i-frames
e o sistema de vidas/reaparecimento (3 mortes encerram a run).

Sprites (T14): usa os arquivos de assets/sprites/player/ com a convenção
<personagem>_<estado>_<direcao>_<frame>.png.

Estados disponíveis nos arquivos:
- idle:  1 frame, nas 4 direções (down, up, side_left, side_right);
- walk:  2 frames, nas 4 direções;
- blink: 4 frames, mas SÓ em down, side_left e side_right — não existe blink_up.

Por isso, ao levar dano olhando para cima, a animação de blink cai no idle_up
do personagem. O piscar continua acontecendo, só não tem frames próprios.

DIREÇÃO DOS SPRITES: os arquivos side_left e side_right estão espelhados em
relação ao sentido do movimento (o arquivo side_left mostra o personagem virado
para a direita na tela). Por isso _update_direction() inverte o par: mover para
a esquerda usa side_right e vice-versa. Se a arte for refeita com a convenção
oposta, basta trocar as duas constantes nessa função.

ANIMAÇÃO: o estado visual (idle / walk / blink) usa a flag is_moving, e NÃO o
vetor facing. O facing guarda a última direção de movimento e nunca é zerado,
porque o dash precisa dele — usá-lo para animação prendia o personagem no
estado de caminhada depois do primeiro passo.

A existência do arquivo é checada antes de chamar o sprite_loader: um arquivo
ausente vira "sem frame" e não um placeholder magenta no meio da animação. Sem
nenhum sprite do personagem, o desenho vira o círculo azul de antes, sem
travar o jogo.

A hitbox continua separada do desenho: raio 8 (balance.HITBOX_PLAYER_RADIUS),
menor que o sprite de 32x32. Isso segue a regra do projeto.
"""

import math

import pygame

from config import settings
from config import balance
from utils.health_bar import draw_health_bar
from utils.sprite_loader import load_sprite


# Direções dos arquivos de sprite.
DIRECTION_DOWN = "down"
DIRECTION_UP = "up"
DIRECTION_LEFT = "side_left"
DIRECTION_RIGHT = "side_right"

_DIRECTIONS = (DIRECTION_DOWN, DIRECTION_UP, DIRECTION_LEFT, DIRECTION_RIGHT)

# Estados de animação e quantos frames cada um tem nos arquivos.
_FRAME_COUNTS = {"idle": 1, "walk": 2, "blink": 4}


def _sprite_path(character_key, state, direction, index):
    """Caminho relativo do arquivo de sprite dentro de assets/sprites/player/."""
    return f"{character_key}_{state}_{direction}_{index}.png"


def _load_frame(character_key, state, direction, index):
    """Carrega um frame. Devolve None se o arquivo não existir ou falhar."""
    relative = _sprite_path(character_key, state, direction, index)

    # Checa a existência antes de chamar o loader: assim um arquivo ausente
    # vira "sem frame" e não um placeholder magenta no meio da animação.
    if not (settings.SPRITES_PLAYER / relative).is_file():
        return None

    try:
        return load_sprite(
            f"player/{relative}",
            base_size=(settings.SPRITE_BASE_SIZE, settings.SPRITE_BASE_SIZE),
        )
    except Exception:
        # Sprite corrompido ou loader incompatível: cai no placeholder.
        return None


def load_character_sprites(character_key):
    """
    Carrega todos os frames de um personagem.

    Estrutura devolvida: {"idle": {dir: [Surface, ...]}, "walk": {...}, ...}
    Só entram no dicionário os estados/direções que tenham ao menos um frame.
    """
    sprites = {}
    for state, frame_count in _FRAME_COUNTS.items():
        per_direction = {}
        for direction in _DIRECTIONS:
            frames = []
            for index in range(frame_count):
                surface = _load_frame(character_key, state, direction, index)
                if surface is not None:
                    frames.append(surface)
            if frames:
                per_direction[direction] = frames
        if per_direction:
            sprites[state] = per_direction
    return sprites


def character_portrait(character_key, size):
    """Retrato do personagem (idle_down) ampliado para o menu, ou None."""
    frame = _load_frame(character_key, "idle", DIRECTION_DOWN, 0)
    if frame is None:
        return None
    # Escala por vizinho mais próximo: preserva o pixel art.
    return pygame.transform.scale(frame, size)


class Player:
    """Personagem jogável controlado por WASD + mouse + Espaço (dash)."""

    def __init__(self, character_key, position=None):
        if character_key not in balance.PLAYER_CHARACTERS:
            raise ValueError(f"Personagem desconhecido: {character_key}")

        self.character_key = character_key
        char = balance.PLAYER_CHARACTERS[character_key]

        # Status calculados a partir de balance.
        self.max_hp = round(balance.PLAYER_BASE_HP * char["hp_mult"])
        self.hp = self.max_hp
        self.speed = balance.PLAYER_BASE_SPEED * char["speed_mult"]
        self.damage_mult = char["damage_mult"]

        self.position = (
            list(position) if position is not None else list(settings.PLAYER_START_POS)
        )

        # Vidas e reaparecimento (3 mortes encerram a run).
        self.lives = balance.PLAYER_LIVES       # total de vidas
        self.deaths = 0                         # contador de mortes
        self.respawn_left = 0.0                 # tempo restante até reaparecer
        self.is_down = False                    # caído, aguardando reaparecer

        # Direções (vetores unitários).
        self.facing = (0.0, 0.0)   # última direção de movimento (usada pelo dash)
        self.aim = (1.0, 0.0)      # última direção de mira
        self.aim_point = None      # posição da mira no mundo (mouse via câmera)

        # True apenas nos frames em que o personagem está de fato se deslocando.
        # Controla a animação; não confundir com self.facing, que é histórico.
        self.is_moving = False

        # Dash.
        self.dash_time_left = 0.0
        self.dash_cooldown_left = 0.0

        # i-frames.
        self.iframes_left = 0.0

        # Sprites e animação (T14).
        self.sprites = load_character_sprites(character_key)
        self.direction = DIRECTION_DOWN
        self.anim_time = 0.0

    # ------------------------------------------------------------------
    # Direção e animação
    # ------------------------------------------------------------------
    def _update_direction(self, dir_x, dir_y):
        """Atualiza a direção visual a partir do vetor de movimento.

        O eixo horizontal tem prioridade: andar na diagonal mostra o sprite
        lateral, o que é o padrão em jogos top-down em pixel art.

        ATENÇÃO À INVERSÃO: os arquivos de arte usam a convenção oposta ao
        sentido do movimento na tela — o arquivo "side_left" mostra o
        personagem virado para a direita. Por isso o par é trocado aqui.
        """
        if dir_x > 0:
            # Andando para a direita na tela.
            self.direction = DIRECTION_LEFT
        elif dir_x < 0:
            # Andando para a esquerda na tela.
            self.direction = DIRECTION_RIGHT
        elif dir_y > 0:
            self.direction = DIRECTION_DOWN
        elif dir_y < 0:
            self.direction = DIRECTION_UP

    def _animation_state(self):
        """Estado de animação atual: blink (i-frames), walk ou idle."""
        if self.is_invulnerable():
            return "blink"
        if self.is_moving:
            return "walk"
        return "idle"

    def _frame_duration(self, state):
        """Duração de cada frame do estado, em segundos."""
        if state == "blink":
            return settings.PLAYER_BLINK_FRAME_SECONDS
        if state == "walk":
            return balance.ANIMATION_WALK_FRAME_SECONDS
        return 1.0  # idle: frame único

    def _current_frame_image(self):
        """Imagem do frame atual, ou None quando o personagem não tem sprites."""
        if not self.sprites:
            return None

        state = self._animation_state()
        # Blink não existe em 'up': cai no idle da mesma direção.
        frames = self.sprites.get(state, {}).get(self.direction)
        if not frames:
            frames = self.sprites.get("idle", {}).get(self.direction)
        if not frames:
            # Personagem com sprites mas sem essa direção: usa o primeiro estado.
            for fallback in self.sprites.values():
                for direction_frames in fallback.values():
                    frames = direction_frames
                    break
                if frames:
                    break
        if not frames:
            return None

        frame_duration = self._frame_duration(state)
        index = int(self.anim_time / frame_duration) % len(frames)
        return frames[index]

    # ------------------------------------------------------------------
    # Movimento
    # ------------------------------------------------------------------
    def update(self, dt):
        """Atualiza o jogador. Durante o reaparecimento, apenas conta o tempo;
        sem vidas restantes, não age (a run está encerrando)."""
        self.anim_time += dt

        if self.is_down:
            self.respawn_left -= dt
            if self.respawn_left <= 0:
                self._respawn()
            return

        if self.is_out_of_lives():
            return

        # Timers.
        if self.dash_cooldown_left > 0:
            self.dash_cooldown_left = max(0.0, self.dash_cooldown_left - dt)
        if self.iframes_left > 0:
            self.iframes_left = max(0.0, self.iframes_left - dt)

        if self.dash_time_left > 0:
            # Durante o dash: velocidade multiplicada e direção travada.
            self.dash_time_left = max(0.0, self.dash_time_left - dt)
            if self.facing[0] != 0 or self.facing[1] != 0:
                dir_x, dir_y = self.facing
            else:
                dir_x, dir_y = self.aim_direction()
            speed = self.speed * balance.DASH_SPEED_MULTIPLIER
            self.is_moving = True
        else:
            # Movimento WASD normal.
            keys = pygame.key.get_pressed()
            dx = 0
            dy = 0
            if keys[pygame.K_w]:
                dy -= 1
            if keys[pygame.K_s]:
                dy += 1
            if keys[pygame.K_a]:
                dx -= 1
            if keys[pygame.K_d]:
                dx += 1

            if dx != 0 or dy != 0:
                # Normaliza para não andar mais rápido na diagonal.
                length = math.hypot(dx, dy)
                dir_x = dx / length
                dir_y = dy / length
                self.facing = (dir_x, dir_y)
                self.is_moving = True
            else:
                dir_x = 0.0
                dir_y = 0.0
                self.is_moving = False
            speed = self.speed

        # Direção visual: usa o movimento quando existe, e mantém a última
        # quando o personagem está parado.
        if dir_x != 0 or dir_y != 0:
            self._update_direction(dir_x, dir_y)

        self.position[0] += dir_x * speed * dt
        self.position[1] += dir_y * speed * dt

        self._clamp_position()

    def _respawn(self):
        """Restaura o jogador após o intervalo de reaparecimento."""
        self.is_down = False
        self.respawn_left = 0.0
        self.hp = self.max_hp
        self.position = list(settings.PLAYER_START_POS)
        self.facing = (0.0, 0.0)
        self.is_moving = False
        self.direction = DIRECTION_DOWN
        self.iframes_left = balance.PLAYER_IFRAME_SECONDS

    def _clamp_position(self):
        """Mantém o centro do jogador dentro do mundo, com a margem do sprite."""
        radius = settings.PLACEHOLDER_PLAYER_RADIUS
        self.position[0] = max(radius, min(settings.WORLD_WIDTH - radius, self.position[0]))
        self.position[1] = max(radius, min(settings.WORLD_HEIGHT - radius, self.position[1]))

    # ------------------------------------------------------------------
    # Mira
    # ------------------------------------------------------------------
    def set_aim_point(self, world_pos):
        """Guarda a posição da mira no mundo (já convertida pela câmera)."""
        self.aim_point = (float(world_pos[0]), float(world_pos[1]))

    def aim_direction(self):
        """Vetor unitário do jogador até a mira. Sem mira definida, mantém a última.
        Se a mira estiver exatamente sobre o jogador, mantém a última mira."""
        if self.aim_point is None:
            return self.aim
        dx = self.aim_point[0] - self.position[0]
        dy = self.aim_point[1] - self.position[1]
        if dx == 0 and dy == 0:
            return self.aim
        length = math.hypot(dx, dy)
        self.aim = (dx / length, dy / length)
        return self.aim

    # ------------------------------------------------------------------
    # Dash
    # ------------------------------------------------------------------
    def dash_pressed(self):
        """Inicia o dash se não estiver caído, sem vidas ou em cooldown."""
        if self.is_down or self.is_out_of_lives():
            return False
        if self.dash_time_left > 0 or self.dash_cooldown_left > 0:
            return False
        self.dash_time_left = balance.DASH_DURATION_SECONDS
        self.dash_cooldown_left = balance.DASH_COOLDOWN_SECONDS
        return True

    # ------------------------------------------------------------------
    # Dano, i-frames e vidas
    # ------------------------------------------------------------------
    def take_damage(self, amount):
        """Aplica dano. Não aplica se estiver caído, sem vidas ou em i-frames."""
        if self.is_down or self.is_out_of_lives() or self.is_invulnerable():
            return False
        self.hp = max(0, self.hp - amount)
        self.iframes_left = balance.PLAYER_IFRAME_SECONDS
        # Reinicia a animação de blink para ela começar do primeiro frame.
        self.anim_time = 0.0
        if self.hp <= 0:
            self._handle_death()
        return True

    def _handle_death(self):
        """Registra a morte e decide entre reaparecer ou encerrar."""
        self.deaths += 1
        if self.deaths >= self.lives:
            return  # sem reaparecimento; fim lido por is_out_of_lives()
        self.is_down = True
        self.respawn_left = balance.PLAYER_RESPAWN_SECONDS

    def is_invulnerable(self):
        """True durante os i-frames."""
        return self.iframes_left > 0

    def is_dead(self):
        """True quando hp <= 0 (não liga diretamente ao fim da run)."""
        return self.hp <= 0

    def is_out_of_lives(self):
        """True quando as mortes esgotaram as vidas (fim da run)."""
        return self.deaths >= self.lives

    def lives_left(self):
        """Vidas restantes (para o HUD)."""
        return self.lives - self.deaths

    # ------------------------------------------------------------------
    # Dano da arma
    # ------------------------------------------------------------------
    def damage_for_weapon(self, base_damage):
        """Dano efetivo da arma, aplicando o multiplicador do personagem."""
        return base_damage * self.damage_mult

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha o personagem com sprite, ou o placeholder quando não há."""
        if self.is_down or self.is_out_of_lives():
            return

        draw_health_bar(surface, camera, self.position, self.hp, self.max_hp)

        center = camera.apply(self.position)
        image = self._current_frame_image()

        if image is not None:
            surface.blit(image, image.get_rect(center=(int(center[0]), int(center[1]))))
            self._draw_aim_line(surface, center, alpha=settings.PLAYER_AIM_LINE_ALPHA)
            return

        # Placeholder: círculo + linha de mira sólida (comportamento anterior).
        draw_circle = True
        if self.is_invulnerable():
            period = settings.PLACEHOLDER_BLINK_PERIOD_MS
            # Máscara de paridade: alterna visível/invisível a cada período.
            draw_circle = ((pygame.time.get_ticks() // period) & 1) == 0

        if draw_circle:
            pygame.draw.circle(
                surface,
                settings.PLACEHOLDER_PLAYER_COLOR,
                center,
                settings.PLACEHOLDER_PLAYER_RADIUS,
            )

        self._draw_aim_line(
            surface, center, alpha=255, length=settings.PLACEHOLDER_AIM_LINE_LENGTH
        )

    def _draw_aim_line(self, surface, center, alpha, length=None):
        """Linha curta na direção da mira, desenhada sobre o sprite.

        A superfície com alfa é criada só do tamanho do segmento. Criar uma
        superfície do tamanho da janela por frame custa caro e não muda o
        resultado visual.
        """
        if length is None:
            length = settings.PLAYER_AIM_LINE_LENGTH

        dir_x, dir_y = self.aim_direction()
        start = (int(center[0]), int(center[1]))
        end = (int(center[0] + dir_x * length), int(center[1] + dir_y * length))

        color = (
            settings.PLAYER_AIM_LINE_COLOR
            if alpha < 255
            else settings.PLACEHOLDER_PLAYER_COLOR
        )

        left = min(start[0], end[0]) - 1
        top = min(start[1], end[1]) - 1
        width = abs(start[0] - end[0]) + 2
        height = abs(start[1] - end[1]) + 2

        line_surface = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.line(
            line_surface,
            (*color, alpha),
            (start[0] - left, start[1] - top),
            (end[0] - left, end[1] - top),
            1,
        )
        surface.blit(line_surface, (left, top))