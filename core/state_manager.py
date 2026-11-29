"""
core/state_manager.py
Máquina de estados do Espaço Inefável.

Estados (9):
- TITLE ....... tela de abertura: céu, lua, nuvens animadas e três itens.
- SETTINGS .... controles do jogo, aberta pelo menu inicial.
- CREDITS ..... créditos, aberta pelo menu inicial.
- SAVE_SELECT . a ABA DE SAVES: seis cartões entre o menu inicial e a seleção
                de personagem.
- TUTORIAL .... FASE jogável: do quarto ao ônibus, sem menu.
- MENU ........ seleção de personagem. Hub do jogo.
- PLAYING ..... a run.
- PAUSED ...... pausa (ESC).
- GAME_OVER ... fim de run. Volta ao segundo menu, nunca ao título.

FLUXO COMPLETO
    TITLE --Jogar--> SAVE_SELECT
    SAVE_SELECT --slot VAZIO--> cria o save --> TUTORIAL --> MENU --> PLAYING
    SAVE_SELECT --slot EXISTENTE, tutorial pendente--> TUTORIAL --> MENU
    SAVE_SELECT --slot EXISTENTE, tutorial visto--> MENU
    SAVE_SELECT --ESC--> TITLE
    MENU --ESC--> TITLE
    PLAYING --morreu--> GAME_OVER --> MENU
    PLAYING --ESC--> PAUSED --sair--> MENU
    GAME_OVER --"Menu"--> TITLE

POR QUE O TUTORIAL MIGROU PARA DENTRO DO SAVE
Antes, "já viu o tutorial" era uma flag no StateManager, o que valia apenas
enquanto o programa estivesse aberto. Agora a marca vive no save (campo
tutorial_seen): um save novo SEMPRE ensina, um save antigo nunca repete.

POR QUE A MORTE NÃO VOLTA AO TÍTULO NEM AOS SAVES
O menu de personagem é o hub: mandar o aluno ao título a cada morte custaria
cliques e esconderia a seleção de personagem.

REGRA DE FECHAMENTO: SÓ O TÍTULO FECHA O JOGO
`should_quit` é escrito em UM ÚNICO lugar: no TitleState, quando o jogador
aperta ESC na tela inicial. Nenhum outro estado encerra o programa.

Antes não era assim. O MENU tinha uma caixa "Deseja realmente sair?" cujo "Sim"
ligava `should_quit`, e o efeito era o jogador apertar ESC na escolha de
personagem esperando voltar ao título e, em vez disso, o programa fechar —
perdendo a sessão inteira. O mesmo botão significava coisas diferentes em telas
diferentes.

A caixa de confirmação deixou de existir no MENU. Ele continua existindo no
PAUSED, mas lá significa "sair da run" (voltar ao MENU), nunca "fechar o
programa". A confirmação de apagar um save é o mesmo padrão dentro do
SAVE_SELECT.

Regras de ESC:
- TITLE: fecha o jogo. É a ÚNICA saída do programa.
- SETTINGS / CREDITS: volta ao título.
- SAVE_SELECT: cancela a confirmação de exclusão, se houver; senão volta ao
  título.
- TUTORIAL: nenhuma. A fase não tem menu (ESC é ignorado lá dentro).
- MENU: volta ao TÍTULO. Sem caixa de confirmação — aqui ESC é "voltar", nunca
  "sair".
- PLAYING: desliga o modo construção, depois o buff, depois a remoção, depois a
  Bancada de Engenharia, depois a Bancada de Armas, e só então pausa.
- PAUSED: abre a caixa. Sim -> MENU (não fecha o jogo).
- GAME_OVER: ESC não faz nada.

RECARGA AO VIVO (F4)
StateManager.live_reload() recarrega os módulos de dados e delega ao estado
atual. Só o TutorialState tem trabalho extra: reconstruir as cenas sem perder a
posição do personagem. O resto dos estados lê settings/balance por atributo, o
que já é atualizado pela recarga.

ZOOM (CTRL + roda do mouse)
O tratador do MOUSEWHEEL vive em PlayingState e só age com CTRL pressionado. O
fator em si é da câmera (world/camera.py).

POR QUE O DESENHO ACONTECE EM DUAS PASSADAS
1. O MUNDO é desenhado 1:1 no buffer devolvido por camera.begin_frame(). Esse
   buffer tem o tamanho da ÁREA VISÍVEL (1280x720 em zoom 1.0; 640x360 em zoom
   2.0), e a câmera o amplia de uma vez em end_frame().
2. O HUD E OS PAINÉIS são desenhados direto no canvas, DEPOIS de end_frame().
   Interface não amplia: um painel de bancada esticado a 3x ficaria ilegível.
REGRA AO ACRESCENTAR UM ELEMENTO: se pertence ao mundo, use `frame`; se
pertence à interface, use `surface`.

ORDEM DE DESENHO (PLAYING), todas no buffer:
1. cenário baixo: chão, fendas, PLATAFORMA (base), drops;
2. mobília: Bancada, CORPO da esfera, PLATAFORMA (topo);
3. torres e preview de construção;
4. entidades: inimigos, jogador, ROBÔ, projéteis, partículas;
5. RÓTULOS, numa passada final (_draw_labels);
6. ESFERA (TOPO);
7. TELA da bancada;
8. depuração (hitboxes, números de dano);
9. HUD e painéis — já no canvas, SEM zoom.

A HIERARQUIA ENTRE ROBÔ E ESFERA é o ponto delicado: o TOPO da plataforma vem
no passo 2 (o Robô fica na frente dela); o TOPO da esfera vem no passo 6 (o
Robô fica atrás dela quando passa por trás); o CORPO da esfera vem no passo 2,
então inimigos, jogador e Robô passam na frente dele.

MOUSE: no PLAYING, todo consumo passa por viewport.mouse_position(), que devolve
coordenadas LÓGICAS (do canvas). A conversão para mundo é feita por
camera.screen_to_world(), que conhece o zoom. Nas telas de menu, a posição vem
do evento (event.pos), já traduzida por viewport.translate_events().

COLISÃO SÓLIDA: o jogador não atravessa as bases da esfera, da Bancada nem a
elipse da plataforma do Robô. O Robô também é sólido e respeita a esfera e a
bancada (mas não a própria plataforma). A resolução é por EMPURRÃO
(systems/collision.py), logo depois do movimento de cada uma e antes da câmera
acompanhar.

T15: tremor de câmera ligado aos eventos e contador de abates no game over.
"""

import math

import pygame
from enum import Enum, auto

