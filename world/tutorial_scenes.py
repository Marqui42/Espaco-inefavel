"""
world/tutorial_scenes.py
Dados da FASE TUTORIAL: a sequência de cenas da casa até o ônibus.

POR QUE OS DADOS FICAM FORA DO CÓDIGO
Cada cena é uma sala desenhada de fundo inteiro (1280x720) com uma ÁREA
CAMINHÁVEL e uma ou duas PORTAS. Como as áreas dependem da arte — onde é chão,
onde é parede, onde fica a porta —, elas precisam ser ajustáveis sem tocar na
lógica. Aqui ficam só os retângulos; a mecânica está em core/tutorial_phase.py.

COMO CALIBRAR
Rode a fase, aperte F1 e o jogo desenha, por cima do fundo:
  - a área caminhável (verde): o retângulo onde o personagem pode pisar;
  - cada porta (amarelo): encostar nela troca de cena;
  - a zona final (vermelho): só existe no ônibus, e encerra a fase.
Mexa nos números até os retângulos coincidirem com o chão e as portas da arte.

UNIDADES
Tudo em coordenadas LÓGICAS (1280x720), as mesmas do resto do jogo. Com
TUTORIAL_BG_FILL_MODE = "height", a arte é centralizada e o que sobra na
horizontal é PRETO — então `walkable` deve ficar DENTRO da faixa da arte, nunca
sobre a margem preta.

O caso do quarto: a arte é 156x156, vira 720x720 e ocupa x de 280 a 1000. Por
isso o chão começa em 280 e termina em 1000, e não em 250/1030 como antes.

AS SEIS CENAS, NA ORDEM
    0. quarto     -> porta para o corredor
    1. corredor   -> porta para a escada
    2. escada     -> porta para a cozinha
    3. cozinha    -> porta para a rua
    4. rua        -> porta para o ônibus
    5. ônibus     -> SEM porta: a zona final encerra a fase

CADA CENA TEM
  key         identificador curto (usado no relatório de depuração)
  title       nome exibido no placeholder e na narração opcional
  background  nomes de arquivo candidatos, em ordem de preferência. O primeiro
              que existir é usado; se nenhum existir, desenha o placeholder.
  floor/wall  cores do placeholder (chão e parede)
  spawn       (x, y) onde o personagem nasce ao entrar na cena
  walkable    pygame.Rect da área em que ele pode andar
  obstacles   retângulos de mobília que também bloqueiam (podem ficar vazios)
  narration   linhas de texto do rodapé
  doors       portas: rect, target (índice da cena) e, opcionalmente, spawn
              (onde nascer na cena nova). Sem "spawn", usa o spawn da cena.
  finish      SÓ no ônibus: rect + hint. Encostar encerra a fase.
"""

import pygame

from config import settings


def _r(x, y, w, h):
    """Atalho para criar um Rect. Deixa as tabelas abaixo legíveis."""
    return pygame.Rect(x, y, w, h)


