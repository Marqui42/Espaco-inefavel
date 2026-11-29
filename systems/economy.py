"""
systems/economy.py
Economia do Espaço Inefável (T10): carteira de fragmentos e essências.

Guarda o saldo (gasto em bancadas e torres) e os totais coletados
(usados nas estatísticas do game over).

A coleta acontece por dois caminhos, ambos somando na MESMA carteira:
- o jogador, por contato direto (collect_drops);
- o Robô coletor, ao encostar no drop (collect_drop), com bônus de fragmentos
  por nível do Robô.
"""

import math

from config import balance
from entities.drop import KIND_ESSENCE


class Economy:
    """Saldo e totais coletados da run."""

    def __init__(self):
        # Saldo atual, disponível para gastar.
        self.fragments = balance.STARTING_FRAGMENTS
        self.essences = balance.STARTING_ESSENCES
        # Totais coletados na run, para as estatísticas.
        self.fragments_collected = 0
        self.essences_collected = 0

    def can_afford(self, cost_fragments, cost_essences=0):
        """True se o saldo cobre os dois custos."""
        return self.fragments >= cost_fragments and self.essences >= cost_essences

    def spend(self, cost_fragments, cost_essences=0):
        """
        Desconta os custos somente se o saldo cobrir ambos.
        Retorna True se gastou, False se não alterou nada.
        """
        if not self.can_afford(cost_fragments, cost_essences):
            return False
        self.fragments -= cost_fragments
        self.essences -= cost_essences
        return True

    def gain(self, fragments=0, essences=0):
        """Soma ao saldo e aos totais coletados."""
        self.fragments += fragments
        self.essences += essences
        self.fragments_collected += fragments
        self.essences_collected += essences

    def collect_drop(self, drop, fragment_multiplier=1.0):
        """Coleta um único drop.

        fragment_multiplier é o bônus do Robô coletor e vale SÓ para
        fragmentos: essências nunca são multiplicadas. O arredondamento é
        comercial (0.5 sobe), para o bônus nunca sumir em 1 fragmento.
        """
        if drop.kind == KIND_ESSENCE:
            self.gain(essences=drop.amount)
            return

        amount = drop.amount
        if fragment_multiplier != 1.0:
            amount = int(math.floor(amount * fragment_multiplier + 0.5))
        self.gain(fragments=amount)

    def collect_drops(self, drops, player_pos, player_active):
        """
        Coleta os drops a menos de DROP_PICKUP_RADIUS do jogador (se ativo).
        Devolve a lista de drops que não foram coletados.
        """
        if not player_active:
            return list(drops)

        remaining = []
        for drop in drops:
            distance = math.hypot(
                player_pos[0] - drop.position[0],
                player_pos[1] - drop.position[1],
            )
            if distance <= balance.DROP_PICKUP_RADIUS:
                self.collect_drop(drop)
            else:
                remaining.append(drop)
        return remaining