"""
entities/robot.py
Robô coletor do Espaço Inefável.

O Robô não tem HP, não participa de combate e é ignorado pelos inimigos.

Regras:
- Começa INATIVO, parado na posição de casa (settings.ROBOT_POS).
- É ativado pagando ROBOT_UNLOCK_COST na Bancada de Engenharia.
- Ativo, enxerga o MAPA INTEIRO: escolhe o drop mais próximo de qualquer
  distância e anda até ele. Sem drops, volta para casa. Não existe raio de
  busca e nenhum círculo de busca é desenhado.
- Ao encostar num drop (ROBOT_PICKUP_RADIUS), coleta direto na Economy.
- Cada nível aumenta a velocidade E o bônus de fragmentos coletados, conforme
  ROBOT_FRAGMENT_BONUS_BY_LEVEL: x1,00 / x1,25 / x1,50 / x1,75 / x2,00 / x3,00.

COLISÃO: o Robô é SÓLIDO contra a mobília do mapa. Ele é repelido da base da
esfera e da bancada. A PLATAFORMA fica de fora de propósito: é a casa dele, o
ponto para onde sempre volta.

RESOLUÇÃO COM DESVIO (o Robô não trava): o empurrão puro devolveria o Robô
exatamente para a borda. Como ele insiste em ir em frente, o resultado seria
"anda, é devolvido ao mesmo ponto, anda de novo" — deslocamento zero, Robô
preso. Por isso ele usa collision.resolve_slide(), que RECUSA a repulsão a 90°
e sempre acrescenta uma componente lateral: o Robô é repelido para trás, mas
um pouco para a direita ou para a esquerda, e escorrega pela borda.

SEM PATHFINDING: o deslocamento é em linha reta. O contorno é local — o desvio
lateral da colisão —, não uma busca de rota. Coerente com a regra do projeto.

ANIMAÇÃO (T14): usa os sprites de assets/sprites/robot/ com a convenção
robo_<estado>_<direcao>_<frame>.png.
- idle: 1 frame, nas quatro direções;
- walk: 2 frames, nas quatro direções;
- NÃO existe blink: o Robô nunca recebe dano, então não há animação de dano.

A direção visual é escolhida pelo vetor de deslocamento do frame. Como o Robô
anda devagar, o eixo horizontal tem prioridade para não piscar entre direções
numa trajetória diagonal.

DIREÇÃO DOS SPRITES: assim como os do jogador, os arquivos side_left e
side_right estão espelhados em relação ao sentido do movimento na tela. Por
isso _update_direction() inverte o par.

O conjunto de sprites é carregado UMA vez por execução (cache de módulo).

SEM ANEL DE STATUS: o estado (ativo/inativo) aparece no rótulo acima dele e no
HUD — não em um círculo permanente em volta do sprite.

DESENHO EM DUAS PASSADAS: draw() desenha sombra e sprite; draw_label() desenha
o rótulo. O PlayingState chama todos os draw() primeiro e todos os draw_label()
depois, numa passada final — assim nenhum nome fica escondido atrás de outro
sprite.
"""

import math

import pygame

from config import balance
from config import settings
from systems import collision
from utils.sprite_loader import load_sprite


# Direções dos arquivos de sprite.
DIRECTION_DOWN = "down"
DIRECTION_UP = "up"
DIRECTION_LEFT = "side_left"
DIRECTION_RIGHT = "side_right"

_DIRECTIONS = (DIRECTION_DOWN, DIRECTION_UP, DIRECTION_LEFT, DIRECTION_RIGHT)

# Estados de animação e quantos frames cada um tem nos arquivos.
_FRAME_COUNTS = {"idle": 1, "walk": 2}

# Distância mínima (px) para considerar que o Robô realmente andou no frame.
_MIN_TRAVEL = 0.01

# Por quantos frames o Robô segura o lado do desvio depois de encostar. Evita
# que ele troque de lado a cada frame no meio do contorno, o que produziria um
# vaivém visível na borda do obstáculo.
_SLIDE_HOLD_FRAMES = 10

# Cache do conjunto de sprites: carregado uma vez por execução.
_SPRITE_CACHE = None