def build_scenes():
    """Devolve a lista das seis cenas, na ordem do percurso.

    Função (e não constante) porque pygame.Rect é mutável: cada chamada cria
    retângulos novos, então uma fase reiniciada nunca herda retângulos mexidos
    por outro lugar do código.
    """
    return [
        # ------------------------------------------------------------------
        # 0. QUARTO — arte 156x156, desenhada em 720x720 centro (x 280..1000)
        # ------------------------------------------------------------------
        {
            "key": "quarto",
            "title": "Quarto",
            "background": (
                "quarto.png",
                "tutorial_quarto.png",
                "bedroom.png",
            ),
            "floor": (92, 74, 68),
            "wall": (48, 38, 40),
            "spawn": (640, 500),
            "walkable": _r(428, 300, 425, 270),
            "obstacles": (
                _r(652, 300, 64, 55),     # cama
                _r(782, 300, 70, 50),     # cadeira
                _r(428, 300, 185, 30),    # armario
            ),
            "narration": (
                "O despertador toca. É dia de prova.",
                "Atravesse o quarto e saia pela porta.",
            ),
            "doors": (
                {
                    "rect": _r(400, 326, 30, 150),
                    "target": 1,
                    "hint": "descer para o corredor",
                },
            ),
        },
        # ------------------------------------------------------------------
        # 1. CORREDOR
        # ------------------------------------------------------------------
        {
            "key": "corredor",
            "title": "Corredor",
            "background": (
                "corredor.png",
                "tutorial_corredor.png",
                "hallway.png",
            ),
            "floor": (86, 80, 76),
            "wall": (44, 40, 42),
            "spawn": (980, 450),
            "walkable": _r(140, 300, 1000, 300),
            "obstacles": (),
            "narration": (
                "O corredor está escuro. A casa ainda dorme.",
            ),
            "doors": (
                {
                    "rect": _r(140, 420, 90, 100),
                    "target": 2,
                    "hint": "descer a escada",
                },
            ),
        },
        # ------------------------------------------------------------------
        # 2. ESCADA
        # ------------------------------------------------------------------
        {
            "key": "escada",
            "title": "Escada",
            "background": (
                "escada.png",
                "tutorial_escada.png",
                "stairs.png",
            ),
            "floor": (78, 70, 66),
            "wall": (40, 34, 36),
            "spawn": (640, 350),
            "walkable": _r(500, 300, 280, 300),
            "obstacles": (),
            "narration": (
                "Degrau por degrau. Não corra: a mochila pesa.",
            ),
            "doors": (
                {
                    "rect": _r(560, 556, 160, 44),
                    "target": 3,
                    "hint": "entrar na cozinha",
                },
            ),
        },
        # ------------------------------------------------------------------
        # 3. COZINHA
        # ------------------------------------------------------------------
        {
            "key": "cozinha",
            "title": "Cozinha",
            "background": (
                "cozinha.png",
                "tutorial_cozinha.png",
                "kitchen.png",
            ),
            "floor": (96, 88, 80),
            "wall": (52, 46, 46),
            "spawn": (640, 470),
            "walkable": _r(200, 320, 880, 280),
            "obstacles": (
                _r(200, 320, 880, 70),     # bancada ao longo da parede
            ),
            "narration": (
                "A cozinha cheira a café. Ninguém acordou para se despedir.",
            ),
            "doors": (
                {
                    "rect": _r(950, 540, 110, 44),
                    "target": 4,
                    "hint": "sair para a rua",
                },
            ),
        },
        # ------------------------------------------------------------------
        # 4. RUA
        # ------------------------------------------------------------------
        {
            "key": "rua",
            "title": "Rua",
            "background": (
                "rua.png",
                "tutorial_rua.png",
                "street.png",
            ),
            "floor": (70, 74, 86),
            "wall": (34, 38, 50),
            "spawn": (200, 460),
            "walkable": _r(120, 300, 1040, 320),
            "obstacles": (),
            "narration": (
                "O ponto fica na esquina. O ônibus passa às sete.",
            ),
            "doors": (
                {
                    "rect": _r(980, 420, 160, 80),
                    "target": 5,
                    "hint": "subir no ônibus",
                },
            ),
        },
        # ------------------------------------------------------------------
        # 5. ÔNIBUS (última cena)
        # ------------------------------------------------------------------
        {
            "key": "onibus",
            "title": "Ônibus",
            "background": (
                "onibus.png",
                "tutorial_onibus.png",
                "bus.png",
            ),
            "floor": (58, 62, 74),
            "wall": (30, 34, 44),
            "spawn": (400, 470),
            "walkable": _r(300, 340, 680, 260),
            "obstacles": (),
            "narration": (
                "O ônibus parte. A janela embaça e o mundo passa rápido demais.",
                "Alguma coisa vai acontecer antes de você chegar.",
            ),
            "doors": (),
            "finish": {
                "rect": _r(760, 430, 160, 90),
                "hint": "sentar",
            },
        },
    ]


def scene_count():
    """Quantidade de cenas da fase."""
    return len(build_scenes())