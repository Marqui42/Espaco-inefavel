"""
world/tutorial_scenes.py
Dados da FASE TUTORIAL: a sequência de cenas da casa até o ônibus.

POR QUE OS DADOS FICAM FORA DO CÓDIGO
Cada cena é uma sala desenhada de fundo inteiro (1280x720) com uma ÁREA
CAMINHÁVEL e PORTAS. Como as áreas dependem da arte — onde é chão, onde é
parede, onde fica a porta —, elas precisam ser ajustáveis sem tocar na lógica.
Aqui ficam só os retângulos; a mecânica está em core/tutorial_phase.py.

COMO CALIBRAR
Rode a fase, aperte F1 e o jogo desenha, por cima do fundo:
  - a área caminhável (verde): o retângulo onde o personagem pode pisar;
  - a porta de IDA (amarelo): encostar nela avança a cena;
  - a porta de VOLTA (ciano): encostar nela retorna à cena anterior;
  - a zona final (vermelho): só existe no ônibus, e encerra a fase;
  - as SOBREPOSIÇÕES (magenta): telhado, copa de árvore e afins.
Mexa nos números até os retângulos coincidirem com o chão e as portas da arte.

UNIDADES
Tudo em coordenadas LÓGICAS (1280x720), as mesmas do resto do jogo. Com
TUTORIAL_BG_FILL_MODE = "height", a arte é centralizada e o que sobra na
horizontal é PRETO — então `walkable` deve ficar DENTRO da faixa da arte, nunca
sobre a margem preta.

O caso do quarto: a arte é 156x156, vira 720x720 e ocupa x de 280 a 1000.

--------------------------------------------------------------------------
DUAS PORTAS POR CENA: IDA E VOLTA
--------------------------------------------------------------------------
A fase não é um trilho de mão única. Cada cena a partir do CORREDOR tem DUAS
portas:

    porta de IDA   -> avança para a cena seguinte (amarelo no F1)
    porta de VOLTA -> retorna à cena anterior (ciano no F1)

O QUARTO NÃO TEM PORTA DE VOLTA, e isso é proposital: é a primeira cena da
história, não existe nada atrás dele. Voltar dali levaria ao nada ou a um menu,
e a fase é justamente sem menu.

ORDEM IMPORTA: a porta de IDA é SEMPRE A PRIMEIRA da tupla "doors". O código
usa doors[0] para montar a dica do rodapé ("Siga em frente para..."), então
inverter a ordem faria a dica apontar para trás.

ONDE A PORTA DE VOLTA FICA
Idealmente centrada no `spawn` da própria cena — o ponto onde o personagem
aparece quando chega. Nem todas estão: a do corredor, por exemplo, foi movida
para a borda direita (x 1130) porque é ali que existe a soleira na arte.

Para a porta não disparar no instante da chegada, existe a TRAVA DE ENTRADA em
core/tutorial_phase.py: ao trocar de cena, todas as saídas ficam inertes até o
personagem SAIR de todos os retângulos. Sem a trava, nascer dentro da porta
significaria voltar na hora, em pingue-pongue infinito.

O `spawn` de cada porta de VOLTA aponta para um ponto LIVRE e FORA das portas
da cena de destino — assim voltar parece atravessar a mesma porta ao contrário,
sem reentrar nela e sem cair dentro de um obstáculo.

--------------------------------------------------------------------------
SOBREPOSIÇÕES (OVERLAYS): ARTE QUE FICA POR CIMA DO PERSONAGEM
--------------------------------------------------------------------------
Telhado e copa de árvore existem para o Caleb passar POR TRÁS. Por isso não são
fundo nem obstáculo: são uma camada desenhada DEPOIS do personagem.

CADA SOBREPOSIÇÃO TEM
  images   nomes de arquivo candidatos, em ordem de preferência
  topleft  canto superior esquerdo na tela (padrão (0, 0))
  center   alternativa a topleft: centro na tela
  scale    MULTIPLICADOR sobre o fator do FUNDO da cena (padrão
           settings.TUTORIAL_OVERLAY_SCALE = 1.0 = proporção da arte).
           Use 0.5 para metade, 1.5 para uma vez e meia.
  size     (largura, altura) explícitos. SÓ use se quiser forçar o tamanho;
           distorce a arte se a proporção não bater.

O fator vem do FUNDO de propósito: cada cena tem o seu (720 / altura nativa da
arte), então a sobreposição nasce sempre na mesma proporção do cenário em que
está apoiada. Um fator absoluto copiado de outra cena amplia demais e o telhado
cobre a tela — foi exatamente o que aconteceu quando o valor era fixo em 4.615.

Nenhuma sobreposição bloqueia passagem — são puramente visuais. A árvore da rua,
por exemplo, tem a copa por cima e a colisão do tronco em `obstacles`.

--------------------------------------------------------------------------
OBSTÁCULOS CIRCULARES (circles)
--------------------------------------------------------------------------
`obstacles` são RETÂNGULOS; `circles` são CÍRCULOS, no formato
(centro_x, centro_y, RAIO) — raio, não diâmetro. Um tronco de 60 px de largura
tem raio 30.

A escolha é pela ARTE. Um tronco redondo dentro de uma caixa bloqueia os quatro
cantos vazios e o personagem para no ar; com círculo, ele encosta onde o desenho
termina. O corpo do Caleb também é um círculo (settings.TUTORIAL_PLAYER_RADIUS),
e a colisão entre dois círculos é a SOMA dos raios.

Nas cenas abaixo `circles` está vazio. Para converter um obstáculo, meça o
diâmetro na arte com o F1 ligado, divida por 2, ponha a tupla em `circles` e
APAGUE o retângulo correspondente de `obstacles` — deixar os dois bloqueia em
dobro.

AS SEIS CENAS, NA ORDEM
    0. quarto     -> ida: corredor
    1. corredor   -> ida: escada    | volta: quarto
    2. escada     -> ida: cozinha   | volta: corredor
    3. cozinha    -> ida: rua       | volta: escada
    4. rua        -> ida: ônibus    | volta: cozinha | telhado + copa
    5. ônibus     -> volta: rua     | SEM ida: a zona final encerra a fase

CADA CENA TEM
  key         identificador curto (usado no relatório de depuração)
  title       nome exibido no placeholder e na narração opcional
  background  nomes de arquivo candidatos para o FUNDO, em ordem de preferência
  floor/wall  cores do placeholder (chão e parede)
  spawn       (x, y) onde o personagem nasce ao entrar na cena
  walkable    pygame.Rect da área em que ele pode andar
  obstacles   retângulos que bloqueiam (podem ficar vazios)
  circles     círculos que bloqueiam: (centro_x, centro_y, raio)
  overlays    arte desenhada POR CIMA do personagem (pode ficar vazia)
  narration   linhas de texto do rodapé
  doors       portas, em ordem. CADA PORTA TEM:
                rect    retângulo da soleira
                target  índice da cena de destino
                hint    texto da dica
                spawn   onde nascer na cena de destino (opcional)
                back    True na porta de volta (só muda a COR no F1; a
                        mecânica é idêntica à da ida)
  finish      SÓ no ônibus: rect + hint. Encostar encerra a fase.
"""

