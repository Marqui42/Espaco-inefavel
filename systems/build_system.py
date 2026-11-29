"""
systems/build_system.py
Construção de torres do Espaço Inefável (T13).

Responsabilidades:
- modo de construção com preview na célula sob o mouse;
- validação da célula (limites, ocupação, zona proibida, recursos);
- gasto de fragmentos e essências na construção;
- remoção com reembolso de TOWER_REMOVAL_REFUND (arredondado PARA CIMA, para
  não perder a essência de uma Besta de fenda);
- modo de buff: o jogador escolhe a torre com um clique;
- compra de buffs por torre, sem teto de nível;
- atualização, desenho e rótulo (nome + nível) das torres.

Três modos exclusivos entre si: construir (build_mode), remover (remove_mode)
e buffar (buff_mode). Ligar um modo desliga os outros.

ZONAS PROIBIDAS
São quadrados de células centrados na célula da esfera, do Robô e da Bancada de
Engenharia. Cada quadrado é montado por _square_cells(), que aplica três
camadas de ajuste DENTRO da zona:

1. ROW SHIFT (settings.BUILD_ZONE_ROW_SHIFT)
   Desloca o quadrado inteiro em linhas. Positivo desce. Libera a faixa de cima
   e proíbe uma faixa nova embaixo ao mesmo tempo.

2. RELEASE (settings.BUILD_ZONE_*_RELEASE)
   Libera BORDAS inteiras do quadrado: "top", "bottom", "left", "right". As
   bordas são calculadas pela geometria do quadrado (primeira/última linha,
   primeira/última coluna), não pelo conjunto final — então funcionam igual
   mesmo quando o quadrado encosta na borda do mapa.

3. EXTRA_OPEN / EXTRA_BLOCK (settings.BUILD_ZONE_*_EXTRA_OPEN / _EXTRA_BLOCK)
   Libera ou proíbe CÉLULAS específicas, em coordenadas relativas à célula do
   objeto. É o ajuste fino para encaixar a zona na arte.

Depois vem uma quarta camada, aplicada FORA das zonas:

4. FORCE_OPEN (settings.BUILD_ZONE_FORCE_OPEN)
   Libera células no conjunto FINAL, depois da união das três zonas.

A camada 4 existe porque a união é o ponto onde o ajuste fino se perde: uma
célula liberada pela zona da esfera volta a ser proibida se também estiver
dentro do quadrado da bancada ou do Robô. Como as zonas são unidas e não
substituídas, EXTRA_OPEN nunca consegue abrir uma célula que outra zona cobre.
FORCE_OPEN resolve isso atuando por último.

Células fora da grade (col ou row negativos, ou além de GRID_COLS/GRID_ROWS)
são descartadas em todas as camadas.

DIAGNÓSTICO
describe_cell() informa, para uma célula, quais zonas a bloqueiam e se ela é
forçada aberta. É a forma de descobrir o culpado quando uma liberação "não
funciona", sem adivinhar tamanhos de quadrado.

MOUSE: todo consumo de mouse passa por viewport.mouse_position(), que devolve
coordenadas LÓGICAS. pygame.mouse.get_pos() NUNCA é usado aqui: com a janela
escalada, o valor cru do sistema desloca a construção em relação ao cursor.

O BuildSystem NÃO conhece o painel: isso fica no PlayingState.
"""

import math

import pygame

from config import balance
from config import settings
from entities.tower_types import TOWER_NAMES, create_tower
from utils import viewport


PREVIEW_OK = "ok"
PREVIEW_BLOCKED = "blocked"

# Nomes das zonas, na ordem em que são montadas. Servem de chave para o
# diagnóstico e para leitura do código.
ZONE_SPHERE = "esfera"
ZONE_ROBOT = "robo"
ZONE_BENCH = "bancada"