from core import tutorial_phase
from config import settings
from config import balance
from world.world_map import WorldMap
from world.camera import Camera
from entities.player import Player
from entities.time_machine import TimeMachine
from entities.robot import Robot
from entities.spawner import Spawner
from entities.projectile import create_enemy_shot
from entities.drop import create_drops_for_reward, update_drops
from entities.tower_types import TOWER_KINDS, TOWER_NAMES
from entities import bench
from entities import bench_screen
from entities import robot_platform
from entities import sphere_top
from systems.combat import CombatSystem
from systems.economy import Economy
from systems.wave_manager import WaveManager
from systems.build_system import BuildSystem
from systems.particles import ParticleSystem
from systems.upgrade_system import (
    Upgrades,
    WEAPON_NAMES,
    SLOT_NAMES,
    BENCH_WEAPON_KEYS,
)
from systems import collision
from ui import build_menu
from ui import hud
from ui import menus
from ui import save_screen
from ui import title_screen
from ui.hitbox_debug import draw_melee_arc
from utils import live_reload
from utils import save_manager
from utils import viewport


class GameState(Enum):
    TITLE = auto()
    SETTINGS = auto()
    CREDITS = auto()
    SAVE_SELECT = auto()
    TUTORIAL = auto()
    MENU = auto()          # segundo menu: seleção de personagem
    PLAYING = auto()
    PAUSED = auto()
    GAME_OVER = auto()


_ALPHA_OPAQUE = 255

# Mensagens de feedback.
_FB_NO_RESOURCES = "Sem recursos"
_FB_OCCUPIED = "Ocupado"
_FB_ZONE = "Área proibida"
_FB_OUT_OF_BOUNDS = "Fora do mapa"
_FB_REMOVED = "Torre removida (50% devolvido)"
_FB_NO_TOWER = "Sem torre aqui"
_FB_SPHERE_MAX = "Esfera no máximo"
_FB_BUILT = "Construído"
_FB_BUFF = "Buff aplicado"
_FB_NO_TOWERS = "Nenhuma construção"
_FB_TOTEM_LOCKED = "Totem ainda sem efeito"
_FB_BUFF_PROMPT = "Clique numa construção para dar o buff"
_FB_ROBOT_UNLOCKED = "Robô coletor ativado"
_FB_ROBOT_MAX = "Robô no nível máximo"

# Índices das linhas da Bancada de Engenharia.
_ENGINE_ROW_REPAIR = 0
_ENGINE_ROW_SELECT = 1
_ENGINE_ROW_TOWER_FIRST = 2
_ENGINE_ROW_REMOVE = 5
_ENGINE_ROW_BUFF = 6
_ENGINE_ROW_ROBOT = 7

_FONT_CACHE = {}


def _get_font(size):
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


# ---------------------------------------------------------------------------
# Estados
# ---------------------------------------------------------------------------
class State:
    def __init__(self, game, manager):
        self.game = game
        self.manager = manager

    def handle_events(self, events):
        pass

    def update(self, dt):
        pass

    def draw(self, surface):
        pass


class TitleState(State):
    """Tela de abertura.

    Três itens: JOGAR, CONFIGURAÇÕES e CRÉDITOS. "Jogar" abre a ABA DE SAVES,
    que decide o resto.

    É O ÚNICO ESTADO QUE FECHA O JOGO. O ESC aqui liga `should_quit`; em
    qualquer outra tela o ESC apenas sobe um nível de navegação.
    """

    _ITEM_PLAY = 0
    _ITEM_SETTINGS = 1
    _ITEM_CREDITS = 2

    def __init__(self, game, manager):
        super().__init__(game, manager)
        self.selected = self._ITEM_PLAY
        self.hover = None
        self.hover_elapsed = 0.0

    def _select(self, index):
        if index == self.selected:
            return
        self.selected = index

    def _move(self, step):
        total = title_screen.menu_item_count()
        self._select((self.selected + step) % total)

    def _set_hover(self, index):
        if index == self.hover:
            return
        self.hover = index
        self.hover_elapsed = 0.0

    def _activate(self):
        if self.selected == self._ITEM_PLAY:
            self.manager.change_state(GameState.SAVE_SELECT)
        elif self.selected == self._ITEM_SETTINGS:
            self.manager.change_state(GameState.SETTINGS)
        elif self.selected == self._ITEM_CREDITS:
            self.manager.change_state(GameState.CREDITS)

    def handle_events(self, events):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    # O jogo abre em tela cheia: ESC aqui é a saída pelo
                    # teclado. Não há caixa de confirmação na tela inicial —
                    # e é a ÚNICA saída do programa em todo o jogo.
                    self.manager.should_quit = True
                elif event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self._activate()
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    self._move(-1)
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    self._move(1)
            elif event.type == pygame.MOUSEMOTION:
                index = title_screen.menu_item_at(event.pos)
                self._set_hover(index)
                if index is not None:
                    self._select(index)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                index = title_screen.menu_item_at(event.pos)
                if index is not None:
                    self._set_hover(index)
                    self._select(index)
                    self._activate()

    def update(self, dt):
        index = title_screen.menu_item_at(viewport.mouse_position())
        self._set_hover(index)
        if self.hover is None:
            self.hover_elapsed = 0.0
            return
        self.hover_elapsed += dt

    def draw(self, surface):
        title_screen.draw_title(
            surface, self.selected, self.hover, self.hover_elapsed
        )


class SettingsState(State):
    """Tela de Configurações, aberta pelo menu inicial."""

    def handle_events(self, events):
        back_rect = title_screen.back_button_rect()
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key in (
                    pygame.K_ESCAPE,
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                    pygame.K_BACKSPACE,
                ):
                    self.manager.change_state(GameState.TITLE)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_rect.collidepoint(event.pos):
                    self.manager.change_state(GameState.TITLE)

    def update(self, dt):
        pass

    def draw(self, surface):
        title_screen.draw_settings(surface)


class CreditsState(State):
    """Tela de Créditos, aberta pelo menu inicial."""

    def handle_events(self, events):
        back_rect = title_screen.back_button_rect()
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key in (
                    pygame.K_ESCAPE,
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                    pygame.K_BACKSPACE,
                ):
                    self.manager.change_state(GameState.TITLE)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if back_rect.collidepoint(event.pos):
                    self.manager.change_state(GameState.TITLE)

    def update(self, dt):
        pass

    def draw(self, surface):
        title_screen.draw_credits(surface)


