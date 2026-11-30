"""
config/balance.py
Todos os números de balanceamento do Espaço Inefável (seção 3.5).
Regra de ouro: nenhum número de gameplay vive em outro lugar do código.

--------------------------------------------------------------------------
ECONOMIA INICIAL
--------------------------------------------------------------------------
STARTING_FRAGMENTS e STARTING_ESSENCES estão em 0, que é o padrão de jogo.
Para testar torres, buffs e armas sem grind, suba os dois (por exemplo
10000 e 100) e volte para 0 antes de fechar o balance.
--------------------------------------------------------------------------
"""

# ===========================================================================
# Ciclo de ambientes
# ===========================================================================
# O cenário troca de paleta a cada N ondas. Com ENVIRONMENT_COUNT = 3, o ciclo
# completo é de N x 3 ondas.
#
# HISTÓRICO: era 100, o que dava um ciclo de 300 ondas — na prática o cenário
# nunca mudava dentro de uma aula. Com 5, o ciclo completo é de 15 ondas:
# ambiente 0 nas ondas 1-5, ambiente 1 nas 6-10, ambiente 2 nas 11-15, e
# recomeça em 16.
#
# O QUE MUDA JUNTO: paleta, tiles, fundo e partículas. O layout do mapa é o
# mesmo (mapa de uma tela só, sem save nem scroll).
ENVIRONMENT_CHANGE_EVERY_WAVES = 5
ENVIRONMENT_COUNT = 3

# ===========================================================================
# Ondas
# ===========================================================================
WAVE_INTERVAL_SECONDS = 60.0
FIRST_WAVE_DELAY_SECONDS = 45.0
WAVE_BASE_ENEMY_COUNT = 4
WAVE_ENEMY_COUNT_PER_WAVE = 3
SPAWN_WINDOW_BASE_SECONDS = 25.0
SPAWN_WINDOW_PER_WAVE_SECONDS = 2.0
ENEMY_HP_SCALE_BASE = 1.15
SPHERE_DAMAGE_SCALE_PER_WAVE = 0.04
BOSS_EVERY_N_WAVES = 5
BOSS_SPHERE_DAMAGE_MULTIPLIER = 3.0


def enemy_count_for_wave(wave: int) -> int:
    """Quantidade de inimigos da onda N: 4 + 3*N."""
    return WAVE_BASE_ENEMY_COUNT + WAVE_ENEMY_COUNT_PER_WAVE * wave


def spawn_window_for_wave(wave: int) -> float:
    """Janela de spawn da onda N, em segundos: 25 + 2*N."""
    return SPAWN_WINDOW_BASE_SECONDS + SPAWN_WINDOW_PER_WAVE_SECONDS * wave


def enemy_hp_for_wave(wave: int) -> float:
    """Fator de escala de HP dos inimigos na onda N: 1.15^(N-1)."""
    return ENEMY_HP_SCALE_BASE ** (wave - 1)


def sphere_damage_scale_for_wave(wave: int) -> float:
    """Multiplicador LINEAR do dano à esfera na onda N: 1 + 0.04*(N-1)."""
    return 1.0 + SPHERE_DAMAGE_SCALE_PER_WAVE * (wave - 1)


