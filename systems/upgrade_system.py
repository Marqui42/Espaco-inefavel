"""
systems/upgrade_system.py
Armas e upgrades do jogador (T12).

Cada run tem um objeto Upgrades que guarda:
- as armas compradas (owned);
- os dois slots de equipamento: "melee" (corpo a corpo, ataque em arco) e
  "ranged" (tiro à distância). Ambos começam vazios;
- o slot ativo, trocado com a tecla Q;
- os níveis dos upgrades de HP máximo e de velocidade.

Cada cadeia de compra (balance.WEAPON_SLOT_CHAINS) exige o tier anterior da
mesma cadeia. Não há exigência entre cadeias.

UPGRADES DO JOGADOR SEM TETO (v4, Parte 7 item g): não existe nível máximo.
O custo dobra a cada compra, então o freio é o dinheiro, não uma constante.
A fórmula vive em balance.player_upgrade_cost() — aqui não há número mágico.
"""

from config import balance


SLOT_MELEE = "melee"
SLOT_RANGED = "ranged"
SLOTS = (SLOT_MELEE, SLOT_RANGED)

# Ordem das 6 linhas da Bancada de Armas: 4 armas, depois os 2 upgrades.
BENCH_WEAPON_KEYS = balance.WEAPON_TIER_ORDER
BENCH_UPGRADE_KINDS = ("hp", "speed")

# Nomes amigáveis das armas (conteúdo de interface, não balanceamento).
WEAPON_NAMES = {
    "lamina_de_fragmento": "Lâmina de fragmento",
    "bastao_de_fenda": "Bastão de fenda",
    "disparador_temporal": "Disparador temporal",
    "lanca_de_plasma": "Lança de plasma",
}

# Nomes amigáveis dos slots (usados no HUD).
SLOT_NAMES = {
    SLOT_MELEE: "corpo a corpo",
    SLOT_RANGED: "distância",
}

# Nomes dos upgrades (usados na Bancada de Armas).
UPGRADE_NAMES = {
    "hp": "+HP máximo",
    "speed": "+Velocidade",
}


def weapon_slot(weapon_key):
    """Slot da arma ('melee' ou 'ranged') pela cadeia em que ela está, ou None."""
    for slot, chain in balance.WEAPON_SLOT_CHAINS.items():
        if weapon_key in chain:
            return slot
    return None


def _chain_position(weapon_key):
    """Devolve (slot, índice na cadeia) da arma, ou (None, None) se não existir."""
    for slot, chain in balance.WEAPON_SLOT_CHAINS.items():
        if weapon_key in chain:
            return slot, chain.index(weapon_key)
    return None, None


def _previous_weapon(weapon_key):
    """Tier anterior da mesma cadeia, ou None se for o primeiro tier."""
    slot, index = _chain_position(weapon_key)
    if slot is None or index == 0:
        return None
    return balance.WEAPON_SLOT_CHAINS[slot][index - 1]


def _format_cost(cost_fragments, cost_essences):
    """Texto do custo, ex.: '60 fragmentos' ou '320 fragmentos + 2 essências'."""
    parts = []
    if cost_fragments > 0:
        parts.append(f"{cost_fragments} fragmentos")
    if cost_essences > 0:
        parts.append(f"{cost_essences} essências")
    return " + ".join(parts) if parts else "grátis"


