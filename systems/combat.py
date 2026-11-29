"""
systems/combat.py
Sistema de combate do Espaço Inefável.

Responsabilidades:
- mover os projéteis (dos inimigos e do jogador) e remover os expirados e os
  que saíram do mundo;
- colidir os tiros inimigos com o jogador e aplicar o dano (com i-frames);
- colidir os tiros do jogador com os inimigos, respeitando perfuração;
- executar o ataque do jogador (arco corpo a corpo ou tiro à distância), com
  cooldown próprio;
- manter os números de dano flutuantes.

Colisão usa somente hitboxes (balance.HITBOX_PLAYER_RADIUS e
Enemy.hitbox_radius()), nunca o raio do desenho.

Dano à esfera NÃO passa aqui: continua em Enemy.update -> result["sphere_damage"].
"""

import math

from config import balance
from config import settings
from entities.projectile import TARGET_GROUP_ENEMY, TARGET_GROUP_PLAYER
from entities.projectile import create_player_shot
from systems.upgrade_system import SLOT_MELEE, weapon_slot


class DamageNumber:
    """Número de dano que sobe e some ao longo do tempo."""

    def __init__(self, amount, position):
        self.text = str(round(amount))
        self.position = [float(position[0]), float(position[1])]
        self.color = settings.DAMAGE_NUMBER_COLOR
        self.lifetime_total = settings.DAMAGE_NUMBER_LIFETIME_SECONDS
        self.lifetime_left = settings.DAMAGE_NUMBER_LIFETIME_SECONDS

    def update(self, dt):
        """Sobe o número e reduz o tempo restante."""
        self.position[1] -= settings.DAMAGE_NUMBER_RISE_SPEED * dt
        self.lifetime_left = max(0.0, self.lifetime_left - dt)

    def is_expired(self):
        """True quando o número deve sumir."""
        return self.lifetime_left <= 0

    def snapshot(self):
        """Dados para o desenho. 'fade' vai de 1.0 (recém-criado) a 0.0 (sumindo)."""
        if self.lifetime_total <= 0:
            fade = 0.0
        else:
            fade = self.lifetime_left / self.lifetime_total
        return {
            "text": self.text,
            "position": (self.position[0], self.position[1]),
            "color": self.color,
            "fade": fade,
        }