def environment_index_for_wave(wave: int) -> int:
    """Índice do ambiente na onda N: ((N-1) // ENVIRONMENT_CHANGE_EVERY_WAVES) % 3.

    Com ENVIRONMENT_CHANGE_EVERY_WAVES = 5:
        ondas  1- 5 -> ambiente 0
        ondas  6-10 -> ambiente 1
        ondas 11-15 -> ambiente 2
        ondas 16-20 -> ambiente 0 (ciclo recomeça)
    """
    return ((wave - 1) // ENVIRONMENT_CHANGE_EVERY_WAVES) % ENVIRONMENT_COUNT


# ===========================================================================
# Inimigos (v3) — soldados de fenda e robo_vilao
# ===========================================================================
SOLDIER_BASE = {
    "hp": 30,        # TODO: provisório (PARTE 7)
    "damage": 5,     # TODO: provisório (PARTE 7)
    "speed": 60,     # TODO: provisório (PARTE 7)
    "fragments": 2,  # TODO: provisório (PARTE 7)
}

SOLDIER_VARIANT_MODIFIERS = {
    "a": {"hp_mult": 1.00, "damage_mult": 1.00, "speed_mult": 1.00, "fragment_bonus": 0},
    "b": {"hp_mult": 1.40, "damage_mult": 0.90, "speed_mult": 0.90, "fragment_bonus": 1},
    "c": {"hp_mult": 0.80, "damage_mult": 1.20, "speed_mult": 1.00, "fragment_bonus": 0},
}

SOLDIER_SPHERE_DAMAGE_PER_SECOND = {
    "a": 6.0,
    "b": 5.4,
    "c": 7.2,
}

SOLDIER_NATION_MODIFIERS = {
    "russo": {"hp_mult": 1.10},
    "ingles": {"speed_mult": 1.10},
    "alemao": {"damage_mult": 1.10},
    "frances": {},
    "italiano": {},
}

ENEMY_KINDS = {
    "soldado_russo_a": {
        "nation": "russo", "variant": "a", "ranged": False, "hunts_player": False,
    },
    "soldado_ingles_a": {
        "nation": "ingles", "variant": "a", "ranged": False, "hunts_player": False,
    },
    "soldado_frances_a": {
        "nation": "frances", "variant": "a", "ranged": False, "hunts_player": False,
    },
    "soldado_alemao_a": {
        "nation": "alemao", "variant": "a", "ranged": False, "hunts_player": True,
    },
    "soldado_italiano_c": {
        "nation": "italiano", "variant": "c", "ranged": True, "hunts_player": False,
    },
}

ROBO_VILAO = {
    "hp": 300,
    "damage": 20,
    "speed": 40,
    "fragments": 20,
    "essences": 2,
    "ranged": False,
    "hunts_player": False,
    "sphere_damage_per_second": 10.0,
}

# ===========================================================================
# Projéteis e disparo dos inimigos à distância (T9)
# ===========================================================================
ENEMY_PROJECTILE_SPEED = 160.0
ENEMY_PROJECTILE_LIFETIME_SECONDS = 2.5
ENEMY_PROJECTILE_RADIUS = 4
ENEMY_RANGED_SHOT_COOLDOWN_SECONDS = 1.5
ENEMY_RANGED_SHOT_RANGE = 200.0

# ===========================================================================
# Inimigos — movimento, contato e ataque (T7)
# ===========================================================================
ENEMY_ATTACK_COOLDOWN_SECONDS = 1.0
ENEMY_CONTACT_RADIUS = 16.0
ENEMY_SEPARATION_RADIUS = 24.0
ENEMY_SEPARATION_STRENGTH = 40.0
ENEMY_RANGED_STOP_DISTANCE = 160.0
ANIMATION_WALK_FRAME_SECONDS = 0.2

# ===========================================================================
# Hitboxes
# ===========================================================================
HITBOX_PLAYER_RADIUS = 8
HITBOX_ENEMY_RADIUS = 12
HITBOX_BOSS_RADIUS = 24

# ===========================================================================
# Personagens jogáveis
# ===========================================================================
PLAYER_BASE_HP = 100
PLAYER_BASE_SPEED = 200.0

PLAYER_CHARACTERS = {
    "caleb":  {"hp_mult": 1.00, "speed_mult": 1.00, "damage_mult": 1.00},
    "eva":    {"hp_mult": 1.00, "speed_mult": 1.05, "damage_mult": 1.00},
    "dr_pj":  {"hp_mult": 1.20, "speed_mult": 1.00, "damage_mult": 0.90},
    "irina":  {"hp_mult": 0.80, "speed_mult": 1.00, "damage_mult": 1.20},
    "sofia":  {"hp_mult": 1.00, "speed_mult": 1.10, "damage_mult": 1.00},
}

DASH_SPEED_MULTIPLIER = 3.0
DASH_DURATION_SECONDS = 0.15
DASH_COOLDOWN_SECONDS = 2.0
PLAYER_IFRAME_SECONDS = 1.0
PLAYER_RESPAWN_SECONDS = 5.0
PLAYER_RESPAWN_COST = 0
PLAYER_LIVES = 3

# ===========================================================================
# Economia / drops
# ===========================================================================
ESSENCE_DROP_CHANCE = 0.02
ESSENCE_DROP_MIN_WAVE = 10
DROP_DESPAWN_SECONDS = 30.0
DROP_MAGNET_RADIUS = 60.0
DROP_MAGNET_RADIUS_END_WAVE_MULTIPLIER = 2.0
DROP_MAGNET_SPEED = 240.0
DROP_PICKUP_RADIUS = 12.0
MAGNET_END_WAVE_WINDOW_SECONDS = 10.0

# ===========================================================================
# Armas (4 tiers — Bancada de Armas)
# ===========================================================================
WEAPONS = {
    "lamina_de_fragmento": {
        "damage": 30,
        "cooldown": 1.0,
        "range": 55,
        "cost_fragments": 0,
        "cost_essences": 0,
        "piercing": False,
    },
    "bastao_de_fenda": {
        "damage": 100,
        "cooldown": 1.5,
        "range": 80,
        "cost_fragments": 20,
        "cost_essences": 0,
        "piercing": False,
    },
    "disparador_temporal": {
        "damage": 50,
        "cooldown": 0.5,
        "range": 300,
        "cost_fragments": 50,
        "cost_essences": 0,
        "piercing": False,
    },
    "lanca_de_plasma": {
        "damage": 150,
        "cooldown": 0.3,
        "range": 500,
        "cost_fragments": 120,
        "cost_essences": 2,
        "piercing": True,
    },
}

WEAPON_SLOT_CHAINS = {
    "melee": ("lamina_de_fragmento", "bastao_de_fenda"),
    "ranged": ("disparador_temporal", "lanca_de_plasma"),
}

WEAPON_TIER_ORDER = WEAPON_SLOT_CHAINS["melee"] + WEAPON_SLOT_CHAINS["ranged"]
MELEE_ARC_DEGREES = 90.0
PLAYER_PROJECTILE_SPEED = 400.0
PLAYER_PROJECTILE_RADIUS = 4

# Upgrades do jogador na Bancada de Armas (T12).
# SEM TETO DE NÍVEL (decisão registrada na v4, Parte 7 item g): o jogador
# compra quantas vezes quiser. O limite é econômico, não técnico: o custo
# dobra a cada compra.
# Custo do nível n (começa em 0) = cost_base * cost_multiplier ** n.
# Com 20 e 2.0: 20, 40, 80, 160, 320, 640, 1280...
PLAYER_HP_UPGRADE = {
    "hp_per_level": 20,       # TODO: provisório (HP máximo por compra; soma ao HP atual)
    "cost_base": 20,          # TODO: provisório (custo da 1ª compra)
    "cost_multiplier": 2.0,   # TODO: provisório (dobra a cada compra)
}

PLAYER_SPEED_UPGRADE = {
    "speed_per_level": 0.05,  # TODO: provisório (+5% de velocidade por compra)
    "cost_base": 20,          # TODO: provisório (custo da 1ª compra)
    "cost_multiplier": 2.0,   # TODO: provisório (dobra a cada compra)
}


def player_upgrade_cost(config, level: int) -> int:
    """Custo em fragmentos do nível `level` de um upgrade do jogador.

    `level` é o número da compra, começando em 0 (a primeira compra).
    Sem teto: a função aceita qualquer nível.
    """
    return int(round(config["cost_base"] * config["cost_multiplier"] ** level))


# ===========================================================================
# Esfera (máquina do tempo)
# ===========================================================================
SPHERE_MAX_HP = 1000
SPHERE_REPAIR_COST_FRAGMENTS = 5
SPHERE_REPAIR_HP = 50
SPHERE_REGEN_PER_SECOND = 0
SPHERE_STAGE_COUNT = 4
SPHERE_STAGE_THRESHOLDS = (0.75, 0.50, 0.25)
STOP_RING_RADIUS = 96

# ===========================================================================
# Robô (auxiliar)
# ===========================================================================
# O Robô NÃO tem HP, não participa de combate e não é alvo de inimigos.
# É o coletor automático de drops, ativado na Bancada de Engenharia.
# Os upgrades do jogador vivem na Bancada de Armas.

# ===========================================================================
# Torres (3 tipos — Bancada de Engenharia)
# ===========================================================================
TOWER_REMOVAL_REFUND = 0.50

TOWERS = {
    "torreta_de_detritos": {
        "cost_fragments": 60,
        "cost_essences": 0,
        "hp": 120,
        "damage": 100,
        "cooldown": 0.8,
        "range": 160,
    },
    "besta_de_fenda": {
        "cost_fragments": 120,
        "cost_essences": 1,
        "hp": 15000,
        "damage": 5000,
        "cooldown": 0.03,
        "range": 240,
    },
    "totem_estabilizador": {
        "cost_fragments": 80,
        "cost_essences": 0,
        "hp": 100,
        "damage": 0,
        "slow_percent": 0.40,
        "range": 130,
    },
}

TOWER_BUFF_PER_LEVEL = 0.20
TOWER_BUFF_BASE_COST = 50


def tower_buff_cost(level: int) -> int:
    """Custo em fragmentos do buff de nível `level` (1 = primeiro buff).

    Fórmula: TOWER_BUFF_BASE_COST * (1 + TOWER_BUFF_PER_LEVEL * (level - 1)).
    Resultado: 50, 60, 70, 80...
    """
    return int(round(TOWER_BUFF_BASE_COST * (1 + TOWER_BUFF_PER_LEVEL * (level - 1))))


# Projétil das torres (a Torreta e a Besta atiram; o Totem não).
TOWER_PROJECTILE_SPEED = 400.0
TOWER_PROJECTILE_RADIUS = 4

# Folga sobre o alcance efetivo: o projétil vive o tempo de percorrer o alcance
# da torre (com buff) multiplicado por este fator, para acertar na borda.
TOWER_PROJECTILE_RANGE_SLACK = 1.05

# Área proibida de construção: quadrados em células, centrados na célula de
# cada entidade (ver systems/build_system._cell_of).
BUILD_ZONE_SPHERE_CELLS = 5
BUILD_ZONE_ROBOT_CELLS = 3
BUILD_ZONE_BENCH_CELLS = 3

# Dano que um inimigo causa a uma torre por tick de ataque (T13b).
TOWER_DAMAGE_FROM_ENEMY_STATS = True
TOWER_DAMAGE_FLAT_PER_TICK = 5

# ===========================================================================
# Robô coletor (T6) — coleta automática de drops
# ===========================================================================
# O Robô começa INATIVO e é ativado na Bancada de Engenharia.
ROBOT_UNLOCK_COST = 100                 # TODO: provisório (custo de ativação)
ROBOT_BASE_SPEED = 90.0                 # TODO: provisório (px/s, nível 0)
ROBOT_SPEED_PER_LEVEL = 20.0            # TODO: provisório (soma por nível)

# O Robô enxerga o MAPA INTEIRO: não existe raio de busca. Ele escolhe o drop
# mais próximo de qualquer distância.
# Alcance de coleta (o "ímã" dele): encostou, coletou.
ROBOT_PICKUP_RADIUS = 40.0              # TODO: provisório (era 20, dobrado)

# Melhorias: custo do nível n = base * growth ** (n-1).
ROBOT_UPGRADE_COST_BASE = 80            # TODO: provisório
ROBOT_UPGRADE_COST_GROWTH = 1.6         # TODO: provisório
ROBOT_MAX_LEVEL = 5                     # TODO: provisório

# Bônus de fragmentos por nível do Robô. Índice = nível.
# 0 = recém-ativado (sem bônus); 1 a 5 = níveis comprados.
ROBOT_FRAGMENT_BONUS_BY_LEVEL = (1.0, 1.25, 1.5, 1.75, 2.0, 3.0)


def robot_speed_for_level(level: int) -> float:
    """Velocidade do Robô no nível informado (0 = recém-ativado)."""
    return ROBOT_BASE_SPEED + ROBOT_SPEED_PER_LEVEL * level


def robot_upgrade_cost(level: int):
    """Custo em fragmentos da melhoria `level` (1 = primeira).

    Devolve None quando o nível já passou de ROBOT_MAX_LEVEL.
    """
    if level > ROBOT_MAX_LEVEL:
        return None
    return int(round(ROBOT_UPGRADE_COST_BASE * ROBOT_UPGRADE_COST_GROWTH ** (level - 1)))


def robot_fragment_bonus(level: int) -> float:
    """Multiplicador de fragmentos coletados pelo Robô no nível informado."""
    if level <= 0:
        return ROBOT_FRAGMENT_BONUS_BY_LEVEL[0]
    if level >= len(ROBOT_FRAGMENT_BONUS_BY_LEVEL):
        return ROBOT_FRAGMENT_BONUS_BY_LEVEL[-1]
    return ROBOT_FRAGMENT_BONUS_BY_LEVEL[level]

# ===========================================================================
# Ondas (T11): composição por onda
# ===========================================================================
WAVE_BASE_KINDS = ("soldado_russo_a", "soldado_ingles_a", "soldado_frances_a")

WAVE_UNLOCK_KINDS = (
    ("soldado_italiano_c", 8),
    ("soldado_alemao_a", 12),
)

BOSS_KIND = "robo_vilao"


def boss_hp_multiplier_for_appearance(appearance: int) -> float:
    """Multiplicador de HP do boss na sua n-ésima aparição: 1.15^(n-1)."""
    return ENEMY_HP_SCALE_BASE ** (appearance - 1)

# ===========================================================================
# Economia inicial
# ===========================================================================
# Padrão de jogo: começa sem recursos. Para testar, suba estes dois valores
# temporariamente e volte para 0 antes de fechar o balance.
STARTING_FRAGMENTS = 100000000000000000
STARTING_ESSENCES = 1000000000

# --- DESBLOQUEIO DE PERSONAGENS -----------------------------------------
# Onda MÍNIMA já alcançada para liberar cada personagem. A referência é o
# RECORDE salvo no save (best_wave), não a onda da run atual: o desbloqueio
# é permanente e não se perde ao morrer.
#
# Caleb fica em 1 (livre desde o primeiro save). A progressão 10/20/30/40 é
# a escada: cada personagem novo custa dez ondas a mais.
#
# AS CHAVES PRECISAM SER AS MESMAS DE PLAYER_CHARACTERS. É de lá que
# ui/menus.py monta a ordem dos cartões, e é por essas chaves que o
# unlock_system consulta esta tabela.
CHARACTER_UNLOCK_WAVES = {
    "caleb": 1,
    "eva": 10,
    "dr_pj": 20,
    "irina": 30,
    "sofia": 40,
}

# --- FIM DE JOGO: ONDA FINAL E CHEFE -----------------------------------
# A partida deixou de ser infinita. Ao limpar a onda FINAL_WAVE, o jogo para
# de contar ondas e convoca o chefe que encerra a história.
FINAL_WAVE = 50

# Tempo de silêncio exigido depois de a onda 50 esvaziar, antes de o chefe
# entrar. Existe por um motivo prático: o spawner pode estar entre dois
# lotes, e a lista de inimigos fica vazia por uma fração de segundo. Sem essa
# espera, o chefe apareceria no meio da onda 50, junto com os inimigos dela.
FINAL_BOSS_CLEAR_DELAY = 3.0

# Tipo do chefe. Use uma chave que exista em enemy_types.py. Apontar para
# BOSS_KIND reaproveita o Devorador de Tempos que já existe, e os
# multiplicadores abaixo transformam ele no chefe final. Se você tiver um
# inimigo exclusivo para o finale, troque a string.
FINAL_BOSS_KIND = BOSS_KIND
FINAL_BOSS_NAME = "Devorador Primordial"

FINAL_BOSS_HP_MULT = 6.0        # vida em relação ao boss normal
FINAL_BOSS_DAMAGE_MULT = 1.8    # dano em relação ao boss normal