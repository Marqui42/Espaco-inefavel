"""
entities/enemy.py
Inimigo genérico (classe base) do Espaço Inefável.

Comportamento: alvo padrão na esfera, steering em linha reta sem pathfinding,
separação leve entre inimigos, parada no anel de STOP_RING_RADIUS para atacar a
esfera e parada por contato para atacar o jogador ou as torres.

Contato com o jogador: usa a soma das hitboxes (jogador + inimigo), e não o
raio do desenho. A hitbox é separada do sprite (ver hitbox_radius).

Contato com torres (T13b): usa ENEMY_CONTACT_RADIUS + hitbox do inimigo. Cada
torre ao alcance recebe o dano do stats["damage"] do inimigo por tick completo
de ENEMY_ATTACK_COOLDOWN_SECONDS. O update devolve os pares (torre, dano); quem
aplica é o PlayingState, que também remove as torres destruídas.

Comportamento por flags (T8), lidas dos stats:
- "ranged": para a ENEMY_RANGED_STOP_DISTANCE da esfera em vez do anel;
- "hunts_player": persegue o jogador enquanto ele está ativo e ignora a esfera
  no caminho; quando o jogador está caído, volta a mirar a esfera.

Disparo à distância (T9): um inimigo "ranged" dispara contra a posição atual do
jogador quando ele está dentro de ENEMY_RANGED_SHOT_RANGE, com a cadência de
ENEMY_RANGED_SHOT_COOLDOWN_SECONDS. O projétil NÃO é criado aqui: o update
devolve as posições-alvo em "shots" e o PlayingState cria os projéteis.

Animação (T8b): cada inimigo tem um EnemyAnimator ligado ao seu "kind". Sem
"kind", ou quando o frame não existe, o desenho cai no placeholder circular.

Regra importante: esta classe NÃO aplica dano. O update devolve um dicionário
com o dano do frame (esfera, jogador e torres) e as posições de disparo; quem
aplica é o PlayingState.

Não existe nenhuma referência ao Robô aqui: os inimigos o ignoram por completo.
"""

import math

import pygame

from config import settings
from config import balance
from utils.animation import EnemyAnimator
from utils.health_bar import draw_health_bar


# Fator de achatamento vertical da sombra elíptica (altura = raio / fator).
# Aparência, não balanceamento.
_SHADOW_FLATTEN_FACTOR = 2

# Cache das superfícies de sombra: uma por tamanho, reaproveitada em todo frame.
_SHADOW_CACHE = {}


def _get_shadow_surface(width, height):
    """Cria (e cacheia) a superfície da sombra elíptica com alfa."""
    cache_key = (width, height)
    surface = _SHADOW_CACHE.get(cache_key)
    if surface is None:
        surface = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.ellipse(
            surface,
            (*settings.ENEMY_SHADOW_COLOR, settings.ENEMY_SHADOW_ALPHA),
            surface.get_rect(),
        )
        _SHADOW_CACHE[cache_key] = surface
    return surface


