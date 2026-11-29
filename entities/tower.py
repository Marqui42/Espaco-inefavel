"""
entities/tower.py
Torre do Espaço Inefável (T13).

Uma torre ocupa uma célula da grade e atira no inimigo vivo mais próximo
dentro do alcance. Torreta de detritos e Besta de fenda causam dano; o Totem
estabilizador não (damage = 0) e portanto não atira.

Buffs: cada nível soma TOWER_BUFF_PER_LEVEL (+20%) ao dano E ao alcance, sem
teto. O buff é comprado na Bancada de Engenharia e pertence à torre, não ao tipo.

ALCANCE DO TIRO: o projétil vive exatamente o tempo de percorrer o alcance
efetivo da torre (com buff aplicado), multiplicado por
TOWER_PROJECTILE_RANGE_SLACK. Ou seja: se a torre enxerga 500 px, o tiro
alcança 500 px.

TOTEM: o Totem não causa dano; ele desacelera. O valor está em TOWERS
["totem_estabilizador"]["slow_percent"] e é exposto por slow_multiplier_at().
QUEM APLICA É O INIMIGO: enquanto entities/enemy.py não consultar esse método,
o Totem não produz efeito e o painel o marca como "em breve".

SPRITE: o arquivo é procurado em assets/sprites/towers/<tipo>_idle_0.png e
carregado UMA vez por execução (cache de módulo). Enquanto a arte não existir,
desenha-se um placeholder por tipo — cor e símbolo próprios, para dar para
distinguir as três construções no playtest.

A torre não aplica dano aos inimigos: ela cria um Projectile com
target_group = ENEMY e o CombatSystem resolve colisão e dano.

Dano recebido (T13b): o Enemy devolve pares (torre, dano) e o PlayingState chama
take_damage(). Ao chegar a 0 de HP, a torre vira alive = False e o BuildSystem a
remove no próximo update.
"""

import math

import pygame

from config import balance
from config import settings
from entities.projectile import Projectile, TARGET_GROUP_ENEMY
from utils import sprite_loader


# Cache de sprites por tipo: None marca "já procurei e não existe".
_SPRITE_CACHE = {}


def _get_sprite(kind):
    """Sprite da torre, carregado uma única vez por execução.

    Devolve None quando o arquivo não existe (ou o loader falha). A checagem
    com is_file() evita bater no loader a cada frame enquanto não há arte.
    """
    if kind in _SPRITE_CACHE:
        return _SPRITE_CACHE[kind]

    sprite = None
    relative = f"{kind}_idle_0.png"
    if (settings.SPRITES_TOWERS / relative).is_file():
        try:
            sprite = sprite_loader.load_sprite(
                f"towers/{relative}", settings.SPRITE_SCALE
            )
        except Exception:
            sprite = None

    _SPRITE_CACHE[kind] = sprite
    return sprite