def _load_frame(state, direction, index):
    """Carrega um frame do Robô. Devolve None se o arquivo não existir."""
    relative = f"robo_{state}_{direction}_{index}.png"

    # Checa a existência antes de chamar o loader: um arquivo ausente vira
    # "sem frame" e não um placeholder magenta no meio da animação.
    if not (settings.SPRITES_ROBOT / relative).is_file():
        return None

    try:
        return load_sprite(
            f"robot/{relative}",
            base_size=settings.ROBOT_SPRITE_BASE_SIZE,
        )
    except Exception:
        # Sprite corrompido ou loader incompatível: cai no placeholder.
        return None


def load_robot_sprites():
    """Carrega todos os frames do Robô, uma única vez por execução.

    Estrutura devolvida: {"idle": {dir: [Surface, ...]}, "walk": {...}}
    Só entram no dicionário os estados/direções que tenham ao menos um frame.
    """
    global _SPRITE_CACHE
    if _SPRITE_CACHE is not None:
        return _SPRITE_CACHE

    sprites = {}
    for state, frame_count in _FRAME_COUNTS.items():
        per_direction = {}
        for direction in _DIRECTIONS:
            frames = []
            for index in range(frame_count):
                surface = _load_frame(state, direction, index)
                if surface is not None:
                    frames.append(surface)
            if frames:
                per_direction[direction] = frames
        if per_direction:
            sprites[state] = per_direction

    _SPRITE_CACHE = sprites
    return sprites