class SaveSelectState(State):
    """Aba de saves: seis cartões, entre o menu inicial e o personagem.

    Ações:
    - Enter/clique num slot VAZIO: cria o save e entra no tutorial.
    - Enter/clique num slot OCUPADO: abre aquele save; se ele ainda não viu o
      tutorial, o tutorial aparece antes do menu de personagem.
    - Del num slot ocupado: pede confirmação; Enter apaga, ESC cancela.
    - ESC: cancela a confirmação ou volta ao título.

    Este estado NÃO escolhe personagem e NÃO inicia run: só define qual save
    está ativo.
    """

    def __init__(self, game, manager):
        super().__init__(game, manager)
        self.selected = 0
        self.confirm_delete = False

    def _move(self, step):
        total = save_screen.slot_count()
        self.selected = (self.selected + step) % total
        self.confirm_delete = False

    def _open(self, index):
        """Abre (ou cria) o save do slot e decide o próximo estado."""
        slots = save_manager.load()
        entry = slots[index] if 0 <= index < len(slots) else None
        if entry is None:
            # Slot vazio: save novo, tutorial obrigatório.
            save_manager.create(index, self.manager.selected_character)
            self.manager.activate_save(index)
            self.manager.change_state(GameState.TUTORIAL)
            return
        self.manager.activate_save(index)
        if self.manager.tutorial_pending():
            self.manager.change_state(GameState.TUTORIAL)
        else:
            self.manager.change_state(GameState.MENU)

    def _delete(self, index):
        """Apaga o save do slot e encerra a confirmação."""
        save_manager.delete(index)
        self.confirm_delete = False
        if self.manager.active_save == index:
            self.manager.active_save = None

    def handle_events(self, events):
        if self.confirm_delete:
            self._handle_confirm(events)
            return
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.manager.change_state(GameState.TITLE)
                elif event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self._open(self.selected)
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    self._move(-1)
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    self._move(1)
                elif event.key in (pygame.K_UP, pygame.K_w):
                    self._move(-settings.SAVE_GRID_COLUMNS)
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self._move(settings.SAVE_GRID_COLUMNS)
                elif event.key == pygame.K_DELETE:
                    if not save_manager.is_empty(self.selected):
                        self.confirm_delete = True
            elif event.type == pygame.MOUSEMOTION:
                index = save_screen.card_at(event.pos)
                if index is not None and index != self.selected:
                    self.selected = index
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                index = save_screen.card_at(event.pos)
                if index is not None:
                    self.selected = index
                    self._open(index)

    def _handle_confirm(self, events):
        """Confirmação de exclusão: um sim, um não, nada mais."""
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self._delete(self.selected)
                    return
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    self.confirm_delete = False
                    return
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if save_screen.card_at(event.pos) == self.selected:
                    self._delete(self.selected)
                else:
                    self.confirm_delete = False
                return

    def update(self, dt):
        pass

    def draw(self, surface):
        save_screen.draw(
            surface,
            save_manager.load(),
            self.selected,
            self.confirm_delete,
        )


class TutorialState(State):
    """FASE TUTORIAL jogável: do quarto ao ônibus, sem nenhum menu.

    A marca de "tutorial visto" é gravada DENTRO do save, no fim da fase. Por
    isso um save novo sempre joga o tutorial, e um save que já passou por ele
    nunca repete — independente de quantas vezes o jogo for aberto.

    A fase é recriada a cada entrada (restart()), então voltar ao tutorial
    sempre começa no quarto, e não na sala onde o jogador parou.
    """

    def __init__(self, game, manager):
        super().__init__(game, manager)
        self.phase = None

    def restart(self):
        """Cria uma fase nova. Chamado pelo StateManager ao entrar no estado."""
        self.phase = tutorial_phase.TutorialPhase(
            character=self.manager.selected_character,
            on_finish=self._finish,
        )

    def _ensure_phase(self):
        if self.phase is None:
            self.restart()
        return self.phase

    def live_reload(self):
        """Recarga ao vivo: relê os módulos de dados e reconstrói a cena.

        A ORDEM IMPORTA. Primeiro os módulos são recarregados; depois a fase é
        reconstruída, para ler os números novos. Invertido, a fase releria a
        versão anterior e a recarga pareceria não ter efeito.

        O personagem NÃO é recriado: `refresh()` preserva índice da cena e
        posição, que é o que torna a calibragem de hitbox prática.
        """
        reloaded, failures = live_reload.reload_data_modules()
        if self.phase is not None:
            self.phase.refresh()
        return reloaded, failures

    def _finish(self):
        """Grava a marca no save e leva ao segundo menu.

        Não existe caminho do tutorial direto para o jogo: quem inicia a run é
        sempre o MenuState.
        """
        self.phase = None
        self.manager.mark_tutorial_seen()
        self.manager.change_state(GameState.MENU)

    def handle_events(self, events):
        self._ensure_phase().handle_events(events)

    def update(self, dt):
        phase = self._ensure_phase()
        phase.update(dt)
        if phase.is_finished():
            self._finish()

    def draw(self, surface):
        self._ensure_phase().draw(surface)


class MenuState(State):
    """SEGUNDO menu: seleção de personagem. É o hub do jogo.

    ESC AQUI VOLTA AO TÍTULO — NÃO FECHA O JOGO.
    Antes este estado abria uma caixa "Deseja realmente sair?" cujo "Sim" ligava
    `should_quit`, e o programa fechava. Isso contradizia o resto da navegação,
    onde ESC sempre sobe um nível: no meio da sessão, quem apertava ESC para
    voltar perdia tudo.

    Sem a caixa, `confirm_quit` deixou de existir aqui. O `draw_menu()` continua
    recebendo os dois parâmetros porque são da assinatura de `ui/menus.py` —
    vão com False e 1, que é o estado "sem confirmação aberta".
    """

    def __init__(self, game, manager):
        super().__init__(game, manager)

    def _selected_index(self):
        return menus.character_index(self.manager.selected_character)

    def _move_selection(self, step):
        total = menus.characters_total()
        index = (self._selected_index() + step) % total
        self.manager.selected_character = menus.character_at(index)

    def _select_index(self, index):
        total = menus.characters_total()
        if 0 <= index < total:
            self.manager.selected_character = menus.character_at(index)

    def _start_game(self):
        """Começa a run com o personagem escolhido e grava a escolha no save."""
        self.manager.ensure_save()
        self.manager.persist_character(self.manager.selected_character)
        self.manager.states[GameState.PLAYING].reset_run(
            self.manager.selected_character
        )
        self.manager.change_state(GameState.PLAYING)

    def handle_events(self, events):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    # VOLTAR, nunca sair. `should_quit` não é tocado aqui: a
                    # única saída do programa é o ESC no TitleState.
                    self.manager.change_state(GameState.TITLE)
                elif event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self._start_game()
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    self._move_selection(-1)
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    self._move_selection(1)
                elif _CHARACTER_NUMBER_KEYS.get(event.key) is not None:
                    self._select_index(_CHARACTER_NUMBER_KEYS[event.key])
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                card = menus.character_card_at(event.pos)
                if card is not None:
                    self._select_index(card)
                elif menus.play_button_rect().collidepoint(event.pos):
                    self._start_game()

    def update(self, dt):
        pass

    def draw(self, surface):
        # False = caixa de confirmação fechada; 1 = "Sim" pré-selecionado, que
        # é o padrão do widget. Nenhum dos dois tem efeito aqui: este estado
        # não abre confirmação nenhuma.
        menus.draw_menu(
            surface,
            self._selected_index(),
            False,
            1,
        )