class CombatSystem:
    """Projéteis, ataques do jogador e números de dano de uma run."""

    def __init__(self):
        self.projectiles = []
        self.damage_numbers = []
        # Cooldown do ataque do jogador (segundos restantes).
        self.player_attack_cooldown = 0.0

    # ------------------------------------------------------------------
    # Projéteis
    # ------------------------------------------------------------------
    def add_projectile(self, projectile):
        """Registra um projétil novo (inimigo ou do jogador)."""
        self.projectiles.append(projectile)

    def _update_projectiles(self, dt, player, enemies):
        """Move os projéteis, resolve colisões e remove os que terminaram."""
        for projectile in self.projectiles:
            projectile.update(dt)

            if projectile.is_expired() or projectile.is_outside_world():
                projectile.kill()
                continue

            if projectile.can_hit(TARGET_GROUP_PLAYER):
                if (
                    self._player_in_field(player)
                    and self._collides_with_player(projectile, player)
                ):
                    self._hit_player(projectile, player)
            elif projectile.can_hit(TARGET_GROUP_ENEMY):
                self._check_player_projectile(projectile, enemies)

        self.projectiles = [p for p in self.projectiles if p.is_alive()]

    def _player_in_field(self, player):
        """True quando o jogador está em campo e com vidas."""
        return not player.is_down and not player.is_out_of_lives()

    # ------------------------------------------------------------------
    # Colisão do tiro inimigo com o jogador
    # ------------------------------------------------------------------
    def _collides_with_player(self, projectile, player):
        """Colisão círculo x círculo entre o projétil e a hitbox do jogador."""
        dx = projectile.position[0] - player.position[0]
        dy = projectile.position[1] - player.position[1]
        reach = projectile.radius + balance.HITBOX_PLAYER_RADIUS
        return math.hypot(dx, dy) <= reach

    def _hit_player(self, projectile, player):
        """Aplica o dano e remove o projétil. Sob i-frames, o tiro é consumido sem dano."""
        applied = player.take_damage(projectile.damage)
        if applied:
            self.damage_numbers.append(
                DamageNumber(projectile.damage, player.position)
            )
        projectile.kill()

    # ------------------------------------------------------------------
    # Colisão do tiro do jogador com inimigos (T12)
    # ------------------------------------------------------------------
    def _check_player_projectile(self, projectile, enemies):
        """Acerta o primeiro inimigo vivo no caminho que ainda não foi atingido."""
        for enemy in enemies:
            if enemy.is_dead():
                continue
            if id(enemy) in projectile.hit_ids:
                continue
            dx = projectile.position[0] - enemy.position[0]
            dy = projectile.position[1] - enemy.position[1]
            reach = projectile.radius + enemy.hitbox_radius()
            if math.hypot(dx, dy) > reach:
                continue

            enemy.take_damage(projectile.damage)
            self.damage_numbers.append(DamageNumber(projectile.damage, enemy.position))
            projectile.mark_hit(enemy)
            if not projectile.piercing:
                projectile.kill()
                return
            # Perfurante: continua voando e pode atingir outros inimigos.

    # ------------------------------------------------------------------
    # Ataque do jogador (T12)
    # ------------------------------------------------------------------
    def try_player_attack(self, player, weapon_key, enemies):
        """
        Executa o ataque com a arma do slot ativo. Retorna True se atacou.
        - corpo a corpo ('melee'): arco centrado na mira, acerta todos os
          inimigos vivos dentro do alcance e do ângulo;
        - distância ('ranged'): cria um tiro na direção da mira.
        """
        if self.player_attack_cooldown > 0:
            return False
        if weapon_key is None:
            return False
        if player.is_down or player.is_out_of_lives():
            return False

        stats = balance.WEAPONS[weapon_key]
        damage = player.damage_for_weapon(stats["damage"])

        if weapon_slot(weapon_key) == SLOT_MELEE:
            self._melee_attack(player, stats["range"], damage, enemies)
        else:
            direction = player.aim_direction()
            shot = create_player_shot(
                player.position,
                direction,
                damage,
                stats["range"],
                stats["piercing"],
            )
            self.add_projectile(shot)

        self.player_attack_cooldown = stats["cooldown"]
        return True

    def _melee_attack(self, player, attack_range, damage, enemies):
        """Acerta os inimigos vivos dentro do arco de ataque corpo a corpo.

        Inimigo sobreposto à hitbox do jogador é sempre acertado, sem checar o
        ângulo: o ângulo do centro fica instável quando ele está muito perto.
        """
        aim_x, aim_y = player.aim_direction()
        half_arc = math.radians(balance.MELEE_ARC_DEGREES) / 2
        player_reach = balance.HITBOX_PLAYER_RADIUS

        for enemy in enemies:
            if enemy.is_dead():
                continue
            dx = enemy.position[0] - player.position[0]
            dy = enemy.position[1] - player.position[1]
            distance = math.hypot(dx, dy)
            enemy_reach = enemy.hitbox_radius()
            if distance > attack_range + enemy_reach:
                continue

            overlapping = distance <= player_reach + enemy_reach
            if not overlapping and distance > 0:
                cos_angle = (dx * aim_x + dy * aim_y) / distance
                cos_angle = max(-1.0, min(1.0, cos_angle))
                if math.acos(cos_angle) > half_arc:
                    continue

            enemy.take_damage(damage)
            self.damage_numbers.append(DamageNumber(damage, enemy.position))

    # ------------------------------------------------------------------
    # Números de dano
    # ------------------------------------------------------------------
    def _update_damage_numbers(self, dt):
        """Atualiza os números de dano e remove os que sumiram."""
        for number in self.damage_numbers:
            number.update(dt)
        self.damage_numbers = [
            n for n in self.damage_numbers if not n.is_expired()
        ]

    def get_damage_numbers(self):
        """Dados dos números de dano ativos, para o estado desenhar."""
        return [number.snapshot() for number in self.damage_numbers]

    # ------------------------------------------------------------------
    # Update e desenho
    # ------------------------------------------------------------------
    def update(self, dt, player, enemies=()):
        """Avança o cooldown do ataque, os projéteis e os números de dano."""
        if self.player_attack_cooldown > 0:
            self.player_attack_cooldown = max(0.0, self.player_attack_cooldown - dt)
        self._update_projectiles(dt, player, enemies)
        self._update_damage_numbers(dt)

    def draw_projectiles(self, surface, camera):
        """Desenha os projéteis ativos (placeholder circular), com a câmera."""
        for projectile in self.projectiles:
            projectile.draw(surface, camera)