class Robot:
    """Robô coletor (sem HP, sem combate, mas com colisão sólida)."""

    def __init__(self):
        # Posição de casa: para onde ele volta quando não há drop no mapa.
        self.home = list(settings.ROBOT_POS)
        self.position = list(settings.ROBOT_POS)

        # Sprites e animação.
        self.sprites = load_robot_sprites()
        self.direction = DIRECTION_DOWN
        self.anim_time = 0.0
        # True apenas nos frames em que o Robô de fato se deslocou.
        self.is_moving = False

        # Contorno: quantos frames ainda segurar o lado do desvio, e qual lado
        # (+1 direita / -1 esquerda / 0 ainda não escolhido).
        self._slide_hold = 0
        self._slide_sign = 0

        self.unlocked = False
        self.level = 0

    # ------------------------------------------------------------------
    # Estado e progressão
    # ------------------------------------------------------------------
    def unlock(self):
        """Ativa o Robô coletor. Retorna True se ativou agora."""
        if self.unlocked:
            return False
        self.unlocked = True
        return True

    def upgrade(self):
        """Sobe um nível, respeitando ROBOT_MAX_LEVEL. Retorna o novo nível."""
        if not self.unlocked:
            return self.level
        if self.level >= balance.ROBOT_MAX_LEVEL:
            return self.level
        self.level += 1
        return self.level

    def speed(self):
        """Velocidade atual em px/s."""
        return balance.robot_speed_for_level(self.level)

    def fragment_bonus(self):
        """Multiplicador de fragmentos coletados no nível atual."""
        return balance.robot_fragment_bonus(self.level)

    def is_max_level(self):
        """True quando o Robô já está no nível máximo."""
        return self.level >= balance.ROBOT_MAX_LEVEL

    # ------------------------------------------------------------------
    # Interação (tecla E perto do Robô)
    # ------------------------------------------------------------------
    def is_player_near(self, player_position):
        """True se o jogador estiver dentro do raio de interação."""
        dist = math.hypot(
            player_position[0] - self.position[0],
            player_position[1] - self.position[1],
        )
        return dist <= settings.ROBOT_INTERACT_RADIUS

    def on_interact(self):
        """Mensagem curta de feedback ao apertar E perto do Robô."""
        if not self.unlocked:
            return "Robô inativo: ative na Bancada de Engenharia"
        return f"Robô coletor Nv {self.level} (fragmentos x{_format_bonus(self.fragment_bonus())})"

    # ------------------------------------------------------------------
    # Direção e animação
    # ------------------------------------------------------------------
    def _update_direction(self, dir_x, dir_y):
        """Atualiza a direção visual a partir do vetor de deslocamento.

        O eixo horizontal tem prioridade: numa diagonal o Robô mostra o sprite
        lateral, evitando que ele pisque entre direções numa trajetória oblíqua.

        ATENÇÃO À INVERSÃO: os arquivos de arte usam a convenção oposta ao
        sentido do movimento na tela — o arquivo "side_left" mostra o Robô
        virado para a direita. Por isso o par é trocado aqui.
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

    def _current_frame_image(self):
        """Imagem do frame atual, ou None quando não há sprites disponíveis."""
        if not self.sprites:
            return None

        state = "walk" if self.is_moving else "idle"
        frames = self.sprites.get(state, {}).get(self.direction)

        if not frames:
            # Direção sem frame nesse estado: usa o idle da mesma direção.
            frames = self.sprites.get("idle", {}).get(self.direction)

        if not frames:
            # Sem essa direção: usa o primeiro conjunto disponível.
            for fallback in self.sprites.values():
                for direction_frames in fallback.values():
                    frames = direction_frames
                    break
                if frames:
                    break

        if not frames:
            return None

        if state == "walk":
            duration = settings.ROBOT_WALK_FRAME_SECONDS
            index = int(self.anim_time / duration) % len(frames)
            return frames[index]

        return frames[0]

    # ------------------------------------------------------------------
    # Update: procura, anda, desvia e coleta
    # ------------------------------------------------------------------
    def update(self, dt, drops, economy, player_position=None):
        """Atualiza o Robô e devolve a lista de drops restante.

        Inativo: não se move e não coleta.
        Ativo: coleta o que estiver ao alcance, vai atrás do drop mais próximo
        (mapa inteiro) e, sem alvo, volta para casa.

        A ORDEM importa: primeiro o passo, depois a resolução da colisão. Assim
        o Robô é corrigido para a borda do obstáculo no mesmo frame em que
        tentou entrar nele, sem depender da ordem de update das outras
        entidades.
        """
        if not self.unlocked:
            # Inativo: fica parado na pose de idle.
            self.is_moving = False
            self._slide_hold = 0
            self._slide_sign = 0
            return drops

        drops = self._collect_near(drops, economy)

        target = self._nearest_drop(drops)
        destination = target.position if target is not None else self.home

        was_moving = self.is_moving
        start_x = self.position[0]
        start_y = self.position[1]

        wanted = self._advance(destination, dt)

        travelled = math.hypot(
            self.position[0] - start_x, self.position[1] - start_y
        )
        self.is_moving = travelled > _MIN_TRAVEL

        if self.is_moving:
            # Reinicia o ciclo do walk ao começar a andar, para a animação não
            # pegar um frame aleatório no primeiro passo.
            if not was_moving:
                self.anim_time = 0.0
            self.anim_time += dt
        elif not wanted:
            # Sem alvo: nada de contorno pendente.
            self._slide_hold = 0
            self._slide_sign = 0

        return drops

    def _advance(self, destination, dt):
        """Dá o passo deste frame e resolve a colisão com desvio lateral.

        Retorna True quando houve intenção de andar (mesmo que a colisão tenha
        absorvido o passo). É esse retorno que mantém o modo de contorno vivo.
        """
        dx = destination[0] - self.position[0]
        dy = destination[1] - self.position[1]
        distance = math.hypot(dx, dy)

        if distance <= balance.ROBOT_PICKUP_RADIUS * 0.5:
            # Já está em cima do alvo: evita tremer no lugar.
            self._slide_hold = 0
            self._slide_sign = 0
            return False

        step = min(self.speed() * dt, distance)
        if step <= 0:
            return False

        dir_x = dx / distance
        dir_y = dy / distance

        # 1) Passo em linha reta até o alvo.
        self.position[0] += dir_x * step
        self.position[1] += dir_y * step
        self._update_direction(dir_x, dir_y)

        # 2) Resolução com desvio obrigatório (nunca 90°).
        resolved, collided, sign = collision.resolve_slide(
            self.position,
            settings.ROBOT_COLLIDE_RADIUS,
            collision.robot_collision_shapes(),
            (dir_x, dir_y),
            step,
            destination=destination,
            lateral_sign=self._slide_sign,
        )
        self.position = resolved

        if collided:
            # Encostou: mantém o lado escolhido por alguns frames para o
            # contorno não ficar alternando de sentido.
            if sign:
                self._slide_sign = sign
            self._slide_hold = _SLIDE_HOLD_FRAMES
        elif self._slide_hold > 0:
            self._slide_hold -= 1
            if self._slide_hold <= 0:
                self._slide_sign = 0

        return True

    def _collect_near(self, drops, economy):
        """Coleta os drops dentro de ROBOT_PICKUP_RADIUS e devolve o resto."""
        bonus = self.fragment_bonus()
        remaining = []
        for drop in drops:
            distance = math.hypot(
                drop.position[0] - self.position[0],
                drop.position[1] - self.position[1],
            )
            if distance <= balance.ROBOT_PICKUP_RADIUS:
                economy.collect_drop(drop, fragment_multiplier=bonus)
            else:
                remaining.append(drop)
        return remaining

    def _nearest_drop(self, drops):
        """Drop mais próximo em todo o mapa, ou None.

        Não há raio de busca: o Robô enxerga o mapa inteiro.
        """
        best = None
        best_distance = None
        for drop in drops:
            dx = drop.position[0] - self.position[0]
            dy = drop.position[1] - self.position[1]
            distance = math.hypot(dx, dy)
            if best_distance is None or distance < best_distance:
                best = drop
                best_distance = distance
        return best

    # ------------------------------------------------------------------
    # Desenho — corpo
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha o corpo do Robô: sombra e sprite animado.

        NÃO desenha anel de status: a leitura de ativo/inativo fica no rótulo
        (draw_label) e no HUD.

        O RÓTULO também não é desenhado aqui. Ele sai em draw_label(), numa
        passada final do PlayingState, para nunca ficar escondido atrás de
        outro sprite.
        """
        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))

        self._draw_shadow(surface, center)

        image = self._current_frame_image()
        if image is not None:
            surface.blit(image, image.get_rect(center=center))
        else:
            # Placeholder até o sprite existir.
            rect = pygame.Rect(0, 0, *settings.PLACEHOLDER_ROBOT_SIZE)
            rect.center = center
            pygame.draw.rect(
                surface,
                settings.GRAY,
                rect,
                border_radius=settings.PLACEHOLDER_ROBOT_RADIUS,
            )

    # ------------------------------------------------------------------
    # Desenho — rótulo (passada final, por cima de tudo)
    # ------------------------------------------------------------------
    def draw_label(self, surface, camera, font):
        """Desenha o rótulo de estado do Robô acima dele.

        Chamado pelo PlayingState DEPOIS de todos os corpos, para o nome nunca
        ser coberto pela esfera, por inimigos ou por partículas.
        """
        if font is None:
            return

        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))
        self._draw_label(surface, font, center)

    def _draw_label(self, surface, font, center):
        """Rótulo com o estado do Robô acima dele (posição de tela)."""
        if not self.unlocked:
            text = "Robô inativo"
        elif self.is_max_level():
            text = f"Robô Nv {self.level} (máx) x{_format_bonus(self.fragment_bonus())}"
        else:
            text = f"Robô Nv {self.level} x{_format_bonus(self.fragment_bonus())}"

        img = font.render(text, True, settings.UI_TEXT)
        rect = img.get_rect(
            midbottom=(center[0], center[1] - settings.ROBOT_LABEL_OFFSET_Y)
        )
        background = rect.inflate(6, 4)
        pygame.draw.rect(surface, settings.UI_BUTTON_FILL, background, border_radius=4)
        pygame.draw.rect(
            surface,
            settings.UI_BUTTON_BORDER,
            background,
            width=settings.BUILD_PREVIEW_LINE_WIDTH,
            border_radius=4,
        )
        surface.blit(img, rect)

    def _draw_shadow(self, surface, center):
        """Sombra elíptica embaixo do Robô."""
        width = settings.ROBOT_SHADOW_RADIUS * 2
        height = max(1, width // 2)
        shadow = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.ellipse(
            shadow,
            (*settings.ROBOT_SHADOW_COLOR, settings.ROBOT_SHADOW_ALPHA),
            shadow.get_rect(),
        )
        surface.blit(shadow, shadow.get_rect(center=center))

    def draw_pickup_radius(self, surface, camera, show):
        """Desenha o alcance de coleta do Robô (só em depuração, F1)."""
        if not show or not self.unlocked:
            return
        pos = camera.apply(self.position)
        pygame.draw.circle(
            surface,
            settings.ROBOT_SEARCH_RADIUS_DEBUG_COLOR,
            (int(pos[0]), int(pos[1])),
            int(balance.ROBOT_PICKUP_RADIUS),
            settings.HITBOX_DEBUG_LINE_WIDTH,
        )


def _format_bonus(bonus):
    """Texto do bônus com vírgula decimal: '1', '1,25', '1,5'."""
    if bonus == int(bonus):
        return str(int(bonus))
    return f"{bonus:.2f}".rstrip("0").rstrip(".").replace(".", ",")