def _cell_of(position):
    """Célula (col, row) que contém a posição do mundo.

    Função de MÓDULO, não método: é usada no __init__ antes de a instância
    existir por completo e por isso não pode depender de self.
    """
    return (
        int(position[0] // settings.TILE_SIZE),
        int(position[1] // settings.TILE_SIZE),
    )


def _in_grid(cell):
    """True se a célula está dentro da grade do mundo."""
    col, row = cell
    return 0 <= col < settings.GRID_COLS and 0 <= row < settings.GRID_ROWS


def _offset_cells(anchor, offsets):
    """Células de uma lista de (dx, dy) relativa a anchor, já filtradas."""
    cells = set()
    for dx, dy in offsets:
        target = (anchor[0] + dx, anchor[1] + dy)
        if _in_grid(target):
            cells.add(target)
    return cells


def _square_cells(
    center_cell,
    size,
    row_shift=0,
    release=(),
    extra_open=(),
    extra_block=(),
):
    """Conjunto de células proibidas do quadrado `size` x `size`.

    center_cell = célula do OBJETO (esfera, Robô ou bancada). É a âncora de
                  todas as coordenadas deste método.
    size        = lado do quadrado, em células.
    row_shift   = deslocamento vertical do quadrado inteiro, em linhas.
    release     = bordas a liberar: "top", "bottom", "left", "right".
    extra_open  = células a LIBERAR, em (dx, dy) relativo a center_cell.
    extra_block = células a PROIBIR, em (dx, dy) relativo a center_cell.

    A ordem de aplicação segue a assinatura: o quadrado é montado, as bordas
    são removidas, e depois os ajustes célula a célula entram — extra_block por
    último, para poder sempre fechar uma célula que outra camada tenha aberto.

    Importante: extra_open só desfaz a proibição DESTA zona. A célula pode
    continuar bloqueada por outra zona, porque o BuildSystem une os conjuntos.
    """
    col, row = center_cell
    shifted_row = row + row_shift
    half = size // 2

    first_col = col - half
    first_row = shifted_row - half
    last_col = first_col + size - 1
    last_row = first_row + size - 1

    # --- Camadas 1 e 2: quadrado com as bordas pedidas removidas ----------
    cells = set()
    for c in range(first_col, last_col + 1):
        for r in range(first_row, last_row + 1):
            if "left" in release and c == first_col:
                continue
            if "right" in release and c == last_col:
                continue
            if "top" in release and r == first_row:
                continue
            if "bottom" in release and r == last_row:
                continue
            if not _in_grid((c, r)):
                continue
            cells.add((c, r))

    # --- Camada 3a: células liberadas uma a uma ---------------------------
    for dx, dy in extra_open:
        target = (col + dx, row + dy)
        if _in_grid(target):
            cells.discard(target)

    # --- Camada 3b: células proibidas uma a uma ---------------------------
    for dx, dy in extra_block:
        target = (col + dx, row + dy)
        if _in_grid(target):
            cells.add(target)

    return cells


class BuildSystem:
    """Torres da run, modos de construção/remoção/buff e preview."""

    def __init__(self):
        self.towers = []
        self.build_mode = False
        self.remove_mode = False
        self.buff_mode = False
        self.selected_kind = "torreta_de_detritos"
        self.preview_cell = None

        # Células-âncora de cada zona. Calculadas uma vez: as posições dos
        # objetos são fixas durante toda a run.
        self._anchors = {
            ZONE_SPHERE: _cell_of(settings.TIME_MACHINE_POS),
            ZONE_ROBOT: _cell_of(settings.ROBOT_POS),
            ZONE_BENCH: _cell_of(settings.BENCH_ENGINE_POS),
        }

        # Zonas proibidas: cada uma guardada separada, e a união em
        # _zone_cells. Guardar separado é o que permite o diagnóstico dizer
        # QUAL zona bloqueia uma célula, em vez de só "está bloqueada".
        shift = getattr(settings, "BUILD_ZONE_ROW_SHIFT", 0)

        self._zone_sets = {
            ZONE_SPHERE: _square_cells(
                self._anchors[ZONE_SPHERE],
                balance.BUILD_ZONE_SPHERE_CELLS,
                shift,
                getattr(settings, "BUILD_ZONE_SPHERE_RELEASE", ()),
                getattr(settings, "BUILD_ZONE_SPHERE_EXTRA_OPEN", ()),
                getattr(settings, "BUILD_ZONE_SPHERE_EXTRA_BLOCK", ()),
            ),
            ZONE_ROBOT: _square_cells(
                self._anchors[ZONE_ROBOT],
                balance.BUILD_ZONE_ROBOT_CELLS,
                shift,
                getattr(settings, "BUILD_ZONE_ROBOT_RELEASE", ()),
                getattr(settings, "BUILD_ZONE_ROBOT_EXTRA_OPEN", ()),
                getattr(settings, "BUILD_ZONE_ROBOT_EXTRA_BLOCK", ()),
            ),
            ZONE_BENCH: _square_cells(
                self._anchors[ZONE_BENCH],
                balance.BUILD_ZONE_BENCH_CELLS,
                shift,
                getattr(settings, "BUILD_ZONE_BENCH_RELEASE", ()),
                getattr(settings, "BUILD_ZONE_BENCH_EXTRA_OPEN", ()),
                getattr(settings, "BUILD_ZONE_BENCH_EXTRA_BLOCK", ()),
            ),
        }

        self._zone_cells = set()
        for zone_cells in self._zone_sets.values():
            self._zone_cells |= zone_cells

        # Camada 4: override aplicado DEPOIS da união. Coordenadas relativas à
        # célula da ESFERA, porque é a referência usada ao calibrar o mapa.
        self._force_open_cells = _offset_cells(
            self._anchors[ZONE_SPHERE],
            getattr(settings, "BUILD_ZONE_FORCE_OPEN", ()),
        )
        self._zone_cells -= self._force_open_cells

    # ------------------------------------------------------------------
    # Modos
    # ------------------------------------------------------------------
    def toggle_build_mode(self, kind):
        """Liga/desliga o modo construção para o tipo informado."""
        if kind not in balance.TOWERS:
            self.build_mode = False
            return False
        if self.build_mode and self.selected_kind == kind:
            self.build_mode = False
            self.preview_cell = None
            return False
        self.selected_kind = kind
        self.build_mode = True
        self.remove_mode = False
        self.buff_mode = False
        return True

    def set_remove_mode(self, enabled):
        """Liga/desliga o sub-modo de remoção (exclusivo com os outros)."""
        self.remove_mode = enabled
        if enabled:
            self.build_mode = False
            self.buff_mode = False
        self.preview_cell = None

    def set_buff_mode(self, enabled):
        """Liga/desliga o sub-modo de buff (exclusivo com os outros)."""
        self.buff_mode = enabled
        if enabled:
            self.build_mode = False
            self.remove_mode = False
        self.preview_cell = None

    def disable_modes(self):
        """Desliga construção, remoção e buff (usado pelo ESC)."""
        self.build_mode = False
        self.remove_mode = False
        self.buff_mode = False
        self.preview_cell = None

    def is_busy(self):
        """True se algum modo está ativo (construir, remover ou buffar)."""
        return self.build_mode or self.remove_mode or self.buff_mode

    # ------------------------------------------------------------------
    # Células
    # ------------------------------------------------------------------
    def cell_at_screen_pos(self, camera, screen_pos):
        """Célula da grade sob uma posição de TELA já em coordenadas lógicas.

        Devolve None quando o ponto cai fora do mundo.
        """
        world = camera.screen_to_world(screen_pos)
        cell = _cell_of(world)
        if not self._in_bounds(cell):
            return None
        return cell

    def cell_under_mouse(self, camera):
        """Célula da grade sob o cursor do mouse (coordenadas lógicas)."""
        return self.cell_at_screen_pos(camera, viewport.mouse_position())

    def _in_bounds(self, cell):
        """True se a célula está dentro da grade."""
        return _in_grid(cell)

    def tower_at(self, cell):
        """Torre viva na célula, ou None."""
        if cell is None:
            return None
        for tower in self.towers:
            if tower.alive and tower.cell == cell:
                return tower
        return None

    def is_prohibited_cell(self, cell):
        """True se a célula está numa zona proibida de construção."""
        return cell in self._zone_cells

    # ------------------------------------------------------------------
    # Diagnóstico
    # ------------------------------------------------------------------
    def zones_blocking(self, cell):
        """Lista das zonas que bloqueiam a célula, ignorando o force-open.

        Devolve uma lista de nomes (ZONE_SPHERE, ZONE_ROBOT, ZONE_BENCH). Lista
        vazia significa que nenhuma zona bloqueia.
        """
        return [
            zone
            for zone, zone_cells in self._zone_sets.items()
            if cell in zone_cells
        ]

    def describe_cell(self, cell):
        """Relato em texto do que acontece com uma célula.

        Use no terminal:
            py -c "from systems.build_system import BuildSystem; b=BuildSystem(); print(b.describe_cell((37, 22)))"

        É a forma direta de descobrir por que uma liberação não funcionou: se
        aparecer mais de uma zona na lista, a célula foi liberada em uma e
        readicionada pela outra — e o ajuste precisa ir para FORCE_OPEN.
        """
        if cell is None:
            return "célula inválida (None)"

        in_grid = _in_grid(cell)
        zones = self.zones_blocking(cell)
        forced = cell in self._force_open_cells
        blocked = cell in self._zone_cells

        lines = [
            f"célula {cell}",
            f"  na grade: {'sim' if in_grid else 'NÃO'}",
            f"  zonas que a contêm: {', '.join(zones) if zones else 'nenhuma'}",
            f"  force-open: {'sim' if forced else 'não'}",
            f"  bloqueada no fim: {'SIM' if blocked else 'não'}",
        ]

        if not in_grid:
            lines.append("  => construção impossível: fora do mapa")
        elif not blocked:
            lines.append("  => construção permitida")
        elif forced:
            lines.append("  => inconsistência: force-open ativo mas ainda bloqueada")
        elif len(zones) > 1:
            lines.append(
                "  => bloqueada por MAIS DE UMA zona. Liberar numa só não basta:"
                " use BUILD_ZONE_FORCE_OPEN."
            )
        else:
            lines.append(
                f"  => bloqueada apenas por {zones[0]}. Ajuste RELEASE ou"
                " EXTRA_OPEN dessa zona."
            )
        return "\n".join(lines)

    def zone_sizes(self):
        """Tamanhos configurados dos três quadrados, para conferência."""
        return {
            ZONE_SPHERE: balance.BUILD_ZONE_SPHERE_CELLS,
            ZONE_ROBOT: balance.BUILD_ZONE_ROBOT_CELLS,
            ZONE_BENCH: balance.BUILD_ZONE_BENCH_CELLS,
        }

    # ------------------------------------------------------------------
    # Validação
    # ------------------------------------------------------------------
    def build_block_reason(self, cell, kind, economy):
        """Motivo do bloqueio: 'ok', 'out_of_bounds', 'occupied', 'zone', 'no_resources'."""
        if cell is None or not self._in_bounds(cell):
            return "out_of_bounds"
        if kind not in balance.TOWERS:
            return "zone"
        if self.tower_at(cell) is not None:
            return "occupied"
        if self.is_prohibited_cell(cell):
            return "zone"
        stats = balance.TOWERS[kind]
        if not economy.can_afford(stats["cost_fragments"], stats["cost_essences"]):
            return "no_resources"
        return "ok"

    def can_build(self, cell, kind, economy):
        """True se a célula aceita a construção agora."""
        return self.build_block_reason(cell, kind, economy) == "ok"

    # ------------------------------------------------------------------
    # Construir / remover / buffar
    # ------------------------------------------------------------------
    def try_build(self, cell, kind, economy):
        """Constrói a torre. Retorna o motivo ('ok' quando construiu)."""
        reason = self.build_block_reason(cell, kind, economy)
        if reason != "ok":
            return reason
        stats = balance.TOWERS[kind]
        economy.spend(stats["cost_fragments"], stats["cost_essences"])
        position = (
            (cell[0] + 0.5) * settings.TILE_SIZE,
            (cell[1] + 0.5) * settings.TILE_SIZE,
        )
        tower = create_tower(kind, cell, position)
        if tower is None:
            # Tipo inválido: devolve o custo para não perder recursos.
            economy.gain(stats["cost_fragments"], stats["cost_essences"])
            return "zone"
        self.towers.append(tower)
        return "ok"

    def remove_at(self, cell, economy):
        """Remove a torre da célula devolvendo 50% do custo de CONSTRUÇÃO."""
        tower = self.tower_at(cell)
        if tower is None:
            return "empty"
        stats = balance.TOWERS[tower.kind]
        # Arredonda PARA CIMA: uma Besta de fenda devolve 1 essência, não 0.
        refund_f = int(math.ceil(stats["cost_fragments"] * balance.TOWER_REMOVAL_REFUND))
        refund_e = int(math.ceil(stats["cost_essences"] * balance.TOWER_REMOVAL_REFUND))
        economy.gain(refund_f, refund_e)
        self.towers.remove(tower)
        # Os buffs comprados NÃO são devolvidos.
        return "ok"

    def buy_buff(self, cell, economy):
        """Compra um nível de buff para a torre da célula. Sem teto."""
        tower = self.tower_at(cell)
        if tower is None:
            return "empty"
        cost = balance.tower_buff_cost(tower.buff_level + 1)
        if not economy.can_afford(cost):
            return "no_resources"
        economy.spend(cost)
        tower.apply_buff()
        return "ok"

    def buff_cost_at(self, cell):
        """Custo do próximo buff da torre da célula, ou None se não houver torre."""
        tower = self.tower_at(cell)
        if tower is None:
            return None
        return balance.tower_buff_cost(tower.buff_level + 1)

    # ------------------------------------------------------------------
    # Integração com inimigos, combate e render
    # ------------------------------------------------------------------
    def enemy_targets(self):
        """Torres vivas (o Enemy para e ataca ao encostar nelas)."""
        return [tower for tower in self.towers if tower.alive]

    def update(self, dt, enemies, combat):
        """Atualiza as torres vivas e descarta as destruídas (T13b).

        O dano às torres vem do Enemy, aplicado pelo PlayingState; aqui só se
        remove o que já morreu neste frame.
        """
        for tower in self.towers:
            tower.update(dt, enemies, combat)
        self.towers = [tower for tower in self.towers if tower.alive]

    def draw(self, surface, camera):
        """Desenha as torres vivas."""
        for tower in self.towers:
            tower.draw(surface, camera)

    def draw_labels(self, surface, camera, font):
        """Desenha nome e nível de cada torre viva acima dela."""
        for tower in self.towers:
            if not tower.alive:
                continue
            pos = camera.apply(tower.position)
            text = f"{TOWER_NAMES.get(tower.kind, tower.kind)} Nv {tower.buff_level}"
            img = font.render(text, True, settings.UI_TEXT)
            rect = img.get_rect(
                midbottom=(int(pos[0]), int(pos[1]) - settings.TILE_SIZE)
            )
            bg = rect.inflate(6, 4)
            pygame.draw.rect(
                surface, settings.UI_BUTTON_FILL, bg, border_radius=4
            )
            pygame.draw.rect(
                surface,
                settings.UI_BUTTON_BORDER,
                bg,
                width=settings.BUILD_PREVIEW_LINE_WIDTH,
                border_radius=4,
            )
            surface.blit(img, rect)

    def draw_preview(self, surface, camera, mouse_pos, economy):
        """Desenha o retângulo de preview da célula sob o mouse.

        mouse_pos chega em coordenadas lógicas (vem de viewport.mouse_position()).
        Usar o parâmetro em vez de reler o mouse garante que o preview e o
        clique resolvam exatamente a mesma célula no mesmo frame.
        """
        if not self.is_busy():
            return

        cell = self.cell_at_screen_pos(camera, mouse_pos)
        self.preview_cell = cell
        if cell is None:
            return

        if self.remove_mode or self.buff_mode:
            ok = self.tower_at(cell) is not None
        else:
            ok = self.can_build(cell, self.selected_kind, economy)

        color = (
            settings.BUILD_PREVIEW_COLOR_OK
            if ok
            else settings.BUILD_PREVIEW_COLOR_BLOCKED
        )

        world_rect = pygame.Rect(
            cell[0] * settings.TILE_SIZE,
            cell[1] * settings.TILE_SIZE,
            settings.TILE_SIZE,
            settings.TILE_SIZE,
        )
        pos = camera.apply((world_rect.left, world_rect.top))
        rect = pygame.Rect(pos[0], pos[1], settings.TILE_SIZE, settings.TILE_SIZE)

        overlay = pygame.Surface(
            (settings.TILE_SIZE, settings.TILE_SIZE), pygame.SRCALPHA
        )
        overlay.fill((*color, settings.BUILD_PREVIEW_ALPHA))
        surface.blit(overlay, rect)

        pygame.draw.rect(
            surface,
            color,
            rect,
            width=settings.BUILD_PREVIEW_LINE_WIDTH,
        )

    def draw_ranges(self, surface, camera, show):
        """Desenha o alcance efetivo de cada torre viva (depuração)."""
        if not show:
            return
        for tower in self.towers:
            tower.draw_range(surface, camera)