class PlayingState(State):
    """Estado PLAYING. ESC abre o PAUSED. Desenha o mundo em camadas.

    O zoom (CTRL + roda) é tratado aqui e aplicado pela câmera. O desenho
    acontece em duas passadas: o mundo no buffer da câmera, o HUD no canvas.
    """

    def __init__(self, game, manager):
        super().__init__(game, manager)
        self.show_hitboxes = False
        self.reset_run(manager.selected_character)

    def reset_run(self, character_key=None):
        """Começa uma run nova com o personagem escolhido no menu."""
        if character_key is None:
            character_key = self.manager.selected_character

        self.player = Player(character_key)
        self.world_map = WorldMap()
        self.camera = Camera()
        self.time_machine = TimeMachine()
        self.robot = Robot()
        self.spawner = Spawner()
        self.wave_manager = WaveManager(self.spawner)
        self.enemies = []
        self.combat = CombatSystem()
        self.economy = Economy()
        self.particles = ParticleSystem()
        self.drops = []

        self.elapsed_time = 0.0
        self.kills = 0

        self.upgrades = Upgrades()
        self.bench_open = False
        self.attack_requested = False
        self.feedback_text = ""
        self.feedback_left = 0.0

        self.build_system = BuildSystem()
        self.engine_bench_open = False
        self.engine_row = 0

        # O zoom NÃO é reaplicado aqui: a Camera() nasce em 1.0, e cada run
        # começa no enquadramento nativo.

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _is_near(self, point, radius):
        distance = math.hypot(
            self.player.position[0] - point[0], self.player.position[1] - point[1]
        )
        return distance <= radius

    def _set_feedback(self, text):
        self.feedback_text = text
        self.feedback_left = settings.BENCH_FEEDBACK_SECONDS

    def _feedback_for_result(self, result, row_index):
        if result in ("ok", "owned"):
            return ""
        if result == "no_resources":
            return _FB_NO_RESOURCES
        if result == "locked":
            if row_index < len(BENCH_WEAPON_KEYS):
                key = BENCH_WEAPON_KEYS[row_index]
                return f"Compre antes: {_previous_weapon_name(key)}"
            return ""
        return ""

    def _build_reason_message(self, reason):
        """Traduz o motivo do BuildSystem na mensagem do feedback."""
        return {
            "ok": _FB_BUILT,
            "out_of_bounds": _FB_OUT_OF_BOUNDS,
            "occupied": _FB_OCCUPIED,
            "zone": _FB_ZONE,
            "no_resources": _FB_NO_RESOURCES,
        }.get(reason, "")

    def _enemy_particle_color(self, enemy):
        """Cor do estouro de morte: a do placeholder do tipo do inimigo."""
        return settings.ENEMY_PLACEHOLDER_COLORS.get(
            enemy.kind, settings.PLACEHOLDER_ENEMY_COLOR
        )

    def _resolve_solid_collisions(self):
        """Impede o jogador de atravessar a mobília sólida do mapa.

        EMPURRÃO, não bloqueio: o jogador já se moveu neste frame e é
        reposicionado na borda se o centro dele entrou num obstáculo.

        AS FORMAS VÊM DE collision.player_collision_shapes() — fonte única do
        que é sólido para o jogador. O ROBÔ resolve a própria colisão dentro de
        Robot.update(), com robot_collision_shapes(), que exclui a plataforma
        (a casa dele).

        Chamado após player.update() e ANTES de camera.follow().
        """
        if self.player.is_down:
            return
        self.player.position = collision.push_out(
            self.player.position,
            balance.HITBOX_PLAYER_RADIUS,
            **collision.player_collision_shapes(),
        )

    # ------------------------------------------------------------------
    # Bancada de Armas
    # ------------------------------------------------------------------
    def _bench_rows(self):
        return self.upgrades.build_bench_rows(self.economy, self.player)

    def _buy_bench_row(self, row_index):
        if row_index < len(BENCH_WEAPON_KEYS):
            key = BENCH_WEAPON_KEYS[row_index]
            result = self.upgrades.try_buy_weapon(key, self.economy)
        elif row_index == len(BENCH_WEAPON_KEYS):
            result = self.upgrades.try_buy_upgrade("hp", self.economy, self.player)
        else:
            result = self.upgrades.try_buy_upgrade("speed", self.economy, self.player)

        message = self._feedback_for_result(result, row_index)
        if message:
            self._set_feedback(message)

    # ------------------------------------------------------------------
    # Bancada de Engenharia
    # ------------------------------------------------------------------
    def _engine_rows(self):
        """Linhas do painel de engenharia."""
        return build_menu.build_engine_rows(
            self.time_machine,
            self.economy,
            self.build_system,
            self.robot,
            TOWER_NAMES,
        )

    def _repair_sphere(self):
        """Repara a esfera consumindo fragmentos, sem passar do máximo."""
        if self.time_machine.hp >= self.time_machine.max_hp:
            self._set_feedback(_FB_SPHERE_MAX)
            return
        cost = balance.SPHERE_REPAIR_COST_FRAGMENTS
        if not self.economy.can_afford(cost):
            self._set_feedback(_FB_NO_RESOURCES)
            return
        self.economy.spend(cost)
        self.time_machine.hp = min(
            self.time_machine.max_hp, self.time_machine.hp + balance.SPHERE_REPAIR_HP
        )

    def _upgrade_robot(self):
        """Ativa o Robô coletor ou compra a próxima melhoria dele."""
        if not self.robot.unlocked:
            cost = balance.ROBOT_UNLOCK_COST
            if not self.economy.can_afford(cost):
                self._set_feedback(_FB_NO_RESOURCES)
                return
            self.economy.spend(cost)
            self.robot.unlock()
            self._set_feedback(_FB_ROBOT_UNLOCKED)
            return

        next_level = self.robot.level + 1
        cost = balance.robot_upgrade_cost(next_level)
        if cost is None:
            self._set_feedback(_FB_ROBOT_MAX)
            return
        if not self.economy.can_afford(cost):
            self._set_feedback(_FB_NO_RESOURCES)
            return
        self.economy.spend(cost)
        self.robot.upgrade()
        self._set_feedback(f"Robô Nv {self.robot.level}")

    def _activate_engine_row(self, row_index):
        """Executa a ação da linha 0..7 da Bancada de Engenharia."""
        if row_index == _ENGINE_ROW_REPAIR:
            self._repair_sphere()
            return
        if row_index == _ENGINE_ROW_SELECT:
            current = self.build_system.selected_kind
            order = list(TOWER_KINDS)
            index = order.index(current) if current in order else 0
            self.build_system.selected_kind = order[(index + 1) % len(order)]
            return
        if _ENGINE_ROW_TOWER_FIRST <= row_index < _ENGINE_ROW_REMOVE:
            kind = TOWER_KINDS[row_index - _ENGINE_ROW_TOWER_FIRST]
            if not build_menu.is_tower_available(kind):
                self._set_feedback(_FB_TOTEM_LOCKED)
                return
            self.build_system.selected_kind = kind
            self.build_system.toggle_build_mode(kind)
            self.engine_bench_open = False
            self._set_feedback(f"Construindo: {TOWER_NAMES[kind]}")
            return
        if row_index == _ENGINE_ROW_REMOVE:
            self.build_system.set_remove_mode(True)
            self.engine_bench_open = False
            self._set_feedback("Clique numa torre para remover")
            return
        if row_index == _ENGINE_ROW_BUFF:
            if not self.build_system.towers:
                self._set_feedback(_FB_NO_TOWERS)
                return
            self.build_system.set_buff_mode(True)
            self.engine_bench_open = False
            self._set_feedback(_FB_BUFF_PROMPT)
            return
        if row_index == _ENGINE_ROW_ROBOT:
            self._upgrade_robot()
            return

    # ------------------------------------------------------------------
    # Zoom da câmera (CTRL + roda do mouse)
    # ------------------------------------------------------------------
    def _handle_zoom(self, direction):
        """CTRL + roda aproxima e afasta. Sem CTRL, o evento é ignorado.

        Por que exigir o CTRL: a roda fica livre para outra função no futuro
        (trocar de arma é o candidato natural), e um zoom acidental no meio de
        uma onda seria desorientador.

        Por que key.get_mods() e não event.mod: eventos MOUSEWHEEL não carregam
        a lista de modificadores.
        """
        if not (pygame.key.get_mods() & pygame.KMOD_CTRL):
            return
        if direction > 0:
            self.camera.zoom_in()
        elif direction < 0:
            self.camera.zoom_out()

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def handle_events(self, events):
        for event in events:
            if event.type == pygame.KEYDOWN:
                self._handle_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_click(event.pos)
            elif event.type == pygame.MOUSEWHEEL:
                self._handle_zoom(event.y)

    def _handle_key(self, key):
        # ESC: ordem de prioridade de fechamento.
        if key == pygame.K_ESCAPE:
            if self.build_system.build_mode:
                self.build_system.build_mode = False
                self.build_system.preview_cell = None
            elif self.build_system.buff_mode:
                self.build_system.set_buff_mode(False)
            elif self.build_system.remove_mode:
                self.build_system.set_remove_mode(False)
            elif self.engine_bench_open:
                self.engine_bench_open = False
            elif self.bench_open:
                self.bench_open = False
            else:
                self.manager.change_state(GameState.PAUSED)
            return
        if key == pygame.K_TAB:
            self.bench_open = not self.bench_open
            if self.bench_open:
                self.engine_bench_open = False
            return
        if key == pygame.K_SPACE:
            self.player.dash_pressed()
            return
        if key == pygame.K_e:
            if self._is_near(settings.BENCH_ENGINE_POS, settings.BENCH_INTERACT_RADIUS):
                self.engine_bench_open = not self.engine_bench_open
                if self.engine_bench_open:
                    self.bench_open = False
                    self.build_system.disable_modes()
                    self.engine_row = 0
            elif self.robot.is_player_near(self.player.position):
                self._set_feedback(self.robot.on_interact())
            return
        if key == pygame.K_q:
            self.upgrades.toggle_active_slot()
            return
        if key == pygame.K_b:
            self.build_system.toggle_build_mode(self.build_system.selected_kind)
            return
        if key == pygame.K_F1:
            self.show_hitboxes = not self.show_hitboxes
            return
        # TODO: remover F2-F6 antes da entrega (T16).
        if key == pygame.K_F2:
            self.enemies.append(self.spawner.spawn_now("soldado_italiano_c"))
            return
        if key == pygame.K_F3:
            self.enemies.append(self.spawner.spawn_now("soldado_alemao_a"))
            return
        # F5, não F4: F4 agora é recarga ao vivo (core/game.py) e SHIFT+F4 é
        # reinício total. O F5 estava livre entre as teclas de depuração.
        if key == pygame.K_F5:
            self.enemies.append(self.spawner.spawn_now("robo_vilao"))
            return
        if key == pygame.K_F6:
            self.wave_manager.skip_to_next_wave()
            return
        # Teclas 7, 8 e 9: trocam o tipo do modo construção, sem painel aberto.
        if key in _TOWER_TYPE_KEYS and not self.bench_open and not self.engine_bench_open:
            new_kind = _TOWER_TYPE_KEYS[key]
            selected = self.build_system.selected_kind
            if self.build_system.build_mode and selected != new_kind:
                self.build_system.build_mode = False
                self.build_system.preview_cell = None
                self.build_system.toggle_build_mode(new_kind)
            elif selected != new_kind:
                self.build_system.selected_kind = new_kind
            return
        # Bancada de Engenharia: 1 a 8 executam as linhas.
        if self.engine_bench_open and key in _ENGINE_NUMBER_KEYS:
            index = _ENGINE_NUMBER_KEYS[key]
            self.engine_row = index
            self._activate_engine_row(index)
            return
        # Bancada de Armas: 1 a 6 compram.
        if self.bench_open and key in _BENCH_NUMBER_KEYS:
            self._buy_bench_row(_BENCH_NUMBER_KEYS[key])
            return

    def _handle_click(self, pos):
        # Modo construção: constrói na célula sob o mouse. Nunca ataca.
        if self.build_system.build_mode:
            cell = self.build_system.cell_under_mouse(self.camera)
            kind = self.build_system.selected_kind
            if not build_menu.is_tower_available(kind):
                self._set_feedback(_FB_TOTEM_LOCKED)
                return
            reason = self.build_system.try_build(cell, kind, self.economy)
            message = self._build_reason_message(reason)
            if message:
                self._set_feedback(message)
            return
        # Sub-modo de buff: o clique escolhe a torre que recebe o nível.
        if self.build_system.buff_mode:
            cell = self.build_system.cell_under_mouse(self.camera)
            if cell is None:
                self._set_feedback(_FB_OUT_OF_BOUNDS)
                return
            result = self.build_system.buy_buff(cell, self.economy)
            if result == "ok":
                self.build_system.set_buff_mode(False)
                self._set_feedback(_FB_BUFF)
            elif result == "empty":
                self._set_feedback(_FB_NO_TOWER)
            else:
                self._set_feedback(_FB_NO_RESOURCES)
            return
        # Sub-modo de remoção.
        if self.build_system.remove_mode:
            cell = self.build_system.cell_under_mouse(self.camera)
            if cell is None:
                self._set_feedback(_FB_OUT_OF_BOUNDS)
                return
            result = self.build_system.remove_at(cell, self.economy)
            if result == "ok":
                self.build_system.set_remove_mode(False)
                self._set_feedback(_FB_REMOVED)
            else:
                self._set_feedback(_FB_NO_TOWER)
            return
        # Bancada de Engenharia aberta: clique nas linhas.
        if self.engine_bench_open:
            for index in range(build_menu.engine_row_count()):
                if build_menu.engine_row_rect(index).collidepoint(pos):
                    self.engine_row = index
                    self._activate_engine_row(index)
                    return
            return
        # Bancada de Armas aberta: clique nas linhas.
        if self.bench_open:
            for index in _bench_rows_index():
                if build_menu.row_rect(index).collidepoint(pos):
                    self._buy_bench_row(index)
                    return
            return
        self.attack_requested = True

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        self.elapsed_time += dt
        # O mouse chega em coordenada de CANVAS (viewport.mouse_position).
        # Quem sabe o zoom é a câmera.
        self.player.set_aim_point(
            self.camera.screen_to_world(viewport.mouse_position())
        )
        if self.feedback_left > 0:
            self.feedback_left = max(0.0, self.feedback_left - dt)
        self.player.update(dt)
        # Colisão sólida ANTES da câmera: ela segue a posição já corrigida.
        self._resolve_solid_collisions()
        self.camera.follow(self.player.position)
        self.camera.update(dt)
        self.time_machine.update(dt)
        self.build_system.preview_cell = self.build_system.cell_under_mouse(self.camera)
        self.wave_manager.update(dt)
        new_enemies = self.spawner.update(dt)
        for enemy in new_enemies:
            self.particles.spawn_spawn_dust(
                enemy.position, self._enemy_particle_color(enemy)
            )
            if getattr(enemy, "kind", None) == balance.BOSS_KIND:
                self.camera.shake(
                    settings.SHAKE_INTENSITY_PX * settings.SHAKE_BOSS_SPAWN_MULTIPLIER
                )
        self.enemies.extend(new_enemies)
        tower_targets = self.build_system.enemy_targets()
        for enemy in self.enemies:
            result = enemy.update(
                dt,
                self.time_machine.position,
                self.player.position,
                others=self.enemies,
                towers=tower_targets,
                player_active=not self.player.is_down,
            )
            if result["sphere_damage"] > 0:
                self.time_machine.take_damage(result["sphere_damage"])
                self.camera.shake(
                    settings.SHAKE_INTENSITY_PX * settings.SHAKE_SPHERE_HIT_MULTIPLIER
                )
            if result["player_damage"] > 0:
                if self.player.take_damage(result["player_damage"]):
                    self.particles.spawn_player_hit(self.player.position)
                    self.camera.shake(
                        settings.SHAKE_INTENSITY_PX * settings.SHAKE_PLAYER_HIT_MULTIPLIER
                    )
            # T13b: dano dos inimigos às torres.
            for tower, tower_damage in result["tower_damage"]:
                tower.take_damage(tower_damage)
            for target_pos in result["shots"]:
                self.combat.add_projectile(
                    create_enemy_shot(
                        enemy.position,
                        target_pos,
                        enemy.stats["damage"],
                    )
                )
        if self.attack_requested and not self.bench_open and not self.player.is_down:
            self.combat.try_player_attack(
                self.player,
                self.upgrades.active_weapon_key(),
                self.enemies,
            )
        self.attack_requested = False
        self.combat.update(dt, self.player, self.enemies)
        towers_before = list(self.build_system.towers)
        self.build_system.update(dt, self.enemies, self.combat)
        for tower in towers_before:
            if tower not in self.build_system.towers:
                self.particles.spawn_tower_death(tower.position)
                self.camera.shake(
                    settings.SHAKE_INTENSITY_PX * settings.SHAKE_TOWER_DESTROYED_MULTIPLIER
                )
        for enemy in self.enemies:
            if enemy.is_dead():
                self.particles.spawn_enemy_death(
                    enemy.position, self._enemy_particle_color(enemy)
                )
                self.drops.extend(
                    create_drops_for_reward(
                        enemy.position,
                        enemy.reward(),
                        self.wave_manager.current_wave,
                    )
                )
                self.kills += 1
        self.enemies = [enemy for enemy in self.enemies if not enemy.is_dead()]
        self.drops = update_drops(
            self.drops,
            dt,
            self.player.position,
            end_of_wave=self.wave_manager.is_end_of_wave(),
            player_active=not self.player.is_down,
        )
        self.drops = self.robot.update(
            dt, self.drops, self.economy, self.player.position
        )
        self.drops = self.economy.collect_drops(
            self.drops,
            self.player.position,
            player_active=not self.player.is_down,
        )
        self.particles.update(dt)
        if self.time_machine.is_destroyed():
            self._finish_run()
            return
        if self.player.is_out_of_lives():
            self._finish_run()
            return

    def _finish_run(self):
        """Fecha a run: grava o resumo no save ativo e vai ao game over.

        O save NÃO guarda a partida em andamento — guarda recordes (onda
        recorde, runs, abates e tempo somados).
        """
        self.manager.run_stats = self._build_run_stats()
        self.manager.record_run(self.manager.run_stats)
        self.manager.change_state(GameState.GAME_OVER)

    def _build_run_stats(self):
        return {
            "character": self.player.character_key,
            "time_survived": self.elapsed_time,
            "wave": self.wave_manager.current_wave,
            "deaths": self.player.deaths,
            "kills": self.kills,
            "fragments": self.economy.fragments_collected,
            "essences": self.economy.essences_collected,
        }

    # ------------------------------------------------------------------
    # Desenho — duas passadas: mundo no buffer, HUD no canvas
    # ------------------------------------------------------------------
    def draw(self, surface):
        """Desenha o mundo em camadas e, depois, o HUD sem zoom.

        `surface` é o CANVAS. O mundo desenha no buffer devolvido por
        camera.begin_frame() e a câmera amplia o buffer sobre o canvas de uma
        vez. O HUD e os painéis são desenhados DEPOIS de end_frame(), direto no
        canvas: interface não amplia.

        REGRA AO ACRESCENTAR UM ELEMENTO: se pertence ao mundo, use `frame`; se
        pertence à interface, use `surface`.
        """
        frame = self.camera.begin_frame()
        # --- 1. cenário baixo -------------------------------------------
        self.world_map.draw(
            frame,
            balance.environment_index_for_wave(max(1, self.wave_manager.current_wave)),
            self.camera,
        )
        self.spawner.draw_fissures(frame, self.camera)
        robot_platform.draw_base(frame, self.camera)
        for drop in self.drops:
            drop.draw(frame, self.camera)
        # --- 2. mobília ------------------------------------------------
        self._draw_benches(frame)
        self.time_machine.draw(frame, self.camera)
        robot_platform.draw_top(frame, self.camera)
        # --- 3. torres e preview ---------------------------------------
        self.build_system.draw(frame, self.camera)
        self.build_system.draw_preview(
            frame, self.camera, viewport.mouse_position(), self.economy
        )
        # --- 4. corpos das entidades -----------------------------------
        for enemy in self.enemies:
            enemy.draw(frame, self.camera)
        self.player.draw(frame, self.camera)
        self.robot.draw(frame, self.camera)
        self.combat.draw_projectiles(frame, self.camera)
        self.particles.draw(frame, self.camera)
        # --- 5. rótulos: passada final, por cima de todo sprite --------
        self._draw_labels(frame)
        # --- 6. topo da esfera: por cima do mundo e do Robô ------------
        sphere_top.draw_top(frame, self.camera, self.time_machine.stage_index())
        # --- 7. tela da bancada ----------------------------------------
        bench_screen.draw_top(frame, self.camera)
        # --- 8. depuração ----------------------------------------------
        self._draw_hitboxes(frame)
        self._draw_damage_numbers(frame)
        # --- 9. amplia o mundo e desenha o HUD, sem zoom ---------------
        self.camera.end_frame(surface)
        self._draw_hud(surface)
        if self.bench_open:
            build_menu.draw_bench_panel(
                surface,
                self._bench_rows(),
                self.feedback_text if self.feedback_left > 0 else "",
            )
        if self.engine_bench_open:
            build_menu.draw_engine_panel(
                surface,
                self.engine_row,
                self.time_machine,
                self.economy,
                self.build_system,
                self.robot,
                self.feedback_text if self.feedback_left > 0 else "",
                TOWER_NAMES,
            )

    def _draw_labels(self, surface):
        """Desenha TODOS os rótulos de uma vez, por cima de todos os corpos."""
        font = _get_font(settings.FONT_HUD_SIZE)
        self.build_system.draw_labels(surface, self.camera, font)
        self.robot.draw_label(surface, self.camera, font)

    def _draw_hitboxes(self, surface):
        if not self.show_hitboxes:
            return
        color = settings.HITBOX_DEBUG_COLOR
        width = settings.HITBOX_DEBUG_LINE_WIDTH
        if not self.player.is_down and not self.player.is_out_of_lives():
            pos = self.camera.apply(self.player.position)
            pygame.draw.circle(
                surface, color, (int(pos[0]), int(pos[1])),
                balance.HITBOX_PLAYER_RADIUS, width,
            )
        for enemy in self.enemies:
            if enemy.is_dead():
                continue
            pos = self.camera.apply(enemy.position)
            pygame.draw.circle(
                surface, color, (int(pos[0]), int(pos[1])),
                enemy.hitbox_radius(), width,
            )
        for projectile in self.combat.projectiles:
            if not projectile.is_alive():
                continue
            pos = self.camera.apply(projectile.position)
            pygame.draw.circle(
                surface, color, (int(pos[0]), int(pos[1])),
                projectile.radius, width,
            )
        for tower in self.build_system.towers:
            if tower.is_dead():
                continue
            pos = self.camera.apply(tower.position)
            pygame.draw.circle(
                surface, color, (int(pos[0]), int(pos[1])),
                tower.hitbox_radius(), width,
            )
        self.build_system.draw_ranges(surface, self.camera, True)
        self.robot.draw_pickup_radius(surface, self.camera, True)
        collision.draw_solid_areas(surface, self.camera, settings.RED, width)
        draw_melee_arc(
            surface,
            self.camera,
            self.player,
            self.upgrades.active_weapon_key(),
        )

    def _draw_benches(self, surface):
        """Desenha a Bancada de Engenharia (sprite ou placeholder)."""
        bench.draw(surface, self.camera)

    def _draw_damage_numbers(self, surface):
        font = _get_font(settings.FONT_HUD_SIZE)
        for number in self.combat.get_damage_numbers():
            x, y = self.camera.apply(number["position"])
            img = font.render(number["text"], True, number["color"])
            img.set_alpha(int(number["fade"] * _ALPHA_OPAQUE))
            surface.blit(img, img.get_rect(center=(int(x), int(y))))

    def _draw_hud(self, surface):
        """Delega o HUD para ui/hud.py.

        Este método NÃO desenha texto: se aparecer aqui qualquer font.render ou
        settings.HUD_*, é sobra de versão antiga e duplica o HUD.
        """
        hud.draw_hud(
            surface,
            wave=self.wave_manager.current_wave,
            sphere_hp=self.time_machine.hp,
            sphere_max=self.time_machine.max_hp,
            lives=self.player.lives_left(),
            player_hp=self.player.hp,
            player_max=self.player.max_hp,
            fragments=self.economy.fragments,
            essences=self.economy.essences,
            next_wave_seconds=self.wave_manager.seconds_until_next_wave(),
            weapon_text=_weapon_hud_text(self.upgrades),
            respawn_left=self.player.respawn_left if self.player.is_down else None,
            robot_text=hud.robot_hud_text(self.robot),
            hint=self._hud_hint(),
        )

    def _hud_hint(self):
        """Dica de controle do rodapé, conforme o modo ativo."""
        if self.build_system.buff_mode:
            return "Clique numa construção para dar o buff  |  ESC: cancelar"
        if self.build_system.remove_mode:
            return "Clique numa torre para remover  |  ESC: cancelar"
        if self.build_system.build_mode:
            return "Clique para construir  |  7/8/9: trocar  |  ESC: cancelar"
        return (
            "WASD mover  |  clique atacar  |  Espaço dash  |  E bancada  |  "
            "B construir  |  CTRL+roda zoom  |  ESC pausar"
        )