import pygame

from config import settings


def _r(x, y, w, h):
    """Atalho para criar um Rect. Deixa as tabelas abaixo legíveis."""
    return pygame.Rect(x, y, w, h)


def _c(x, y, radius):
    """Atalho para um círculo de colisão: (centro_x, centro_y, RAIO).

    O terceiro número é o RAIO, não o diâmetro. Um tronco de 60 px de largura
    tem raio 30 — confundir os dois dobra a área sólida.
    """
    return (x, y, radius)


def build_scenes():
    """Devolve a lista das seis cenas, na ordem do percurso.

    Função (e não constante) porque pygame.Rect é mutável: cada chamada cria
    retângulos novos, então uma fase reiniciada nunca herda retângulos mexidos
    por outro lugar do código.
    """
    return [
        # ------------------------------------------------------------------
        # 0. QUARTO — arte 156x156, desenhada em 720x720 centro (x 280..1000)
        #
        # SEM PORTA DE VOLTA: é a primeira cena da fase, não há para onde
        # retornar. Todas as medidas abaixo estão calibradas na arte e não
        # devem ser alteradas sem conferir o F1.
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
            "circles": (),
            "overlays": (),
            "narration": (
                "O despertador toca. É dia de prova.",
                "Atravesse o quarto e saia pela porta.",
            ),
            "doors": (
                # IDA — a primeira porta é SEMPRE a de ida (doors[0] alimenta a
                # dica do rodapé).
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
            "circles": (),
            "overlays": (),
            "narration": (
                "O corredor está escuro. A casa ainda dorme.",
            ),
            "doors": (
                # IDA
                {
                    "rect": _r(140, 400, 90, 100),
                    "target": 2,
                    "hint": "descer a escada",
                },
                # VOLTA — na borda direita, onde fica a soleira na arte. O spawn
                # em (490, 400) põe o jogador ao lado da porta de ida do quarto,
                # livre e fora dela.
                {
                    "rect": _r(1130, 400, 30, 100),
                    "target": 0,
                    "hint": "voltar para o quarto",
                    "spawn": (490, 400),
                    "back": True,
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
            "circles": (),
            "overlays": (),
            "narration": (
                "Degrau por degrau. Não corra: a mochila pesa.",
            ),
            "doors": (
                # IDA
                {
                    "rect": _r(560, 556, 160, 44),
                    "target": 3,
                    "hint": "entrar na cozinha",
                },
                # VOLTA — centrada no spawn (640, 350): o jogador nasce dentro
                # dela, e é a trava de entrada que impede o retorno imediato.
                {
                    "rect": _r(590, 300, 100, 100),
                    "target": 1,
                    "hint": "voltar para o corredor",
                    "spawn": (300, 460),
                    "back": True,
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
            "circles": (),
            "overlays": (),
            "narration": (
                "A cozinha cheira a café. Ninguém acordou para se despedir.",
            ),
            "doors": (
                # IDA
                {
                    "rect": _r(950, 540, 110, 44),
                    "target": 4,
                    "hint": "sair para a rua",
                },
                # VOLTA — começa em y=400 porque a bancada ocupa y320..390;
                # acima disso o corpo não passa.
                {
                    "rect": _r(590, 400, 100, 100),
                    "target": 2,
                    "hint": "voltar para a escada",
                    "spawn": (640, 500),
                    "back": True,
                },
            ),
        },
        # ------------------------------------------------------------------
        # 4. RUA
        #
        # SPAWN: (330, 460) — dentro da calçada (o walkable começa em x=280),
        # à esquerda da cerca (x≈553) e longe da porta do ônibus.
        #
        # TELHADO E COPA: em "overlays", a camada desenhada POR CIMA do
        # personagem. Sem "scale" aqui, os dois usam o FATOR DO FUNDO da rua
        # multiplicado por settings.TUTORIAL_OVERLAY_SCALE (1.0). É o que
        # garante a mesma proporção da arte de trás.
        #
        # As posições abaixo ((759, 218) e (617, 347)) são as que você calibrou
        # com o F1. Se o telhado ou a copa precisarem crescer ou encolher,
        # acrescente "scale": 0.5 (metade) ou 1.5 (uma vez e meia) na entrada
        # correspondente, sem mexer no `topleft`.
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
            "spawn": (330, 460),
            "walkable": _r(280, 0, 720, 800),
            "obstacles": (
                _r(555, 212, 50, 5),       # Cerca de cima
                _r(605, 211, 90, 5),
                _r(695, 209, 85, 5),
                _r(780, 208, 90, 5),
                _r(870, 206, 88, 5),
                _r(958, 204, 40, 5),
                _r(555, 211, 5, 40),       # Cerquinha
                _r(555, 341, 5, 55),       # Mais Cerquinha
                _r(553, 396, 5, 62),
                _r(552, 545, 5, 88),       # Mais Cerquinha
                _r(553, 630, 5, 23),
                _r(553, 648, 81, 5),       # Cerca de baixo
                _r(633, 647, 160, 5),
                _r(792, 646, 160, 5),
                _r(948, 645, 40, 5),
                _r(987, 646, 10, 5),
                _r(765, 376, 237, 190),
                _r(772, 210, 230, 165),
                _r(652, 421, 33, 25),
            ),
            "circles": (
                _c(668, 423, 16.5),
                _c(668, 453, 18),

            ),
            "overlays": (
                # TELHADO — cobre a parte de cima da rua. `topleft` posiciona o
                # canto superior esquerdo; ajuste com F1 ligado (o retângulo
                # magenta mostra exatamente onde ele caiu).
                {
                    "images": ("telhado.png", "tutorial_telhado.png"),
                    "topleft": (759, 218),
                },
                # COPA DA ÁRVORE — por cima do tronco, cuja colisão está em
                # `obstacles` (_r(772, 210, 230, 165)).
                {
                    "images": ("copa.png", "tutorial_copa.png"),
                    "topleft": (617, 347),
                },
            ),
            "narration": (
                "O ponto fica na esquina. O ônibus passa às sete.",
            ),
            "doors": (
                # IDA
                {
                    "rect": _r(380, 420, 160, 80),
                    "target": 5,
                    "hint": "subir no ônibus",
                },
                # VOLTA — descer do ônibus recoloca (350, 460): à esquerda da
                # porta do ônibus (que começa em x=380), fora dela, e fora de
                # qualquer obstáculo.
                {
                    "rect": _r(760, 450, 10, 100),
                    "target": 3,
                    "hint": "voltar para a cozinha",
                    "spawn": (350, 460),
                    "back": True,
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
            "circles": (),
            "overlays": (),
            "narration": (
                "O ônibus parte. A janela embaça e o mundo passa rápido demais.",
                "Alguma coisa vai acontecer antes de você chegar.",
            ),
            "doors": (
                # SÓ VOLTA: não existe cena depois do ônibus. doors[0] aqui é a
                # volta, mas a dica do rodapé não usa ela — a `finish` tem
                # prioridade em _exit_hint().
                {
                    "rect": _r(350, 420, 100, 100),
                    "target": 4,
                    "hint": "descer do ônibus",
                    "spawn": (350, 460),
                    "back": True,
                },
            ),
            "finish": {
                "rect": _r(760, 430, 160, 90),
                "hint": "sentar",
            },
        },
    ]


def scene_count():
    """Quantidade de cenas da fase."""
    return len(build_scenes())