class Upgrades:
    """Armas e upgrades de uma run. Crie uma instância por run."""

    def __init__(self):
        self.owned = set()
        self.slots = {SLOT_MELEE: None, SLOT_RANGED: None}
        self.active_slot = SLOT_MELEE
        self.hp_level = 0
        self.speed_level = 0

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def active_weapon_key(self):
        """Chave da arma do slot ativo, ou None se o slot estiver vazio."""
        return self.slots[self.active_slot]

    def toggle_active_slot(self):
        """Alterna o slot ativo entre corpo a corpo e distância."""
        if self.active_slot == SLOT_MELEE:
            self.active_slot = SLOT_RANGED
        else:
            self.active_slot = SLOT_MELEE

    # ------------------------------------------------------------------
    # Compra de armas
    # ------------------------------------------------------------------
    def try_buy_weapon(self, key, economy):
        """
        Tenta comprar uma arma. Retorna:
        'unknown', 'owned', 'locked', 'no_resources' ou 'ok'.
        Em 'ok', desconta o custo, equipa a arma no slot do seu tipo e ativa esse slot.
        """
        slot, index = _chain_position(key)
        if slot is None:
            return "unknown"
        if key in self.owned:
            return "owned"
        previous = _previous_weapon(key)
        if previous is not None and previous not in self.owned:
            return "locked"

        stats = balance.WEAPONS[key]
        cost_f = stats["cost_fragments"]
        cost_e = stats["cost_essences"]
        if not economy.can_afford(cost_f, cost_e):
            return "no_resources"

        economy.spend(cost_f, cost_e)
        self.owned.add(key)
        self.slots[slot] = key
        self.active_slot = slot
        return "ok"

    # ------------------------------------------------------------------
    # Compra de upgrades
    # ------------------------------------------------------------------
    def _upgrade_config(self, kind):
        """Configuração e nível atual do upgrade, ou (None, None) se desconhecido."""
        if kind == "hp":
            return balance.PLAYER_HP_UPGRADE, self.hp_level
        if kind == "speed":
            return balance.PLAYER_SPEED_UPGRADE, self.speed_level
        return None, None

    def upgrade_cost(self, kind):
        """Custo em fragmentos do próximo nível do upgrade, ou None se desconhecido.

        Sem teto: o custo existe para qualquer nível.
        """
        config, level = self._upgrade_config(kind)
        if config is None:
            return None
        return balance.player_upgrade_cost(config, level)

    def try_buy_upgrade(self, kind, economy, player):
        """
        Tenta comprar um nível de upgrade. Retorna:
        'unknown', 'no_resources' ou 'ok'.

        Não existe 'max_level': os upgrades do jogador não têm teto.
        """
        config, level = self._upgrade_config(kind)
        if config is None:
            return "unknown"

        cost = self.upgrade_cost(kind)
        if not economy.can_afford(cost):
            return "no_resources"

        economy.spend(cost)
        if kind == "hp":
            player.max_hp += config["hp_per_level"]
            player.hp += config["hp_per_level"]
            self.hp_level += 1
        else:
            player.speed *= 1 + config["speed_per_level"]
            self.speed_level += 1
        return "ok"

    # ------------------------------------------------------------------
    # Linhas da Bancada de Armas
    # ------------------------------------------------------------------
    def build_bench_rows(self, economy, player):
        """
        Uma linha por opção, na ordem 1..6 da bancada. Cada linha é um dict:
        label, cost, status, enabled.
        """
        rows = []
        for key in BENCH_WEAPON_KEYS:
            rows.append(self._weapon_row(key))
        for kind in BENCH_UPGRADE_KINDS:
            rows.append(self._upgrade_row(kind))
        return rows

    def _weapon_row(self, key):
        """Linha de uma arma: custo, status e se a linha está habilitada."""
        stats = balance.WEAPONS[key]
        label = WEAPON_NAMES[key]
        slot, _ = _chain_position(key)
        previous = _previous_weapon(key)

        if key in self.owned:
            if self.slots[slot] == key:
                status = "equipada"
            else:
                status = "comprada"
            cost = "—"
            enabled = True
        elif previous is not None and previous not in self.owned:
            status = f"bloqueada: requer {WEAPON_NAMES[previous]}"
            cost = _format_cost(stats["cost_fragments"], stats["cost_essences"])
            enabled = False
        else:
            status = "disponível"
            cost = _format_cost(stats["cost_fragments"], stats["cost_essences"])
            enabled = True

        return {"label": label, "cost": cost, "status": status, "enabled": enabled}

    def _upgrade_row(self, kind):
        """Linha de upgrade: nível atual e custo do PRÓXIMO nível.

        Sem teto, então a linha nunca fica "no máximo": sempre há um próximo
        nível e um preço a mostrar.
        """
        config, level = self._upgrade_config(kind)
        label = UPGRADE_NAMES[kind]

        return {
            "label": label,
            "cost": f"{self.upgrade_cost(kind)} fragmentos",
            "status": f"nível {level}",
            "enabled": True,
        }