# Teclas 1 a 6 da Bancada de Armas.
_BENCH_NUMBER_KEYS = {
    pygame.K_1: 0,
    pygame.K_2: 1,
    pygame.K_3: 2,
    pygame.K_4: 3,
    pygame.K_5: 4,
    pygame.K_6: 5,
}

# Teclas 1 a 8 da Bancada de Engenharia.
_ENGINE_NUMBER_KEYS = {
    pygame.K_1: 0,
    pygame.K_2: 1,
    pygame.K_3: 2,
    pygame.K_4: 3,
    pygame.K_5: 4,
    pygame.K_6: 5,
    pygame.K_7: 6,
    pygame.K_8: 7,
}

# Teclas de seleção do tipo de torre no modo construção.
_TOWER_TYPE_KEYS = {
    pygame.K_7: "torreta_de_detritos",
    pygame.K_8: "besta_de_fenda",
    pygame.K_9: "totem_estabilizador",
}

# Teclas 1 a 5: escolhem o personagem no menu.
_CHARACTER_NUMBER_KEYS = {
    pygame.K_1: 0,
    pygame.K_2: 1,
    pygame.K_3: 2,
    pygame.K_4: 3,
    pygame.K_5: 4,
}


def _bench_rows_index():
    return list(range(len(BENCH_WEAPON_KEYS) + 2))


