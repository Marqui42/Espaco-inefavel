"""
systems/particles.py
Sistema de partículas do Espaço Inefável (T14).

Partículas são puramente visuais: não causam dano, não colidem e não
interferem em nenhum sistema de gameplay. Por isso os números de ajuste
vivem em config/settings.py, não em config/balance.py.

Uso:
    particulas = ParticleSystem()
    particulas.spawn_enemy_death(pos, cor)
    particulas.update(dt)
    particulas.draw(surface, camera)

O desenho usa um cache de superfícies circulares por (raio, cor, faixa de
alfa): desenhar com alfa por partícula seria criar uma superfície nova a cada
frame, o que pesa com centenas de partículas na tela.
"""

import math
import random

import pygame

from config import settings


# Cache das superfícies de partícula: chave (raio, cor, alfa quantizado).
_CIRCLE_CACHE = {}


def _get_circle(radius, color, alpha):
    """Devolve (e cacheia) um círculo com alfa do raio e cor informados."""
    step = settings.PARTICLE_ALPHA_STEP
    alpha_bucket = max(step, (alpha // step) * step)
    key = (radius, color, alpha_bucket)

    surface = _CIRCLE_CACHE.get(key)
    if surface is None:
        size = radius * 2
        surface = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(surface, (*color, alpha_bucket), (radius, radius), radius)
        _CIRCLE_CACHE[key] = surface
    return surface


class Particle:
    """Uma partícula radial: posição, velocidade, tempo de vida e cor."""

    __slots__ = ("position", "velocity", "age", "lifetime", "color", "radius", "gravity")

    def __init__(self, position, velocity, lifetime, color, radius, gravity=0.0):
        self.position = [float(position[0]), float(position[1])]
        self.velocity = [float(velocity[0]), float(velocity[1])]
        self.age = 0.0
        self.lifetime = max(0.01, float(lifetime))
        self.color = color
        self.radius = max(1, int(radius))
        self.gravity = gravity

    def update(self, dt):
        """Integra o movimento e envelhece a partícula."""
        self.age += dt
        self.position[0] += self.velocity[0] * dt
        self.position[1] += self.velocity[1] * dt
        self.velocity[1] += self.gravity * dt

    def is_alive(self):
        """True enquanto a partícula não passou do tempo de vida."""
        return self.age < self.lifetime

    def life_ratio(self):
        """Fração de vida restante, de 1.0 (nova) a 0.0 (morrendo)."""
        return max(0.0, 1.0 - self.age / self.lifetime)

    def current_radius(self):
        """Raio atual: encolhe com a vida restante."""
        return max(1, int(round(self.radius * self.life_ratio())))

    def current_alpha(self):
        """Alfa atual, de 255 (nova) a 0 (morrendo)."""
        return int(255 * self.life_ratio())


class ParticleSystem:
    """Conjunto de partículas vivas, com presets por evento."""

    def __init__(self):
        self.particles = []

    # ------------------------------------------------------------------
    # Criação
    # ------------------------------------------------------------------
    def spawn_burst(
        self,
        position,
        color,
        count,
        speed_range,
        lifetime_range,
        radius_range,
        gravity=None,
    ):
        """Cria `count` partículas radiais ao redor de `position`."""
        if count <= 0:
            return
        gravity_value = (
            settings.PARTICLE_DEFAULT_GRAVITY if gravity is None else gravity
        )

        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(speed_range[0], speed_range[1])
            velocity = (math.cos(angle) * speed, math.sin(angle) * speed)
            self.particles.append(
                Particle(
                    position=position,
                    velocity=velocity,
                    lifetime=random.uniform(lifetime_range[0], lifetime_range[1]),
                    color=color,
                    radius=random.randint(radius_range[0], radius_range[1]),
                    gravity=gravity_value,
                )
            )
        self._trim()

    def spawn_enemy_death(self, position, color):
        """Estouro de um inimigo morto, na cor do placeholder do tipo."""
        self.spawn_burst(
            position,
            color,
            settings.PARTICLE_DEATH_COUNT,
            settings.PARTICLE_DEATH_SPEED,
            settings.PARTICLE_DEATH_LIFETIME,
            settings.PARTICLE_DEATH_RADIUS,
        )

    def spawn_tower_death(self, position):
        """Detritos de uma torre destruída."""
        self.spawn_burst(
            position,
            settings.PARTICLE_TOWER_COLOR,
            settings.PARTICLE_TOWER_COUNT,
            settings.PARTICLE_TOWER_SPEED,
            settings.PARTICLE_TOWER_LIFETIME,
            settings.PARTICLE_TOWER_RADIUS,
        )

    def spawn_player_hit(self, position):
        """Faísca vermelha quando o jogador leva dano."""
        self.spawn_burst(
            position,
            settings.PARTICLE_PLAYER_HIT_COLOR,
            settings.PARTICLE_PLAYER_HIT_COUNT,
            settings.PARTICLE_PLAYER_HIT_SPEED,
            settings.PARTICLE_PLAYER_HIT_LIFETIME,
            settings.PARTICLE_PLAYER_HIT_RADIUS,
        )

    def spawn_spawn_dust(self, position, color=None):
        """Poeira do surgimento de um inimigo (sobe em vez de cair)."""
        self.spawn_burst(
            position,
            color if color is not None else settings.PARTICLE_SPAWN_COLOR,
            settings.PARTICLE_SPAWN_COUNT,
            settings.PARTICLE_SPAWN_SPEED,
            settings.PARTICLE_SPAWN_LIFETIME,
            settings.PARTICLE_SPAWN_RADIUS,
            gravity=settings.PARTICLE_SPAWN_GRAVITY,
        )

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def _trim(self):
        """Mantém no máximo PARTICLE_MAX partículas, descartando as antigas."""
        excess = len(self.particles) - settings.PARTICLE_MAX
        if excess > 0:
            del self.particles[:excess]

    def update(self, dt):
        """Atualiza e remove as partículas mortas."""
        if not self.particles:
            return
        for particle in self.particles:
            particle.update(dt)
        self.particles = [p for p in self.particles if p.is_alive()]

    def clear(self):
        """Descarta todas as partículas (usado no reset da run)."""
        self.particles.clear()

    def count(self):
        """Quantidade de partículas vivas (para depuração)."""
        return len(self.particles)

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, camera):
        """Desenha as partículas já convertidas para coordenadas de tela."""
        for particle in self.particles:
            pos = camera.apply(particle.position)
            radius = particle.current_radius()
            circle = _get_circle(radius, particle.color, particle.current_alpha())
            surface.blit(
                circle,
                (int(pos[0]) - radius, int(pos[1]) - radius),
            )