class Enemy:
    """Inimigo base controlado pelos stats de balance.ENEMY_TYPES."""

    def __init__(self, stats, position, hp_multiplier=1.0, kind=None):
        # stats: dicionário de balance.ENEMY_TYPES (hp, damage, speed,
        # fragments, essences, ranged, sphere_damage_per_second) ou o dicionário
        # equivalente montado para um soldado de fenda em enemy_types.py.
        self.stats = stats

        # Chave do tipo do inimigo ("soldado_alemao_a", "robo_vilao"...).
        # É o prefixo dos nomes dos frames; None desliga a animação.
        self.kind = kind

        # HP já com o multiplicador recebido. A escala por onda (1.15^(N-1))
        # NÃO é calculada aqui: quem monta a onda passa o valor final.
        self.max_hp = stats["hp"] * hp_multiplier
        self.hp = self.max_hp

        self.position = list(position)
        self.speed = stats["speed"]

        # Flags de comportamento (T8). Inimigos sem a chave caem no
        # comportamento padrão: andar até a esfera.
        self.ranged = stats.get("ranged", False)
        self.hunts_player = stats.get("hunts_player", False)

        # Distância em que o inimigo para para atacar a esfera. O Cuspidor
        # (ranged) para antes de chegar ao anel; as demais param no anel de
        # STOP_RING_RADIUS.
        if self.ranged:
            self.stop_distance = balance.ENEMY_RANGED_STOP_DISTANCE
        else:
            self.stop_distance = balance.STOP_RING_RADIUS

        # Animador do sprite (T8b). Sem kind, o inimigo desenha o placeholder.
        if kind:
            self.animator = EnemyAnimator(kind)
        else:
            self.animator = None

        # Efeito de surgimento: o Spawner liga este timer logo após criar o
        # inimigo. Enquanto for maior que 0, ele não se move nem ataca.
        self.spawn_timer = 0.0

        # Acumulador do cooldown enquanto o inimigo está parado atacando.
        self.attack_timer = 0.0

        # Cadência do disparo à distância (T9). Zero = pronto para atirar.
        self.shot_timer = 0.0

    # ------------------------------------------------------------------
    # Hitbox
    # ------------------------------------------------------------------
    def hitbox_radius(self):
        """Raio da hitbox de colisão, separado do desenho."""
        if self.kind == balance.BOSS_KIND:
            return balance.HITBOX_BOSS_RADIUS
        return balance.HITBOX_ENEMY_RADIUS

    # ------------------------------------------------------------------
    # Update: movimento, parada, emissão de dano e disparos
    # ------------------------------------------------------------------
    def update(
        self,
        dt,
        sphere_pos,
        player_pos,
        others=(),
        towers=(),
        player_active=True,
    ):
        """Atualiza o inimigo e devolve o dano e os disparos emitidos neste frame.

        player_active: False quando o jogador está ausente (reaparecendo). Nesse
        caso o Caçador deixa de persegui-lo, volta a mirar a esfera e o
        Cuspidor não dispara.

        Retorno: {
            "sphere_damage": float,
            "player_damage": float,
            "tower_damage": list de tuplas (tower, dano) a aplicar,
            "shots": list de posições-alvo (x, y) disparadas neste frame,
        }
        """
        result = {
            "sphere_damage": 0.0,
            "player_damage": 0.0,
            "tower_damage": [],
            "shots": [],
        }

        # Durante o surgimento não se move nem ataca: fica em idle.
        if self.spawn_timer > 0:
            self.spawn_timer = max(0.0, self.spawn_timer - dt)
            self._update_animation(dt, False, 0.0, 0.0)
            return result

        # Inimigo morto (ainda no frame em que será removido) não age.
        if self.is_dead():
            return result

        # A cadência do disparo corre com o tempo, parado ou andando.
        self.shot_timer = max(0.0, self.shot_timer - dt)

        # Posição no início do frame: o delta real alimenta a animação.
        start_x = self.position[0]
        start_y = self.position[1]

        # O Caçador só persegue o jogador enquanto ele está ativo.
        hunting = self.hunts_player and player_active
        target_pos = player_pos if hunting else sphere_pos

        dist_sphere = self._distance_to(sphere_pos)
        touching_player = self._touching_player(player_pos)
        touching_tower_list = self._touching_towers(towers)
        touching_tower = bool(touching_tower_list)

        # Perseguindo o jogador, o anel da esfera é ignorado: o Caçador não
        # causa dano à esfera enquanto caça.
        at_stop = (not hunting) and dist_sphere <= self.stop_distance

        moving = False
        if touching_player or touching_tower or at_stop:
            # Parado: acumula o cooldown e emite um ataque por tick completo.
            self.attack_timer += dt
            while self.attack_timer >= balance.ENEMY_ATTACK_COOLDOWN_SECONDS:
                self.attack_timer -= balance.ENEMY_ATTACK_COOLDOWN_SECONDS

                if touching_player:
                    # Ataque ao personagem: dano cheio do stats.
                    result["player_damage"] += self.stats["damage"]
                elif at_stop and not touching_tower:
                    # Ataque à esfera: dano por segundo x duração do tick,
                    # que resulta exatamente no dano por segundo.
                    result["sphere_damage"] += (
                        self.stats["sphere_damage_per_second"]
                        * balance.ENEMY_ATTACK_COOLDOWN_SECONDS
                    )
                elif touching_tower:
                    # Ataque às torres ao alcance (T13b): cada torre recebe o
                    # dano do tick. O PlayingState aplica e remove as mortas.
                    for tower in touching_tower_list:
                        result["tower_damage"].append((tower, self._tower_damage()))
        else:
            # Voltou a andar: zera o acumulador do cooldown.
            self.attack_timer = 0.0
            self._move_towards(target_pos, dt)
            moving = True

        # Disparo à distância: vale andando ou parado, desde que o jogador
        # esteja ativo e dentro do alcance.
        if self._can_shoot(player_pos, player_active):
            result["shots"].append((player_pos[0], player_pos[1]))
            self.shot_timer = balance.ENEMY_RANGED_SHOT_COOLDOWN_SECONDS

        # Separação leve: vale andando ou parado, para não empilhar no anel.
        self._apply_separation(dt, others)

        # Animação com o deslocamento real do frame (zero quando parado).
        if moving:
            self._update_animation(
                dt,
                True,
                self.position[0] - start_x,
                self.position[1] - start_y,
            )
        else:
            self._update_animation(dt, False, 0.0, 0.0)

        return result

    def _tower_damage(self):
        """Dano de um tick deste inimigo contra uma torre (T13b)."""
        if balance.TOWER_DAMAGE_FROM_ENEMY_STATS:
            return self.stats["damage"]
        return balance.TOWER_DAMAGE_FLAT_PER_TICK

    def _touching_player(self, player_pos):
        """True quando as hitboxes do jogador e do inimigo se tocam."""
        reach = balance.HITBOX_PLAYER_RADIUS + self.hitbox_radius()
        return self._distance_to(player_pos) <= reach

    def _can_shoot(self, player_pos, player_active):
        """True se este inimigo deve disparar contra o jogador neste frame."""
        if not self.ranged:
            return False
        if not player_active:
            return False
        if self.shot_timer > 0:
            return False
        return self._distance_to(player_pos) <= balance.ENEMY_RANGED_SHOT_RANGE

    def _update_animation(self, dt, moving, dx, dy):
        """Repassa o estado de movimento do frame ao animador, se houver."""
        if self.animator is not None:
            self.animator.update(dt, moving, dx, dy)

    def _move_towards(self, target_pos, dt):
        """Anda em linha reta até o alvo na velocidade dos stats."""
        dx = target_pos[0] - self.position[0]
        dy = target_pos[1] - self.position[1]
        length = math.hypot(dx, dy)
        if length <= 0:
            # Já está sobre o alvo: não normalizar vetor zero.
            return
        self.position[0] += (dx / length) * self.speed * dt
        self.position[1] += (dy / length) * self.speed * dt

    def _apply_separation(self, dt, others):
        """Empurra para longe dos inimigos vizinhos mais próximos que o raio."""
        weight = balance.ENEMY_SEPARATION_STRENGTH * dt
        for other in others:
            if other is self:
                continue
            dx = self.position[0] - other.position[0]
            dy = self.position[1] - other.position[1]
            length = math.hypot(dx, dy)
            if length <= 0:
                # Posições idênticas (dois inimigos na mesma fenda):
                # desempata numa direção fixa para não dividir por zero.
                dx, dy, length = 1.0, 0.0, 1.0
            if length >= balance.ENEMY_SEPARATION_RADIUS:
                continue
            self.position[0] += (dx / length) * weight
            self.position[1] += (dy / length) * weight

    def _touching_towers(self, towers):
        """Lista das torres vivas dentro da área de contato neste frame (T13b)."""
        contact_radius = balance.ENEMY_CONTACT_RADIUS + self.hitbox_radius()
        touching = []
        for tower in towers:
            if tower is None or not tower.alive:
                continue
            if self._distance_to(tower.position) <= contact_radius:
                touching.append(tower)
        return touching

    def _distance_to(self, point):
        """Distância em pixels do inimigo até um ponto (x, y)."""
        return math.hypot(
            point[0] - self.position[0],
            point[1] - self.position[1],
        )

    # ------------------------------------------------------------------
    # Dano, morte e recompensa
    # ------------------------------------------------------------------
    def take_damage(self, amount):
        """Reduz o HP (mínimo 0). Retorna True se aplicou."""
        if self.is_dead():
            return False
        self.hp = max(0, self.hp - amount)
        return True

    def is_dead(self):
        """True quando o HP chega a 0."""
        return self.hp <= 0

    def reward(self):
        """Recompensa da morte. O drop real (entidade visual) é do T10."""
        return {
            "fragments": self.stats["fragments"],
            "essences": self.stats["essences"],
        }

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha a sombra e o sprite do inimigo (ou o placeholder)."""
        if self.is_dead():
            return

        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))

        # A sombra vem sempre antes do sprite — inclusive no placeholder.
        self._draw_shadow(surface, center)
        # Barra de vida (T13c). O boss usa barra mais larga e cor própria.
        if self.kind == balance.BOSS_KIND:
            draw_health_bar(
                surface,
                camera,
                self.position,
                self.hp,
                self.max_hp,
                offset_y=settings.HEALTH_BAR_BOSS_OFFSET_Y,
                width=int(settings.HEALTH_BAR_WIDTH * settings.HEALTH_BAR_BOSS_SCALE),
                color=settings.HEALTH_BAR_BOSS_COLOR,
            )
        else:
            draw_health_bar(surface, camera, self.position, self.hp, self.max_hp)

        frame = self.animator.current_frame() if self.animator is not None else None
        if frame is not None:
            surface.blit(frame, frame.get_rect(center=center))
            return

        # Placeholder circular provisório (sprite ausente).
        # TODO: remover quando todos os inimigos tiverem sprites.
        radius = settings.PLACEHOLDER_ENEMY_RADIUS
        if self.spawn_timer > 0 and settings.SPAWN_EFFECT_SECONDS > 0:
            # Cresce do centro até o raio final ao longo do efeito de surgimento.
            progress = 1.0 - (self.spawn_timer / settings.SPAWN_EFFECT_SECONDS)
            radius = max(1, int(settings.PLACEHOLDER_ENEMY_RADIUS * progress))

        pygame.draw.circle(
            surface,
            settings.PLACEHOLDER_ENEMY_COLOR,
            center,
            radius,
        )

    def _draw_shadow(self, surface, center):
        """Desenha a sombra elíptica embaixo do inimigo."""
        width = settings.ENEMY_SHADOW_RADIUS * 2
        height = max(1, width // _SHADOW_FLATTEN_FACTOR)
        shadow = _get_shadow_surface(width, height)
        surface.blit(shadow, shadow.get_rect(center=center))