def _previous_weapon_name(weapon_key):
    for chain in balance.WEAPON_SLOT_CHAINS.values():
        if weapon_key in chain:
            index = chain.index(weapon_key)
            if index > 0:
                return WEAPON_NAMES[chain[index - 1]]
    return ""


def _weapon_hud_text(upgrades):
    slot = upgrades.active_slot
    key = upgrades.active_weapon_key()
    name = WEAPON_NAMES[key] if key is not None else "vazio"
    return f"Arma: {SLOT_NAMES[slot]} {name} [Q troca]"


class PausedState(State):
    """Pausa. A caixa "Deseja realmente sair?" aqui significa SAIR DA RUN.

    O "Sim" leva ao MENU (o hub) e NÃO fecha o programa. Fechar o jogo é
    exclusividade do TitleState — é o que mantém o mesmo botão com o mesmo
    significado em todas as telas.
    """

    def __init__(self, game, manager):
        super().__init__(game, manager)
        self.confirm_quit = False
        self.confirm_selection = 1

    def handle_events(self, events):
        if self.confirm_quit:
            self._handle_confirm(events)
            return
        resume_rect = menus.pause_resume_button_rect()
        exit_rect = menus.pause_menu_button_rect()
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self._open_confirm()
                elif event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self.manager.change_state(GameState.PLAYING)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if resume_rect.collidepoint(event.pos):
                    self.manager.change_state(GameState.PLAYING)
                elif exit_rect.collidepoint(event.pos):
                    self._open_confirm()

    def _open_confirm(self):
        self.confirm_quit = True
        self.confirm_selection = 1

    def _handle_confirm(self, events):
        _, sim_rect, nao_rect = menus.confirm_box_geometry()
        for event in events:
            self.confirm_selection, action = menus.handle_confirm_event(
                event, self.confirm_selection, sim_rect, nao_rect
            )
            if action == "confirm":
                # Sair da pausa leva ao SEGUNDO menu, não ao título e NUNCA
                # fecha o jogo: é o hub, e o aluno ainda está no meio de uma
                # sessão de escolha.
                self.confirm_quit = False
                self.manager.change_state(GameState.MENU)
                return
            if action == "cancel":
                self.confirm_quit = False
                return

    def update(self, dt):
        pass

    def draw(self, surface):
        menus.draw_pause(surface, self.confirm_quit, self.confirm_selection)