class Tower:
    """Torre construída numa célula, com nível de buff próprio."""

    def __init__(self, kind, cell, position):
        self.kind = kind
        self.cell = cell
        self.position = [float(position[0]), float(position[1])]

        # Copia os stats do tipo: a torre não altera balance.TOWERS.
        self.stats = dict(balance.TOWERS[kind])

        self.max_hp = self.stats["hp"]
        self.hp = self.max_hp
        self.cooldown_left = 0.0
        self.alive = True

        # Nível de buff da torre (sem teto).
        self.buff_level = 0

    # ------------------------------------------------------------------
    # Buffs
    # ------------------------------------------------------------------
    def buff_multiplier(self):
        """Multiplicador de dano e alcance do nível de buff atual."""
        return 1.0 + balance.TOWER_BUFF_PER_LEVEL * self.buff_level

    def effective_damage(self):
        """Dano por tiro já com o buff aplicado."""
        return self.stats["damage"] * self.buff_multiplier()

    def effective_range(self):
        """Alcance já com o buff aplicado."""
        return self.stats["range"] * self.buff_multiplier()

    def apply_buff(self):
        """Sobe um nível de buff (sem teto). Retorna o novo nível."""
        self.buff_level += 1
        return self.buff_level

    def projectile_lifetime(self):
        """Tempo de vida do projétil para cobrir todo o alcance efetivo.

        Exemplos com TOWER_PROJECTILE_SPEED = 400 e folga 1.05:
        - alcance 160 -> 0.42 s;
        - alcance 240 -> 0.63 s;
        - alcance 500 -> 1.31 s;
        - alcance 720 (240 com 3 buffs) -> 1.89 s.
        """
        travel = self.effective_range() / balance.TOWER_PROJECTILE_SPEED
        return travel * balance.TOWER_PROJECTILE_RANGE_SLACK

    # ------------------------------------------------------------------
    # Lentidão (Totem)
    # ------------------------------------------------------------------
    def slow_multiplier_at(self, position):
        """Multiplicador de velocidade aplicado a quem está no alcance.

        Devolve 1.0 para torres que não desaceleram (as de dano) e para
        posições fora do raio. Devolve 1 - slow_percent dentro do raio.

        PENDENTE: o Enemy precisa multiplicar a velocidade por este valor no
        seu update (entities/enemy.py). Sem isso o Totem não tem efeito.
        """
        slow = self.stats.get("slow_percent", 0.0)
        if slow <= 0:
            return 1.0

        dx = position[0] - self.position[0]
        dy = position[1] - self.position[1]
        if math.hypot(dx, dy) > self.effective_range():
            return 1.0

        return max(0.0, 1.0 - slow)

    # ------------------------------------------------------------------
    # Update: alvo e disparo
    # ------------------------------------------------------------------
    def update(self, dt, enemies, combat, camera=None):
        """Reduz o cooldown, escolhe o alvo mais próximo e atira."""
        if not self.alive:
            return

        if self.cooldown_left > 0:
            self.cooldown_left = max(0.0, self.cooldown_left - dt)

        # Totem (damage = 0) não atira. A lentidão é lida pelo inimigo.
        if self.effective_damage() <= 0:
            return

        target = self._nearest_target(enemies)
        if target is None or self.cooldown_left > 0:
            return

        direction = (
            target.position[0] - self.position[0],
            target.position[1] - self.position[1],
        )
        projectile = Projectile(
            origin=self.position,
            direction=direction,
            damage=self.effective_damage(),
            speed=balance.TOWER_PROJECTILE_SPEED,
            lifetime=self.projectile_lifetime(),
            radius=balance.TOWER_PROJECTILE_RADIUS,
            target_group=TARGET_GROUP_ENEMY,
            color=settings.PROJECTILE_PLACEHOLDER_COLOR,
            piercing=False,
        )
        combat.add_projectile(projectile)
        self.cooldown_left = self.stats["cooldown"]

    def _nearest_target(self, enemies):
        """Inimigo vivo mais próximo cujo centro esteja no alcance efetivo."""
        reach = self.effective_range()
        best = None
        best_distance = None
        for enemy in enemies:
            if enemy.is_dead():
                continue
            dx = enemy.position[0] - self.position[0]
            dy = enemy.position[1] - self.position[1]
            distance = (dx * dx + dy * dy) ** 0.5
            if distance > reach + enemy.hitbox_radius():
                continue
            if best_distance is None or distance < best_distance:
                best = enemy
                best_distance = distance
        return best

    # ------------------------------------------------------------------
    # HP e colisão
    # ------------------------------------------------------------------
    def take_damage(self, amount):
        """Reduz o HP (mínimo 0). Retorna True se aplicou."""
        if not self.alive:
            return False
        self.hp = max(0, self.hp - amount)
        if self.hp <= 0:
            self.alive = False
        return True

    def is_dead(self):
        """True quando a torre foi destruída."""
        return not self.alive

    def hitbox_radius(self):
        """Raio de colisão da torre, separado do desenho."""
        return balance.HITBOX_ENEMY_RADIUS

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha o sprite da torre, ou o placeholder do tipo."""
        if not self.alive:
            return

        pos = camera.apply(self.position)
        center = (int(pos[0]), int(pos[1]))

        sprite = _get_sprite(self.kind)
        if sprite is not None and sprite.get_width() > 0:
            surface.blit(sprite, sprite.get_rect(center=center))
        else:
            self._draw_placeholder(surface, center)

        # Contorno de torre melhorada.
        # TODO: provisório (cor de depuração; definir cor própria de buff na arte)
        if self.buff_level > 0:
            rect = pygame.Rect(0, 0, settings.TILE_SIZE, settings.TILE_SIZE)
            rect.center = center
            pygame.draw.rect(
                surface,
                settings.HITBOX_DEBUG_COLOR,
                rect,
                width=settings.HITBOX_DEBUG_LINE_WIDTH,
            )

    def _draw_placeholder(self, surface, center):
        """Placeholder por tipo: cor própria, símbolo próprio e escurecimento
        conforme o HP restante (T13b)."""
        inset = settings.TOWER_PLACEHOLDER_INSET
        rect = pygame.Rect(0, 0, settings.TILE_SIZE - inset * 2, settings.TILE_SIZE - inset * 2)
        rect.center = center

        base = settings.TOWER_PLACEHOLDER_COLORS.get(
            self.kind, settings.PLACEHOLDER_COLOR
        )
        ratio = max(0.0, self.hp / self.max_hp)
        color = tuple(int(c * (0.4 + 0.6 * ratio)) for c in base)

        pygame.draw.rect(surface, color, rect, border_radius=3)

        # Símbolo do tipo, num tom mais claro da mesma cor.
        mark = tuple(min(255, int(c * 1.45)) for c in color)
        cx, cy = rect.center

        if self.kind == "torreta_de_detritos":
            pygame.draw.circle(surface, mark, (cx, cy), max(2, rect.width // 5))
        elif self.kind == "besta_de_fenda":
            half = max(3, rect.width // 4)
            pygame.draw.polygon(
                surface,
                mark,
                [(cx, cy - half), (cx - half, cy + half), (cx + half, cy + half)],
            )
        else:
            half = max(3, rect.width // 5)
            pygame.draw.polygon(
                surface,
                mark,
                [(cx, cy - half), (cx + half, cy), (cx, cy + half), (cx - half, cy)],
            )

    def draw_range(self, surface, camera):
        """Desenha o círculo do alcance efetivo (só em depuração)."""
        if not self.alive:
            return
        pos = camera.apply(self.position)
        pygame.draw.circle(
            surface,
            settings.HITBOX_DEBUG_COLOR,
            (int(pos[0]), int(pos[1])),
            int(self.effective_range()),
            settings.HITBOX_DEBUG_LINE_WIDTH,
        )