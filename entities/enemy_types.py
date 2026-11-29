"""
entities/enemy_types.py
Fábrica dos inimigos do Espaço Inefável (T8, nomes da v3).

Todo inimigo de fenda é um soldado (nação x variante). Os stats vêm da fórmula
da v3 (base x variante x nação), e as flags de comportamento (ranged,
hunts_player) vêm SEMPRE da entrada de balance.ENEMY_KINDS.

O robo_vilao (boss) tem stats próprios em balance.ROBO_VILAO.

A chave do tipo é repassada ao Enemy como "kind" (prefixo dos frames de
animação e chave das cores de placeholder).
"""

from config import balance
from entities.enemy import Enemy


# Chave do boss, definida em balance.ROBO_VILAO.
ROBO_VILAO_KEY = "robo_vilao"

# Prefixo das chaves de soldado: "soldado_<nacao>_<variante>".
_SOLDIER_PREFIX = "soldado"
_SOLDIER_KEY_PARTS = 3

# Casas decimais só para limpar o ruído de ponto flutuante. Não é balanceamento.
_ROUND_DIGITS = 6

# Modificador neutro quando a nação não define aquele campo.
_NEUTRAL_MODIFIER = 1


def _clean(value):
    """Arredonda o resultado de uma multiplicação de modificadores."""
    return round(value, _ROUND_DIGITS)


def _parse_soldier_key(key):
    """Divide "soldado_<nacao>_<variante>" em (nacao, variante) ou None."""
    parts = key.split("_")
    if len(parts) != _SOLDIER_KEY_PARTS or parts[0] != _SOLDIER_PREFIX:
        return None
    return parts[1], parts[2]


def build_soldier_stats(nation, variant):
    """Monta os stats de um soldado de fenda pela fórmula da v3.

    TODO: provisório — SOLDIER_BASE e os modificadores são provisórios (PARTE 7).
    """
    if nation not in balance.SOLDIER_NATION_MODIFIERS:
        raise ValueError(f"Nação de soldado desconhecida: {nation}")
    if variant not in balance.SOLDIER_VARIANT_MODIFIERS:
        raise ValueError(f"Variante de soldado desconhecida: {variant}")
    if variant not in balance.SOLDIER_SPHERE_DAMAGE_PER_SECOND:
        raise ValueError(
            f"Soldado sem dano à esfera definido para a variante: {variant}"
        )

    variant_mods = balance.SOLDIER_VARIANT_MODIFIERS[variant]
    nation_mods = balance.SOLDIER_NATION_MODIFIERS[nation]

    nation_hp_mult = nation_mods.get("hp_mult", _NEUTRAL_MODIFIER)
    nation_damage_mult = nation_mods.get("damage_mult", _NEUTRAL_MODIFIER)
    nation_speed_mult = nation_mods.get("speed_mult", _NEUTRAL_MODIFIER)

    return {
        "hp": _clean(
            balance.SOLDIER_BASE["hp"] * variant_mods["hp_mult"] * nation_hp_mult
        ),
        # Dano ao personagem: leva o modificador da variante e o da nação.
        "damage": _clean(
            balance.SOLDIER_BASE["damage"]
            * variant_mods["damage_mult"]
            * nation_damage_mult
        ),
        "speed": _clean(
            balance.SOLDIER_BASE["speed"]
            * variant_mods["speed_mult"]
            * nation_speed_mult
        ),
        "fragments": (
            balance.SOLDIER_BASE["fragments"] + variant_mods["fragment_bonus"]
        ),
        "essences": 0,
        "ranged": False,
        "hunts_player": False,
        # Dano à esfera: tabela da variante x modificador de DANO da nação.
        # O damage_mult da variante NÃO entra aqui.
        "sphere_damage_per_second": _clean(
            balance.SOLDIER_SPHERE_DAMAGE_PER_SECOND[variant] * nation_damage_mult
        ),
    }


def _kind_stats(key):
    """Stats completos do tipo (com flags de comportamento), ou None."""
    if key == ROBO_VILAO_KEY:
        # Cópia: a tabela de balanceamento não pode ser alterada pelo jogo.
        stats = dict(balance.ROBO_VILAO)
        stats.setdefault("ranged", False)
        stats.setdefault("hunts_player", False)
        return stats

    spec = balance.ENEMY_KINDS.get(key)
    if spec is not None:
        stats = build_soldier_stats(spec["nation"], spec["variant"])
        # As flags vêm da entrada de ENEMY_KINDS. Sem elas, o Caçador não
        # persegue e o Cuspidor para no anel em vez de 160 px.
        stats["ranged"] = spec["ranged"]
        stats["hunts_player"] = spec["hunts_player"]
        return stats

    # Soldado bem formado fora de ENEMY_KINDS: stats da fórmula, sem flags.
    parsed = _parse_soldier_key(key)
    if parsed is not None:
        return build_soldier_stats(*parsed)

    return None


def create_enemy(key, position, hp_multiplier=1.0):
    """Cria o inimigo da chave, já posicionado.

    Aceita as chaves de balance.ENEMY_KINDS, "robo_vilao" ou um soldado no
    formato "soldado_<nacao>_<variante>". Chave inválida lança ValueError.
    """
    stats = _kind_stats(key)
    if stats is None:
        raise ValueError(f"Inimigo desconhecido: {key}")
    return Enemy(stats, position, hp_multiplier=hp_multiplier, kind=key)