class GameOverState(State):
    """Fim de run. Volta ao SEGUNDO menu, nunca ao título nem aos saves.

    O botão de reiniciar não reinicia a run aqui: ele leva à seleção de
    personagem, e é o MenuState que cria a run nova ao confirmar.
    """

    def handle_events(self, events):
        restart_rect = menus.gameover_restart_button_rect()
        menu_rect = menus.gameover_menu_button_rect()
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                    pygame.K_SPACE,
                ):
                    self._back_to_character_menu()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if restart_rect.collidepoint(event.pos):
                    self._back_to_character_menu()
                elif menu_rect.collidepoint(event.pos):
                    self.manager.change_state(GameState.TITLE)

    def _back_to_character_menu(self):
        """Volta ao segundo menu, preservando o personagem escolhido."""
        self.manager.change_state(GameState.MENU)

    def update(self, dt):
        pass

    def draw(self, surface):
        menus.draw_game_over(surface, self.manager.run_stats)


class StateManager:
    def __init__(self, game):
        self.game = game
        # Personagem escolhido no menu. Vive aqui para sobreviver ao reset da
        # run e ao retorno ao segundo menu depois de um game over.
        self.selected_character = menus.DEFAULT_CHARACTER
        # Save aberto (índice 0..5) ou None quando nenhum foi escolhido ainda.
        self.active_save = None
        self.states = {
            GameState.TITLE: TitleState(game, self),
            GameState.SETTINGS: SettingsState(game, self),
            GameState.CREDITS: CreditsState(game, self),
            GameState.SAVE_SELECT: SaveSelectState(game, self),
            GameState.TUTORIAL: TutorialState(game, self),
            GameState.MENU: MenuState(game, self),
            GameState.PLAYING: PlayingState(game, self),
            GameState.PAUSED: PausedState(game, self),
            GameState.GAME_OVER: GameOverState(game, self),
        }
        self.current = GameState.TITLE
        # A ÚNICA flag que encerra o programa. Só o TitleState a liga.
        self.should_quit = False
        self.run_stats = None

    @property
    def state(self):
        return self.states[self.current]

    def change_state(self, new_state):
        """Troca de estado e prepara o destino quando ele precisa.

        Só o TUTORIAL precisa de preparação: a fase é reiniciada a cada entrada,
        para que o jogador sempre comece no quarto. Sem isso, voltar ao tutorial
        retomaria a sala onde ele parou na última vez.

        Mudar de estado NUNCA liga `should_quit`. Se algum dia for preciso sair
        do programa a partir de outro ponto, a decisão tem de ser explícita —
        não um efeito colateral de navegar.
        """
        self.current = new_state
        if new_state is GameState.TUTORIAL:
            self.states[GameState.TUTORIAL].restart()

    # ------------------------------------------------------------------
    # Recarga ao vivo
    # ------------------------------------------------------------------
    def live_reload(self):
        """Recarga ao vivo do estado atual.

        Se o estado sabe se reconstruir (TutorialState sabe), ele faz o trabalho
        e devolve (recarregados, falhas). Se não sabe, a recarga fica só nos
        módulos de dados — o que já atualiza settings e balance para qualquer
        estado, porque o projeto acessa tudo como `settings.X` e `balance.X`.
        """
        handler = getattr(self.state, "live_reload", None)
        if callable(handler):
            return handler()
        return live_reload.reload_data_modules()

    # ------------------------------------------------------------------
    # Saves
    # ------------------------------------------------------------------
    def activate_save(self, index):
        """Torna um slot o save ativo e carrega o que ele guarda.

        O personagem gravado no save vira a seleção inicial do menu — assim o
        aluno continua com o personagem que escolheu da última vez.
        """
        self.active_save = index
        entry = save_manager.get(index)
        if entry is not None:
            self.selected_character = entry.get(
                "character", menus.DEFAULT_CHARACTER
            )

    def ensure_save(self):
        """Garante um save ativo. Usado pelo menu antes de iniciar a run."""
        if self.active_save is not None:
            return self.active_save
        index = save_manager.first_empty()
        if index is None:
            self.activate_save(0)
            return self.active_save
        save_manager.create(index, self.selected_character)
        self.activate_save(index)
        return self.active_save

    def tutorial_pending(self):
        """True quando o save ativo ainda não viu o tutorial."""
        if not settings.TUTORIAL_ENABLED:
            return False
        if self.active_save is None:
            return False
        return save_manager.needs_tutorial(self.active_save)

    def mark_tutorial_seen(self):
        """Grava a marca de tutorial visto no save ativo."""
        if self.active_save is not None:
            save_manager.mark_tutorial_seen(self.active_save)

    def persist_character(self, character):
        """Guarda o personagem escolhido no save ativo."""
        if self.active_save is not None:
            save_manager.set_character(self.active_save, character)

    def record_run(self, stats):
        """Grava o resumo da run encerrada no save ativo."""
        if self.active_save is not None:
            save_manager.record_run(self.active_save, stats)

    # ------------------------------------------------------------------
    # Loop
    # ------------------------------------------------------------------
    def handle_events(self, events):
        self.state.handle_events(events)

    def update(self, dt):
        self.state.update(dt)

    def draw(self, surface):
        self.state.draw(surface)