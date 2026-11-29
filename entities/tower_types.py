"""
entities/tower_types.py
Fábrica das torres do Espaço Inefável (T13).

Nesta tarefa os três tipos usam a MESMA classe Tower, diferenciada apenas pelos
stats de balance.TOWERS. Se algum tipo precisar de comportamento próprio no
futuro (ex.: o Totem aplicando lentidão), a subclasse entra aqui.

O Totem estabilizador NÃO causa dano hoje: balance.TOWERS não tem "cooldown"
para ele e damage = 0, então Tower.update retorna antes de atirar. A lentidão
(slow_percent = 0.40) será implementada quando o inimigo aceitar modificadores
de velocidade. TODO registrado, não implementar nesta tarefa.
"""

from config import balance
from entities.tower import Tower


# Tipos de torre existentes, na ordem em que aparecem no painel.
TOWER_KINDS = ("torreta_de_detritos", "besta_de_fenda", "totem_estabilizador")

# Nomes amigáveis para a interface (conteúdo, não balanceamento).
TOWER_NAMES = {
    "torreta_de_detritos": "Torreta de detritos",
    "besta_de_fenda": "Besta de fenda",
    "totem_estabilizador": "Totem estabilizador",
}


def create_tower(kind, cell, position):
    """Cria a torre do tipo informado. Retorna None se o tipo não existir."""
    if kind not in balance.TOWERS:
        return None
    return Tower(kind, cell, position)