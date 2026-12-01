"""
Constantes globais do jogo Espaço Inefável: janela, FPS, escala de sprites,
posições fixas, cores, camadas de renderização, caminhos de assets e layout
de UI/telas.

IMPORTANTE: todos os números de *balanceamento* (HP, dano, custos, ondas,
temporizações de gameplay etc.) ficam em config/balance.py. Nada de números
mágicos espalhados pelo código — aqui só cabem configurações estruturais e
de aparência.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Caminhos de assets
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

ASSETS_DIR = BASE_DIR / "assets"

SPRITES_DIR = ASSETS_DIR / "sprites"
AUDIO_DIR = ASSETS_DIR / "audio"
MUSIC_DIR = AUDIO_DIR / "music"
SFX_DIR = AUDIO_DIR / "sfx"
FONTS_DIR = ASSETS_DIR / "fonts"

# Subpastas de sprites
SPRITES_PLAYER = SPRITES_DIR / "player"
SPRITES_ENEMIES = SPRITES_DIR / "enemies"
SPRITES_TOWERS = SPRITES_DIR / "towers"
SPRITES_ROBOT = SPRITES_DIR / "robot"
SPRITES_TIME_MACHINE = SPRITES_DIR / "time_machine"
SPRITES_PROJECTILES = SPRITES_DIR / "projectiles"
SPRITES_DROPS = SPRITES_DIR / "drops"
SPRITES_BENCHES = SPRITES_DIR / "benches"
SPRITES_TILES = SPRITES_DIR / "tiles"
SPRITES_UI = SPRITES_DIR / "ui"

# ---------------------------------------------------------------------------
# Janela e loop
# ---------------------------------------------------------------------------
WINDOW_TITLE = "Espaço Inefável"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720
WINDOW_SIZE = (WINDOW_WIDTH, WINDOW_HEIGHT)

TARGET_FPS = 60

# Limite do delta time para evitar saltos ao arrastar a janela
MAX_DT_SECONDS = 0.1

# ---------------------------------------------------------------------------
# Janela (viewport)
# ---------------------------------------------------------------------------
# O jogo SEMPRE desenha num canvas lógico de WINDOW_SIZE (1280x720). Quem
# amplia esse canvas para a janela é utils/viewport.py, com fator uniforme e
# margem preta quando a proporção não é 16:9. Nenhum modo usa pygame.SCALED:
# essa flag troca o modo de vídeo do SDL e derrubava o jogo no segundo F11.
WINDOW_RESIZABLE = True
WINDOW_START_FULLSCREEN = True   # abre em tela cheia, ocupando o monitor todo
WINDOW_PIXEL_PERFECT = False     # True: escala inteira (pixels uniformes, mais margem)

BACKGROUND_COLOR = (100, 100, 200)  # tom escuro base do espaço

# ---------------------------------------------------------------------------
# Escala de sprites e tiles
# ---------------------------------------------------------------------------
SPRITE_BASE_SIZE = 16          # tamanho base dos sprites em px
SPRITE_SCALE = 2               # fator de escala aplicado
TILE_SIZE = SPRITE_BASE_SIZE * SPRITE_SCALE  # tile efetivo de 32 px

# ---------------------------------------------------------------------------
# Grade do mundo (80x45 tiles de 32 px = 2560x1440 px; a câmera segue o jogador)
# ---------------------------------------------------------------------------
GRID_COLS = 80                                      # colunas de tiles
GRID_ROWS = 45                                      # linhas de tiles
WORLD_WIDTH = GRID_COLS * TILE_SIZE                 # 2560 px
WORLD_HEIGHT = GRID_ROWS * TILE_SIZE                # 1440 px
WORLD_SIZE = (WORLD_WIDTH, WORLD_HEIGHT)

# ---------------------------------------------------------------------------
# Posições do mundo (coordenadas do mundo, não da tela)
# ---------------------------------------------------------------------------
MAP_CENTER = (WORLD_WIDTH // 2, WORLD_HEIGHT // 2)     # (1280, 720)

TIME_MACHINE_POS = MAP_CENTER                          # esfera da máquina do tempo
TIME_MACHINE_NAME = "Máquina do Tempo"

# POSIÇÃO INICIAL DO ROBÔ — é aqui que ela se define.
#   ROBOT_OFFSET_X = distância em px à direita da esfera (eixo X)
#   ROBOT_POS      = posição final. O Y está fixado em 758 (ajuste seu), e não
#                    mais herdado de TIME_MACHINE_POS.
#
# ATENÇÃO: ROBOT_POS é a fonte única da casa do Robô. Mudar daqui move junto
#   - o Robô,
#   - a PLATAFORMA (arte base, arte topo e a elipse de colisão),
#   - o JOGADOR, que nasce a PLAYER_START_OFFSET_Y abaixo.
ROBOT_OFFSET_X = 128
ROBOT_POS = (TIME_MACHINE_POS[0] + ROBOT_OFFSET_X, 758)

# --- Colisão sólida da ESFERA (Máquina do Tempo) -------------------------
# O corpo da esfera FLUTUA: o jogador pode andar atrás dele. Só a BASE é
# sólida, em TRÊS formas independentes, cada uma com ajuste fino próprio.
#
# A base tem, de cima para baixo:
#   1. a TIGELA (elipse larga)    -> SPHERE_BASE_*
#   2. a BOCA da base (trapézio)  -> SPHERE_TRAP_*
#   3. o PÉ da base (elipse)      -> SPHERE_FOOT_*    <-- era trapézio
#
# ---------------------------------------------------------------------------
# 1. ELIPSE (a tigela):
#   SPHERE_BASE_SIZE     = (largura, altura) do oval em px
#   SPHERE_BASE_OFFSET_Y = distância do CENTRO do sprite até o CENTRO do oval
SPHERE_BASE_SIZE = (130, 30)
SPHERE_BASE_OFFSET_Y = 28

# ---------------------------------------------------------------------------
# 2. TRAPÉZIO (boca da base), logo abaixo da elipse:
#   SPHERE_TRAP_SIZE     = (largura do TOPO, largura da BASE, altura) em px
#   SPHERE_TRAP_OFFSET_Y = distância do CENTRO do sprite até o CENTRO do trapézio
SPHERE_TRAP_SIZE = (130, 130, 15)
SPHERE_TRAP_OFFSET_Y = 35

# ---------------------------------------------------------------------------
# 3. ELIPSE DO PÉ (era trapézio, agora elipse)
#
# Por que mudou: o trapézio tinha TRÊS medidas (topo 130, base 30, altura 10) e
# criava um afunilamento em V no pé. Quem encostava pela diagonal escorregava
# por uma aresta reta, e a leitura de "sapata redonda" não batia com a arte.
# Uma elipse tem DUAS medidas, não tem aresta, e o contorno acompanha a tigela.
#
#   SPHERE_FOOT_ELLIPSE_SIZE = (largura, altura) do oval em px
#   SPHERE_FOOT_OFFSET_Y     = distância do CENTRO do sprite até o CENTRO do
#                              oval. Positivo desce.
#
# CALIBRAGEM: a ALTURA é o que decide quanto o pé "afunda" no chão. 14 px dá uma
# sapata fina, que o jogador contorna sem sentir degrau; acima de 20 começa a
# parecer um degrau; abaixo de 8 a elipse fica quase indistinguível da linha.
#
# A LARGURA é mais estreita que a tigela (130) de propósito: o pé fica DENTRO do
# perfil da base. Se igualar a 130, o jogador é empurrado antes de encostar
# visualmente na arte.
SPHERE_FOOT_ELLIPSE_SIZE = (130, 30)
SPHERE_FOOT_OFFSET_Y = 43

# ---------------------------------------------------------------------------
# Cores (tuplas RGB)
# ---------------------------------------------------------------------------
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
YELLOW = (255, 255, 0)
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)
GRAY = (128, 128, 128)
DARK_GRAY = (64, 64, 64)
LIGHT_GRAY = (192, 192, 192)

# ---------------------------------------------------------------------------
# Camadas de renderização (ordem de desenho, do fundo para a frente)
# ---------------------------------------------------------------------------
LAYER_BACKGROUND = 0
LAYER_TILES = 1
LAYER_DROPS = 2
LAYER_TOWERS = 3
LAYER_ENEMIES = 4
LAYER_PLAYER = 5
LAYER_TIME_MACHINE = 6
LAYER_ROBOT = 7
LAYER_PROJECTILES = 8
LAYER_PARTICLES = 9
LAYER_UI = 10

LAYERS = {
    "background": LAYER_BACKGROUND,
    "tiles": LAYER_TILES,
    "drops": LAYER_DROPS,
    "towers": LAYER_TOWERS,
    "enemies": LAYER_ENEMIES,
    "player": LAYER_PLAYER,
    "time_machine": LAYER_TIME_MACHINE,
    "robot": LAYER_ROBOT,
    "projectiles": LAYER_PROJECTILES,
    "particles": LAYER_PARTICLES,
    "ui": LAYER_UI,
}

# ---------------------------------------------------------------------------
# UI e placeholders (layout e aparência das telas)
# ---------------------------------------------------------------------------
FONT_TITLE_SIZE = 56
FONT_BODY_SIZE = 28
FONT_HUD_SIZE = 20
FONT_SMALL_SIZE = 16

CONFIRM_BOX_SIZE = (460, 210)
BUTTON_SIZE = (120, 46)
BUTTON_GAP = 40
MAIN_BUTTON_SIZE = (240, 54)
PLAY_BUTTON_SIZE = (220, 56)

OVERLAY_ALPHA = 160

UI_TEXT = WHITE
UI_HIGHLIGHT = YELLOW
UI_BUTTON_FILL = DARK_GRAY
UI_BUTTON_FILL_SELECTED = GRAY
UI_BUTTON_BORDER = LIGHT_GRAY
UI_OVERLAY_COLOR = BLACK

UI_LINE_WIDTH = 2
UI_BUTTON_RADIUS = 8
UI_BOX_RADIUS = 10

CONFIRM_BUTTON_INSET_Y = 24
CONFIRM_TITLE_INSET_Y = 52

# Placeholders visuais PROVISÓRIOS
PLACEHOLDER_SPHERE_RADIUS = 40     # TODO: substituir pela entidade/sprite da esfera
PLACEHOLDER_ROBOT_SIZE = (48, 48)  # TODO: substituir pela entidade/sprite do robô
PLACEHOLDER_ROBOT_RADIUS = 6       # TODO: substituir pelo sprite real do robô

# ===========================================================================
# MENU INICIAL (tela de título)
# ===========================================================================
TITLE_TEXT = "O ESPAÇO INEFÁVEL"
TITLE_FONT_SIZE = 78
TITLE_TEXT_SHADOW_OFFSET = (4, 4)

# POSIÇÃO E TAMANHO DO TÍTULO
#   TITLE_TEXT_POS         = centro do título. O X é o meio exato da tela.
#   TITLE_SPRITE_SCALE     = multiplicador sobre o tamanho nativo do sprite.
#   TITLE_SPRITE_MAX_WIDTH = teto de largura, em px.
TITLE_TEXT_POS = (WINDOW_WIDTH // 2, 264)
TITLE_SPRITE_SCALE = 3.5
TITLE_SPRITE_MAX_WIDTH = 1240

# Cena de fundo (usada só quando o sprite de fundo NÃO existe)
TITLE_SKY_COLOR = (16, 26, 62)          # azul-marinho do céu
TITLE_CLOUD_COLOR = (78, 104, 170)      # nuvens procedurais — CLARAS de propósito
TITLE_CLOUD_OUTLINE = (24, 36, 78)      # contorno das nuvens procedurais
TITLE_MOON_COLOR = (216, 220, 232)      # lua cheia
TITLE_MOON_HALO_COLOR = (150, 165, 205)
TITLE_MOON_HALO_ALPHA = 60
TITLE_MOON_CENTER = (WINDOW_WIDTH // 2, 198)
TITLE_MOON_RADIUS = 96

# --- NUVENS EM MOVIMENTO CONTÍNUO -------------------------------------
# Duas nuvens atravessam o fundo o tempo todo: uma entra pela ESQUERDA andando
# para a direita, a outra entra pela DIREITA andando para a esquerda.
#
# A NUVEM NUNCA É DISTORCIDA: o sprite é desenhado no tamanho NATIVO do arquivo
# (nuvem.png) multiplicado por `scale`, que é UNIFORME. Não existe par de
# (largura, altura) por camada, justamente para não haver como esticar a arte.
TITLE_CLOUD_ENABLED = True
TITLE_CLOUD_ALWAYS_VISIBLE = True

TITLE_CLOUD_FALLBACK_SIZE = (81, 32)

TITLE_CLOUD_LAYERS = (
    {
        "y": 118,
        "scale": 0.5,
        "speed": 34.0,
        "from_left": True,
        "start": 0.00,
    },
    {
        "y": 372,
        "scale": 0.5,
        "speed": 21.0,
        "from_left": False,
        "start": 0.50,
    },
)

# Menu da base: três itens lado a lado, o selecionado em opacidade cheia.
TITLE_MENU_CENTER_Y = 588
TITLE_MENU_ITEM_GAP = 40
TITLE_MENU_FALLBACK_SIZE = (180, 96)
TITLE_MENU_LABELS = ("JOGAR", "CONFIGURAÇÕES", "CRÉDITOS")
TITLE_MENU_HINT_Y = 690
TITLE_MENU_HINT_TEXT = "< > escolher   |   Enter confirmar   |   ESC sair"

# --- ANIMAÇÃO DE HOVER DOS BOTÕES -------------------------------------
# TAMANHOS CONFERIDOS NOS ARQUIVOS ATUAIS:
#   JOGAR .......... 15 quadros de  90 x 42
#   CONFIGURAÇÕES .. 24 quadros de 196 x 52
#   CRÉDITOS ....... 21 quadros de 127 x 47
TITLE_BUTTON_SHEETS = (
    {"columns": 15, "rows": 1, "frame_size": (90, 42)},     # JOGAR
    {"columns": 24, "rows": 1, "frame_size": (196, 52)},    # CONFIGURAÇÕES
    {"columns": 21, "rows": 1, "frame_size": (127, 47)},    # CRÉDITOS
)

# ESCALA DO BOTÃO — PROPORCIONAL
#   TITLE_BUTTON_SCALE    = multiplicador UNIFORME (largura e altura juntas).
#   TITLE_BUTTON_SCALE_Y  = escala EXTRA só na altura. Fica em 1.0: dobrar um
#                           eixo só estica a arte.
TITLE_BUTTON_SCALE = 2.0
TITLE_BUTTON_SCALE_Y = 1.0
TITLE_BUTTON_HOVER_FPS = 12.0
TITLE_BUTTON_HOVER_LOOP = False
TITLE_BUTTON_UNSELECTED_ALPHA = 165

# ===========================================================================
# SAVES — a aba entre o menu inicial e a seleção de personagem
# ===========================================================================
# O jogo guarda ATÉ SEIS saves independentes. Cada save carrega o personagem
# escolhido, o tutorial (visto ou não) e um resumo de progresso. A run em si
# não é salva: ao sair, o save mantém apenas recordes.
#
# PERSISTÊNCIA: um único arquivo JSON em BASE_DIR/saves/saves.json. Não há
# banco de dados nem dependência nova: json e pathlib são da biblioteca padrão.
# Apagar o arquivo zera os seis slots.
SAVE_SLOT_COUNT = 6
SAVE_DIR = BASE_DIR / "saves"
SAVE_FILE = SAVE_DIR / "saves.json"
SAVE_VERSION = 1

# Personagem atribuído a um save recém-criado, antes de o jogador escolher.
SAVE_DEFAULT_CHARACTER = "caleb"

# Formatação de datas e tempos na tela de saves.
SAVE_DATE_FORMAT = "%d/%m/%Y  %H:%M"
SAVE_TIME_FORMAT = "{horas}h {minutos:02d}min"

# --- Layout da tela de saves -------------------------------------------
SAVE_TITLE_Y = 96
SAVE_SUBTITLE_Y = 144
SAVE_SUBTITLE_TEXT = "Escolha um save para continuar"

SAVE_GRID_COLUMNS = 3
SAVE_GRID_ROWS = 2
SAVE_CARD_SIZE = (340, 176)
SAVE_CARD_GAP_X = 26
SAVE_CARD_GAP_Y = 22
SAVE_GRID_TOP_Y = 210

SAVE_CARD_TITLE_INSET_X = 20
SAVE_CARD_TITLE_INSET_Y = 16
SAVE_CARD_NAME_INSET_Y = 44
SAVE_CARD_STATS_INSET_Y = 82
SAVE_CARD_STATS_SPACING = 26
SAVE_CARD_BORDER_WIDTH = 3
SAVE_CARD_RADIUS = 10

SAVE_OVERLAY_ALPHA = 130   # escurecimento do fundo, para os cartões aparecerem

SAVE_SLOT_LABEL = "SAVE {numero}"
SAVE_EMPTY_LABEL = "Novo jogo"
SAVE_EMPTY_HINT = "Enter cria este save"
SAVE_FULL_HINT = "Del apaga"
SAVE_CONFIRM_DELETE_LABEL = "Apagar?  Enter confirma  |  ESC cancela"

SAVE_STATS_WAVE = "Onda recorde: {valor}"
SAVE_STATS_RUNS = "Runs: {valor}"
SAVE_STATS_TIME = "Tempo total: {valor}"

SAVE_HINT_Y = 662
SAVE_HINT_TEXT = "Setas escolhem  |  Enter abre  |  Del apaga  |  ESC volta"

# ===========================================================================
# TELAS AUXILIARES (Configurações e Créditos)
# ===========================================================================
INFO_TITLE_Y = 116
INFO_PANEL_SIZE = (880, 452)
INFO_PANEL_CENTER_Y = 372
INFO_TEXT_INSET_X = 52
INFO_TEXT_START_INSET_Y = 52
INFO_TEXT_LINE_SPACING = 30
INFO_BACK_BUTTON_SIZE = (200, 52)
INFO_BACK_BUTTON_CENTER_Y = 650
INFO_BACK_LABEL = "Voltar"
INFO_HINT_Y = 690
INFO_HINT_TEXT = "ESC  |  Enter  |  clique em Voltar"

SETTINGS_TITLE = "Configurações"
SETTINGS_LINES = (
    "Controles",
    "",
    "WASD ............... mover",
    "Mouse .............. mirar",
    "Clique esquerdo .... atacar",
    "Espaço ............. dash",
    "E .................. interagir (bancadas e Robô)",
    "TAB ................ Bancada de Armas",
    "B .................. modo construção",
    "7 / 8 / 9 .......... trocar o tipo de torre",
    "Q .................. trocar o slot de arma",
    "F11 ................ tela cheia / janela",
    "F1 ................. depuração (hitboxes)",
    "ESC ................ pausar",
    "",
    "Ajustes de áudio e vídeo ainda não fazem parte da build atual.",
)

CREDITS_TITLE = "Créditos"
CREDITS_LINES = (
    "O ESPAÇO INEFÁVEL",
    "",
    "Uma sobrevivência de ondas no Espaço Inefável.",
    "",
    "Desenvolvimento ..... Python + Pygame",
    "Arte e animação ..... sprites em pixel art",
    "Design de ondas ..... escalonamento por rodada",
    "Personagens ......... Caleb, Eva, Dr. PJ, Irina e Sofia",
    "",
    "Sem multiplayer: cada save é uma nova tentativa.",
)

# ---------------------------------------------------------------------------
# TUTORIAL — exibido quando o save aberto ainda não viu as instruções
# ---------------------------------------------------------------------------
# TUTORIAL_ENABLED = False pula o tutorial por completo, em qualquer save.
# A marca de "já viu" NÃO vive no StateManager: ela é gravada DENTRO do save
# (campo tutorial_seen). Por isso um save novo sempre ensina, mesmo que o
# programa tenha sido fechado e aberto de novo.
TUTORIAL_ENABLED = True
TUTORIAL_TITLE_Y = 104
TUTORIAL_PANEL_SIZE = (900, 392)
TUTORIAL_PANEL_CENTER_Y = 336
TUTORIAL_TEXT_INSET_X = 56
TUTORIAL_TEXT_START_INSET_Y = 56
TUTORIAL_TEXT_LINE_SPACING = 34
TUTORIAL_BUTTON_SIZE = (196, 52)
TUTORIAL_BUTTON_CENTER_Y = 636
TUTORIAL_BUTTON_GAP = 32
TUTORIAL_PAGE_HINT_Y = 596
TUTORIAL_PAGE_HINT_LABEL = "Página {atual} de {total}"
TUTORIAL_BACK_LABEL = "Voltar"
TUTORIAL_NEXT_LABEL = "Continuar"
TUTORIAL_FINISH_LABEL = "Começar"

# --- SOBREPOSIÇÕES (telhado, copa de árvore) ---------------------------
# MULTIPLICADOR sobre o FATOR DO FUNDO da cena, não um fator absoluto.
#
# POR QUE NÃO UM FATOR FIXO: cada cena tem o seu próprio fator de ampliação,
# calculado pelo tamanho NATIVO da arte do fundo (com "height", é
# 720 / altura_nativa). Um valor absoluto copiado do quarto (4.615) só funciona
# no quarto — na rua, cujo fundo tem outra resolução, ele amplia a sobreposição
# demais e o telhado cobre a tela inteira. Era esse o bug.
#
# Com 1.0, a sobreposição é ampliada pelo MESMO fator do fundo: a proporção
# entre telhado, copa e rua fica igual à da arte original, sempre.
#
# Use valores menores para encolher de propósito:
#   1.0  -> proporção da arte (padrão)
#   0.5  -> metade do proporcional
#   0.75 -> três quartos
TUTORIAL_OVERLAY_SCALE = 1

# --- COLISÃO: EMPURRÃO SUAVE -------------------------------------------
# Folga em px que o empurrão deixa entre o corpo e o obstáculo. Sem ela, o
# personagem fica EXATAMENTE na borda e dois empurrões opostos (parede + quina)
# podem oscilar 1 px a cada frame. 0.5 é invisível e mata a oscilação.
TUTORIAL_COLLISION_SKIN = 0.5

# Quantas vezes reaplicar o empurrão por frame. Mais de uma passada é
# necessário quando o personagem entra num canto formado por dois obstáculos:
# a primeira resolve um, a segunda resolve o outro. 3 é suficiente para os
# cantos desta fase; subir disso não melhora nada visível.
TUTORIAL_COLLISION_ITERATIONS = 3


# --- ANIMAÇÃO FINAL: O ÔNIBUS SAINDO -----------------------------------
# A última cena da fase não é uma sala. Ao encostar na porta do ônibus, a fase
# entra numa CINEMÁTICA de N segundos com a animação do ônibus partindo, e só
# então termina (gravando o tutorial como visto).
#
# Os quatro quadros ficam no campo "ending" da cena da RUA, em
# world/tutorial_scenes.py. Os valores abaixo são o PADRÃO, usados quando a cena
# não define o campo correspondente — o que permite calibrar por cena sem
# duplicar constantes.
TUTORIAL_ENDING_SECONDS = 10.0        # duração total da cinemática
TUTORIAL_ENDING_FPS = 6.0             # quadros por segundo do ciclo do ônibus
TUTORIAL_ENDING_SCALE = 1.0           # multiplicador do fator do FUNDO da cena
TUTORIAL_ENDING_DRIFT_X = 0.0         # px/s de deslocamento horizontal
TUTORIAL_ENDING_FADE_SECONDS = 1.0    # fade para preto no fim

# ---------------------------------------------------------------------------
# Menu de seleção de personagem (T14) — SEGUNDO menu
# ---------------------------------------------------------------------------
MENU_TITLE_Y = 140
MENU_SUBTITLE_Y = 196
MENU_CHARACTER_LABEL_OFFSET_Y = 34
MENU_CHARACTER_CARD_TOP_Y = 252
MENU_CHARACTER_CARD_SIZE = (208, 232)
MENU_CHARACTER_CARD_GAP = 20
MENU_PLAY_BUTTON_Y = 546
MENU_HINT_Y = 626

CARD_PORTRAIT_SIZE = (80, 80)
CARD_PORTRAIT_TOP_INSET_Y = 14

CARD_NAME_TOP_INSET_Y = 108
CARD_NUMBER_INSET_X = 12
CARD_STATS_START_Y = 142
CARD_STATS_LINE_SPACING = 26
CARD_SELECTED_LINE_WIDTH = 3

PAUSE_TITLE_Y = 200
PAUSE_RESUME_BUTTON_Y = 330
PAUSE_MENU_BUTTON_Y = 410
PAUSE_HINT_Y = 640
GAMEOVER_TITLE_Y = 180

# ---------------------------------------------------------------------------
# HUD (posições dos textos)
# ---------------------------------------------------------------------------
HUD_MARGIN_X = 16
HUD_WAVE_Y = 12
HUD_SPHERE_Y = 44
HUD_HINT_Y = 76
HUD_LIVES_Y = 108
HUD_RESPAWN_Y = 132
HUD_PLAYER_HP_Y = 156
HUD_FRAGMENTS_Y = 180
HUD_ESSENCE_Y = 204
HUD_NEXT_WAVE_Y = 228
HUD_WEAPON_Y = 252
HUD_ROBOT_Y = 276

HUD_SPHERE_BAR_WIDTH = 220
HUD_SPHERE_BAR_HEIGHT = 8
HUD_SPHERE_BAR_OFFSET_Y = 20
HUD_BAR_BG_COLOR = (20, 20, 20)

HUD_BOTTOM_HINT_Y = 692

# ---------------------------------------------------------------------------
# Fendas (spawn das anomalias nas bordas do mundo)
# ---------------------------------------------------------------------------
FISSURE_SPAWN_POSITIONS = [
    (0, 0),
    (WORLD_WIDTH, 0),
    (0, WORLD_HEIGHT),
    (WORLD_WIDTH, WORLD_HEIGHT),
]  # TODO: provisório (posição final das fendas)
FISSURE_MARKER_RADIUS = 5
FISSURE_MARKER_COLOR = MAGENTA

# ---------------------------------------------------------------------------
# Ambientes (paleta, tiles e fundo por ambiente)
# ---------------------------------------------------------------------------
ENVIRONMENT_PALETTES = (
    {  # ambiente 0 — claro azulado
        "background": (226, 232, 242),
        "floor": (220, 196, 173),
    },
    {  # ambiente 1 — claro rosado
        "background": (244, 230, 226),
        "floor": (222, 200, 194),
    },
    {  # ambiente 2 — claro esverdeado
        "background": (228, 240, 228),
        "floor": (200, 220, 202),
    },
)  # TODO: provisório (paleta final)

# ---------------------------------------------------------------------------
# Câmera (tremor de tela — aparência, não balanceamento)
# ---------------------------------------------------------------------------
SHAKE_INTENSITY_PX = 4.0        # TODO: provisório
SHAKE_DURATION_SECONDS = 0.2    # TODO: provisório

SHAKE_PLAYER_HIT_MULTIPLIER = 1.0
SHAKE_SPHERE_HIT_MULTIPLIER = 0.6
SHAKE_TOWER_DESTROYED_MULTIPLIER = 1.4
SHAKE_BOSS_SPAWN_MULTIPLIER = 2.0

# ===========================================================================
# ZOOM DA CÂMERA (CTRL + roda do mouse)
# ===========================================================================
# Faixa de ampliação. O mínimo é 1.0 de propósito: com zoom abaixo disso a área
# visível ficaria MAIOR que o mundo (2560x1440), o scroll de borda perderia o
# sentido e apareceria faixa vazia em volta do mapa. Só aproximar mantém a
# regra "o mundo sempre preenche a tela".
#
# ZOOM_STEP = incremento por entalhe da roda. 0.25 dá uma transição suave; em
# zoom fracionário (1.25, 1.5) alguns pixels saem com o dobro do tamanho dos
# vizinhos, porque a ampliação é por vizinho mais próximo. Em zoom inteiro
# (1.0, 2.0, 3.0) os pixels ficam uniformes.
ZOOM_MIN = 1.0
ZOOM_MAX = 3.0
ZOOM_STEP = 0.25


# --- ZOOM INICIAL DA RUN -------------------------------------------------
# Fator com que TODA run começa. Não é o zoom máximo, é o inicial.
#   1.0  = enquadramento nativo (1280x720 visíveis)
#   1.5  = um terço a mais de aproximação
#   2.0  = metade da área visível (640x360)
# O jogador continua podendo mudar com CTRL + roda; isto define só o ponto
# de partida, e é reaplicado a cada run nova.
CAMERA_START_ZOOM = 3

# ---------------------------------------------------------------------------
# Jogador (sprites, placeholder e posição inicial)
# ---------------------------------------------------------------------------
PLAYER_START_OFFSET_Y = 96
PLAYER_START_POS = (1280, 690)

PLAYER_BLINK_FRAME_SECONDS = 0.12

PLACEHOLDER_PLAYER_RADIUS = 12
PLACEHOLDER_PLAYER_COLOR = BLUE
PLACEHOLDER_AIM_LINE_LENGTH = 24
PLACEHOLDER_BLINK_PERIOD_MS = 100
PLACEHOLDER_BLINK_DUTY_CYCLE = 0.5  # TODO: provisório
PLACEHOLDER_COLOR = MAGENTA  # TODO: provisório (cor do sprite faltando)

PLAYER_AIM_LINE_COLOR = (255, 255, 255)
PLAYER_AIM_LINE_ALPHA = 90
PLAYER_AIM_LINE_LENGTH = 18

# ---------------------------------------------------------------------------
# Caixa de stats do game over
# ---------------------------------------------------------------------------
GAMEOVER_STATS_BOX_SIZE = (440, 220)
GAMEOVER_STATS_BOX_CENTER_Y = 305
GAMEOVER_STATS_LINE1_INSET_Y = 36
GAMEOVER_STATS_LINE_SPACING = 24
GAMEOVER_STATS_TEXT_INSET_X = 24
GAMEOVER_RESTART_BUTTON_Y = 460
GAMEOVER_MENU_BUTTON_Y = 535

# ---------------------------------------------------------------------------
# Robô (T6) — interação
# ---------------------------------------------------------------------------
ROBOT_INTERACT_RADIUS = 64  # TODO: provisório

# ---------------------------------------------------------------------------
# Robô coletor (T6) — aparência e colisão
# ---------------------------------------------------------------------------
ROBOT_SHADOW_COLOR = (0, 0, 0)               # TODO: provisório
ROBOT_SHADOW_RADIUS = 9                      # TODO: provisório
ROBOT_SHADOW_ALPHA = 80                      # TODO: provisório
ROBOT_LABEL_OFFSET_Y = 30                    # distância do rótulo até o centro
ROBOT_SEARCH_RADIUS_DEBUG_COLOR = (0, 180, 255)  # TODO: provisório (F1)

ROBOT_SPRITE_BASE_SIZE = (24, 24)
ROBOT_WALK_FRAME_SECONDS = 0.18

ROBOT_COLLIDE_RADIUS = 12

# DESVIO OBRIGATÓRIO NA REPULSÃO (ver systems/collision.py).
ROBOT_DEFLECTION_MIN_DEGREES = 30.0

# --- Plataforma do Robô (base de retorno) ------------------------------
ROBOT_PLATFORM_SIZE = (64, 64)
ROBOT_PLATFORM_OFFSET_Y = 0

ROBOT_PLATFORM_TOP_SIZE = (64, 64)
ROBOT_PLATFORM_TOP_OFFSET_Y = -1

# COLISÃO: ELIPSE achatada no pé da plataforma.
#   ROBOT_PLATFORM_COLLIDE_SIZE     = (largura, altura) da elipse em px
#   ROBOT_PLATFORM_COLLIDE_OFFSET_Y = deslocamento vertical do centro da elipse
ROBOT_PLATFORM_COLLIDE_SIZE = (52, 22)
ROBOT_PLATFORM_COLLIDE_OFFSET_Y = 0

# ---------------------------------------------------------------------------
# Esfera (T6) — cores por estágio visual
# ---------------------------------------------------------------------------
SPHERE_STAGE_COLORS = (CYAN, BLUE, YELLOW, RED)  # TODO: provisório

# ---------------------------------------------------------------------------
# Inimigos (T7/T8) — placeholders e efeito de surgimento
# ---------------------------------------------------------------------------
PLACEHOLDER_ENEMY_RADIUS = 10
PLACEHOLDER_ENEMY_COLOR = RED
SPAWN_EFFECT_SECONDS = 0.5  # TODO: provisório

ENEMY_PLACEHOLDER_COLORS = {
    "soldado_russo_a": (120, 0, 0),
    "soldado_ingles_a": YELLOW,
    "soldado_frances_a": RED,
    "soldado_alemao_a": (255, 140, 0),
    "soldado_italiano_c": (160, 32, 240),
    "robo_vilao": WHITE,
}  # TODO: provisório (cores de placeholder)

ENEMY_PLACEHOLDER_RADII = {
    "soldado_russo_a": 14,
    "soldado_ingles_a": 7,
    "soldado_frances_a": 10,
    "soldado_alemao_a": 9,
    "soldado_italiano_c": 10,
    "robo_vilao": 20,
}  # TODO: provisório (raios de placeholder)

# ---------------------------------------------------------------------------
# Inimigos (T8b) — sombra elíptica
# ---------------------------------------------------------------------------
ENEMY_SHADOW_COLOR = (0, 0, 0)  # TODO: provisório
ENEMY_SHADOW_RADIUS = 10        # TODO: provisório
ENEMY_SHADOW_ALPHA = 90         # TODO: provisório

# ---------------------------------------------------------------------------
# Projéteis (T9) — placeholders até a arte
# ---------------------------------------------------------------------------
PROJECTILE_PLACEHOLDER_COLOR = (255, 200, 0)  # TODO: provisório
PROJECTILE_PLACEHOLDER_RADIUS = 4             # TODO: provisório
DAMAGE_NUMBER_LIFETIME_SECONDS = 0.8          # TODO: provisório
DAMAGE_NUMBER_RISE_SPEED = 30.0               # TODO: provisório
DAMAGE_NUMBER_COLOR = RED                     # TODO: provisório

# ---------------------------------------------------------------------------
# Drops (T10) — placeholders até a arte
# ---------------------------------------------------------------------------
DROP_PLACEHOLDER_RADIUS = 5                         # TODO: provisório
DROP_FRAGMENT_PLACEHOLDER_COLOR = (120, 255, 160)   # TODO: provisório
DROP_ESSENCE_PLACEHOLDER_COLOR = (200, 80, 255)     # TODO: provisório

# ---------------------------------------------------------------------------
# Armas e Bancadas (T12) — cores e layout compartilhados
# ---------------------------------------------------------------------------
PLAYER_PROJECTILE_PLACEHOLDER_COLOR = CYAN  # TODO: provisório (cor do tiro do jogador)

BENCH_ENGINE_OFFSET_X = 128
BENCH_ENGINE_POS = (
    TIME_MACHINE_POS[0] - BENCH_ENGINE_OFFSET_X,
    TIME_MACHINE_POS[1],
)

BENCH_SIZE = (64, 64)
BENCH_SPRITE_OFFSET_Y = 31
BENCH_COLOR = (180, 140, 60)    # cor do placeholder (só aparece sem sprite)

# COLISÃO: dois trapézios independentes.
#   BENCH_TRAP_SIZE      = (largura do TOPO, largura da BASE, altura) em px
#   BENCH_TRAP_OFFSET_Y  = distância do CENTRO da bancada até o CENTRO do trapézio
BENCH_TRAP_SIZE = (40, 6, 10)
BENCH_TRAP_OFFSET_Y = 50

BENCH_TRAP2_SIZE = (20, 40, 30)
BENCH_TRAP2_OFFSET_Y = 30

# --- Tela sobre a Bancada de Engenharia --------------------------------
BENCH_SCREEN_SIZE = (64, 64)
BENCH_SCREEN_OFFSET_Y = 31

# --- Camada de CIMA da esfera (Máquina do Tempo) -----------------------
# SPHERE_TOP_SIZE deve ser IGUAL ao _SPRITE_BASE_SIZE de time_machine.py.
SPHERE_TOP_SIZE = (128, 128)
SPHERE_TOP_OFFSET_Y = 0

BENCH_INTERACT_RADIUS = 64
BENCH_FEEDBACK_SECONDS = 1.5

BENCH_PANEL_SIZE = (560, 380)
BENCH_ROW_HEIGHT = 44
BENCH_ROW_START_Y = 80

# ---------------------------------------------------------------------------
# Depuração de hitboxes (F1)
# ---------------------------------------------------------------------------
HITBOX_DEBUG_COLOR = (0, 255, 0)  # TODO: provisório
HITBOX_DEBUG_LINE_WIDTH = 1
HITBOX_DEBUG_ARC_SEGMENTS = 16    # TODO: provisório

# ---------------------------------------------------------------------------
# Construção de torres (T13) — preview na célula sob o mouse
# ---------------------------------------------------------------------------
BUILD_PREVIEW_COLOR_OK = (0, 200, 0)          # TODO: provisório
BUILD_PREVIEW_COLOR_BLOCKED = (200, 0, 0)     # TODO: provisório
BUILD_PREVIEW_ALPHA = 90                      # TODO: provisório
BUILD_PREVIEW_LINE_WIDTH = 1                  # TODO: provisório

# ===========================================================================
# ZONAS PROIBIDAS DE CONSTRUÇÃO — QUATRO CAMADAS DE AJUSTE
# ===========================================================================
BUILD_ZONE_ROW_SHIFT = 1

BUILD_ZONE_SPHERE_RELEASE = ("bottom", "right")
BUILD_ZONE_ROBOT_RELEASE = ("right",)
BUILD_ZONE_BENCH_RELEASE = ()

BUILD_ZONE_SPHERE_EXTRA_OPEN = (
    (-2, -1),
    (-3, 0),
    (-3, 1),
    (1, -1),
)
BUILD_ZONE_SPHERE_EXTRA_BLOCK = ()

BUILD_ZONE_ROBOT_EXTRA_OPEN = (
    (-1, 1),
    (0, 1),
    (-1, 2),
    (0, 2),
)
BUILD_ZONE_ROBOT_EXTRA_BLOCK = ()

BUILD_ZONE_BENCH_EXTRA_OPEN = ()
BUILD_ZONE_BENCH_EXTRA_BLOCK = ()

BUILD_ZONE_FORCE_OPEN = (
    (-3, 0),
    (-3, 1),
    (3, 1),
    (4, 1),
    (3, 2),
    (4, 2),
)

TOWER_PLACEHOLDER_COLORS = {
    "torreta_de_detritos": (170, 170, 190),
    "besta_de_fenda": (140, 110, 180),
    "totem_estabilizador": (90, 160, 145),
}
TOWER_PLACEHOLDER_INSET = 3   # px de margem dentro do tile

# ---------------------------------------------------------------------------
# Bancada de Engenharia (T13) — painel próprio
# ---------------------------------------------------------------------------
BENCH_ENGINE_PANEL_SIZE = (560, 560)
BENCH_ENGINE_ROW_HEIGHT = 40
BENCH_ENGINE_ROW_START_Y = 96
BENCH_ENGINE_FEEDBACK_INSET_Y = 24

# ---------------------------------------------------------------------------
# Barras de vida (T13c) — sobre entidades e construções
# ---------------------------------------------------------------------------
HEALTH_BAR_WIDTH = 26            # TODO: provisório (largura base, px)
HEALTH_BAR_HEIGHT = 4            # TODO: provisório (altura, px)
HEALTH_BAR_OFFSET_Y = 18         # TODO: provisório
HEALTH_BAR_BOSS_OFFSET_Y = 34    # TODO: provisório (boss é maior)
HEALTH_BAR_BOSS_SCALE = 2.0      # TODO: provisório
HEALTH_BAR_BORDER_WIDTH = 1
HEALTH_BAR_BG_COLOR = (20, 20, 20)
HEALTH_BAR_GOOD_COLOR = (60, 200, 80)   # >= 60% de HP
HEALTH_BAR_WARN_COLOR = (240, 200, 60)  # entre 25% e 60% de HP
HEALTH_BAR_BAD_COLOR = (220, 60, 60)    # < 25% de HP
HEALTH_BAR_BOSS_COLOR = (170, 70, 220)
HEALTH_BAR_TOWER_OFFSET_Y = 26

# ---------------------------------------------------------------------------
# Partículas (T14) — estouros, impactos e poeira
# ---------------------------------------------------------------------------
PARTICLE_MAX = 420
PARTICLE_DEFAULT_GRAVITY = 0.0  # px/s² (0 = sem gravidade, estouro radial)
PARTICLE_ALPHA_STEP = 8         # granularidade do cache de alfa

PARTICLE_DEATH_COUNT = 14
PARTICLE_DEATH_SPEED = (60.0, 190.0)    # px/s
PARTICLE_DEATH_LIFETIME = (0.25, 0.55)  # s
PARTICLE_DEATH_RADIUS = (2, 4)          # px

PARTICLE_TOWER_COUNT = 20
PARTICLE_TOWER_SPEED = (50.0, 170.0)
PARTICLE_TOWER_LIFETIME = (0.35, 0.75)
PARTICLE_TOWER_RADIUS = (2, 5)
PARTICLE_TOWER_COLOR = (200, 170, 90)   # TODO: provisório (cor de detrito)

PARTICLE_PLAYER_HIT_COUNT = 10
PARTICLE_PLAYER_HIT_SPEED = (70.0, 180.0)
PARTICLE_PLAYER_HIT_LIFETIME = (0.2, 0.45)
PARTICLE_PLAYER_HIT_RADIUS = (2, 3)
PARTICLE_PLAYER_HIT_COLOR = (255, 90, 90)  # TODO: provisório

PARTICLE_SPAWN_COUNT = 8
PARTICLE_SPAWN_SPEED = (30.0, 90.0)
PARTICLE_SPAWN_LIFETIME = (0.3, 0.6)
PARTICLE_SPAWN_RADIUS = (1, 3)
PARTICLE_SPAWN_GRAVITY = -60.0          # px/s² (negativo = sobe)
PARTICLE_SPAWN_COLOR = (200, 200, 255)  # TODO: provisório


# --- FASE TUTORIAL JOGÁVEL (da casa ao ônibus) --------------------------
# A fase NÃO tem menu nenhum: o jogador anda com WASD por seis cenas e a fase
# termina sozinha ao sentar no ônibus.
TUTORIAL_PHASE_ENABLED = True

# --- Pastas de arte ----------------------------------------------------
# DUAS pastas diferentes, e é aqui que mora o erro mais comum:
#   TUTORIAL_SCENE_DIR  -> artes das SALAS  (assets/sprites/tutorial/)
#   TUTORIAL_PLAYER_DIR -> artes do CALEB   (assets/sprites/player/)
TUTORIAL_SCENE_DIR = SPRITES_DIR / "tutorial"
TUTORIAL_PLAYER_DIR = SPRITES_PLAYER

# O tutorial é a história do Caleb: ele é FIXO, e o personagem escolhido no
# save é IGNORADO. É a única parte do jogo sem escolha de personagem.
TUTORIAL_CHARACTER = "caleb"

# --- Movimento ---------------------------------------------------------
# Velocidade de caminhada, em px/s. Mais lenta que o combate (200) de
# propósito: o tutorial é para olhar a cena, não para atravessá-la.
TUTORIAL_PLAYER_SPEED = 170.0

# --- COLISÃO: CÍRCULO, NÃO RETÂNGULO -----------------------------------
# O corpo do Caleb é um CÍRCULO de raio TUTORIAL_PLAYER_RADIUS. O raio é o
# número que define onde ele bate na parede:
#   10 = passa em corredor estreito, cola nas paredes
#   14 = equilíbrio (padrão)
#   18 = corpo "gordo", não passa em vão apertado
#
# O raio também ancora o SPRITE: ele é desenhado com o pé no FUNDO do círculo
# (player_y + raio). Consequência prática: aumentar o raio empurra o sprite um
# pouco para cima em relação à parede de baixo, porque o círculo passa a
# ocupar mais espaço na vertical. Se incomodar, compense em
# TUTORIAL_PLAYER_SPRITE_SCALE ou reposicione os `walkable` das cenas.
TUTORIAL_PLAYER_RADIUS = 14
# --- Sprite do Caleb ---------------------------------------------------
# ESCALA UNIFORME sobre o tamanho nativo. NUNCA altura forçada: em pixel art,
# fator aplicado à altura e não à largura estica o personagem.
#
# A CONTA QUE DEFINE O VALOR: sala e personagem têm de ser ampliados pelo MESMO
# fator, senão o Caleb muda de tamanho em relação ao móvel.
#
#   sala  : 156 px nativos -> 720 px na tela   =>  fator 720 / 156 = 4,615
#   Caleb :  16 px nativos -> 16 x 4,615       =>  73,8 px na tela
#
# Com o valor anterior (3), o Caleb ficava em 48 px — 65% do correto. Era isso
# que dava a impressão de personagem pequeno no cenário.
#
# OPÇÕES, em ordem de fidelidade:
#   4.615 -> proporção exata. Fator quebrado faz pixels de 4 e 5 px alternados;
#            em sprite de 16 px isso aparece um pouco.
#   5     -> 80 px, pixels uniformes, 8% maior que o proporcional. Escolha
#            pragmática se o pixel irregular incomodar.
#   4     -> 64 px, pixels uniformes, 13% menor. Volta a parecer pequeno.
TUTORIAL_PLAYER_SPRITE_SCALE = 4.615

# --- Tempo e animação --------------------------------------------------
TUTORIAL_FADE_SECONDS = 0.35
TUTORIAL_WALK_ANIM_FPS = 9.0

# --- Arte da SALA ------------------------------------------------------
#   "height" -> fator único pela altura, centraliza e preenche a sobra com
#               preto. Não deforma. É o modo das artes que não são 16:9.
#   "cover"  -> preenche tudo, cortando o excedente.
#   "fit"    -> cabe inteira, com margem preta em toda a volta.
TUTORIAL_BG_FILL_MODE = "height"

# True arredonda o fator PARA BAIXO: pixels uniformes, ao custo de a arte não
# chegar à altura total.
TUTORIAL_BG_SNAP_INTEGER = False

# --- Narração ----------------------------------------------------------
TUTORIAL_NARRATION_Y = 592
TUTORIAL_NARRATION_MAX_WIDTH = 1000
TUTORIAL_NARRATION_PADDING = 18

# --- Calibração (F1) ---------------------------------------------------
TUTORIAL_DEBUG_COLOR = (0, 255, 0)
TUTORIAL_DEBUG_DOOR_COLOR = (255, 200, 0)
TUTORIAL_DEBUG_FINISH_COLOR = (255, 80, 80)

# ===========================================================================
# RECARREGAR O JOGO (F4 / CTRL+R)
# ===========================================================================
# O atalho substitui o processo inteiro, então TODA alteração de código passa a
# valer: settings, balance, sprite novo, função alterada, arquivo criado.
#
# O QUE SE PERDE: a run em andamento (onda, torres, economia). O save em disco
# não é tocado, então personagem, tutorial e recordes continuam lá.
#
# HOT_RELOAD_ENABLED = False desliga o atalho, para uma apresentação em que
# ninguém deve reiniciar o jogo sem querer.
HOT_RELOAD_ENABLED = True

# --- TUTORIAL: TIRO DE BRINQUEDO ---------------------------------------
# O tutorial ensina a atirar antes de o jogador ver combate de verdade.
# Os valores abaixo são lidos com getattr, então o módulo da fase funciona
# mesmo que este bloco ainda não exista.
TUTORIAL_COMBAT_REQUIRED = True     # False = portas abrem sem cumprir a lição
TUTORIAL_SHOT_SPEED = 900.0         # px/s do projétil
TUTORIAL_SHOT_RADIUS = 5.0          # raio do projétil
TUTORIAL_SHOT_LIFETIME = 1.4        # segundos até o projétil expirar
TUTORIAL_SHOT_COOLDOWN = 0.28       # intervalo mínimo entre cliques
TUTORIAL_TARGET_RADIUS = 22         # raio padrão dos alvos

# --- TELA DE FUNDO DO MENU DE PERSONAGENS --------------------------------
# Caminho direto para a arte. VENCE qualquer busca por nome.
# Use quando quiser garantir qual arquivo é usado, sem depender de palpite.
#
#   MENU_BG_PATH = r"G:\Programas\Espaco_Inefavel_2.0\espaco-inefavel\assets\sprites\ui\tela_fundo_personagens.png"
#
# Deixe None para a busca automática.
MENU_BG_PATH = None

# Nomes procurados quando MENU_BG_PATH é None. A comparação ignora
# maiúsculas, separadores e plural — "tela_fundos_personagens.png" casa com
# "tela_fundo_personagens.png".
MENU_BG_IMAGE_NAMES = ("tela_fundo_personagens.png",)

# Véu escuro sobre a arte.   0 = arte crua   |   90 = leve (padrão)   |   150 = pesado
MENU_BG_DIM_ALPHA = 90

# Opacidade dos cartões.   255 = cartão sólido (visual antigo)   |   225 = deixa a arte aparecer
MENU_CARD_FILL_ALPHA = 225


# --- CINEMÁTICA DE ENTRADA: O COMETA -------------------------------------
# Roda DEPOIS da escolha de personagem e ANTES da run. Quando termina, o
# estado muda para PLAYING.
COMETA_DIR = SPRITES_DIR / "ui" / "cometa"

# 22 quadros: cometa_1.png .. cometa_22.png (a contagem começa em 1).
COMETA_FRAME_COUNT = 22

# Velocidade da animação. 22 quadros a 24 fps = 0,92 s.
COMETA_FPS = 10.0

# Tempo que o ÚLTIMO quadro fica parado antes do dissolve.
COMETA_HOLD_SECONDS = 2.0

# Duração do dissolve, revelando a tela do jogo por baixo.
COMETA_FADE_SECONDS = 1.2

# Fade de entrada do preto, para a cinemática não começar num corte seco.
# 0.0 = aparece de uma vez.
COMETA_FADE_IN_SECONDS = 0.20

# Como cada quadro ocupa a tela:
#   "fit"     arte inteira, com tarja preta nas laterais (padrão)
#   "cover"   preenche a tela, cortando o excedente
#   "stretch" estica para 1280x720, distorce
COMETA_FILL_MODE = "strech"



# --- ARTE DO PAINEL DA BANCADA DE ENGENHARIA ----------------------------
BENCH_ENGINE_PANEL_IMAGE = "bancada_menu.png"
BENCH_ENGINE_PANEL_HEIGHT = 620

# --- GEOMETRIA VERTICAL DAS 8 LINHAS ------------------------------------
# Onde a linha 1 começa (e a altura da faixa "Bancada") e onde a linha 8
# termina, ambos como fração da altura do painel.
BENCH_ENGINE_BODY_TOP_RATIO = 0.235
BENCH_ENGINE_BODY_BOTTOM_RATIO = 0.975

# ESPAÇO ENTRE AS LINHAS, em px na escala final. A arte tem uma faixa clara
# separando cada linha; sem descontar esse espaço, a divisão "altura ÷ 8"
# acumula erro e o texto desce a cada linha.
#   0 = linhas coladas (divisão simples)
#   3 = padrão, cobre a faixa fina da arte
#   6 = se as linhas da arte tiverem separação mais larga
BENCH_ENGINE_ROW_GAP_PX =10

# MARGENS HORIZONTAIS da faixa de cada linha, em px. Recuam o destaque e o
# clique das bordas do painel. Todos os ratios abaixo são medidos a partir
# da faixa já recuada, então mexer aqui move o texto junto.
BENCH_ENGINE_ROW_INSET_LEFT_PX = 20
BENCH_ENGINE_ROW_INSET_RIGHT_PX = 19

# --- HORIZONTAL: BARRA CIANO (nome + custo) ------------------------------
BENCH_ENGINE_TEXT_LEFT_RATIO = 0.095
BENCH_ENGINE_TEXT_RIGHT_RATIO = 0.822
BENCH_ENGINE_COST_RATIO = 0.34

# --- HORIZONTAL: COLUNA ESTREITA DA DIREITA (status) ---------------------
BENCH_ENGINE_STATUS_LEFT_RATIO = 0.850
BENCH_ENGINE_STATUS_RIGHT_RATIO = 0.985

# --- RESPIRO DOS TEXTOS, em px -------------------------------------------
BENCH_ENGINE_LABEL_INSET_PX = 4
BENCH_ENGINE_COST_INSET_PX = 4
BENCH_ENGINE_NUMBER_INSET_PX = 3
BENCH_ENGINE_FRAGMENTS_INSET_PX = 12

# --- CALIBRAGEM ---------------------------------------------------------
# True desenha as zonas por cima da arte:
#   magenta = faixa da linha   ciano = zona do nome
#   amarelo = zona do custo    verde = zona do status
BENCH_ENGINE_DEBUG_GRID = False