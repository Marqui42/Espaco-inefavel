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
  - obstáculos retangulares (verde) e CIRCULARES (ciano);
  - a porta de IDA (amarelo): encostar nela avança a cena;
  - a porta de VOLTA (ciano): encostar nela retorna à cena anterior;
  - as SOBREPOSIÇÕES (magenta): telhado, copa, ônibus parado;
  - a CINEMÁTICA final (magenta): a área do ônibus em movimento.
Um ponto cheio no centro de cada porta marca onde o personagem NASCE ao chegar
por ela.

UNIDADES
Tudo em coordenadas LÓGICAS (1280x720), as mesmas do resto do jogo. Com
TUTORIAL_BG_FILL_MODE = "height", a arte é centralizada e o que sobra na
horizontal é PRETO — então `walkable` deve ficar DENTRO da faixa da arte, nunca
sobre a margem preta.

O caso do quarto: a arte é 156x156, vira 720x720 e ocupa x de 280 a 1000.

--------------------------------------------------------------------------
CINCO CENAS, E A ÚLTIMA NÃO É UMA SALA
--------------------------------------------------------------------------
    0. quarto     -> ida: corredor
    1. corredor   -> ida: escada    | volta: quarto
    2. escada     -> ida: cozinha   | volta: corredor
    3. cozinha    -> ida: rua       | volta: escada
    4. rua        -> ida: CINEMÁTICA do ônibus | volta: cozinha

A antiga cena "ônibus" deixou de existir. Subir no ônibus não troca de sala:
entra na cinemática, o ônibus parte, e a fase termina.

POR QUE A CINEMÁTICA FICA NA RUA, E NÃO NUMA QUINTA CENA SEPARADA
A animação do ônibus partindo acontece NO MESMO CENÁRIO onde ele estava
estacionado. Uma cena separada precisaria repetir o fundo da rua e o telhado, e
as duas cópias sairiam de sincronia na primeira vez que você ajustasse uma. Como
dado da rua, a cinemática herda o fundo, a escala e as sobreposições de graça.

--------------------------------------------------------------------------
A PORTA QUE NÃO TEM DESTINO
--------------------------------------------------------------------------
A porta de ida da rua é declarada assim:

    {"rect": ..., "ending": True, "hint": "pegar o ônibus"}

`"ending": True` significa "não troque de cena: comece a cinemática". O `target`
é omitido de propósito — não existe cena de destino. É a ÚNICA porta da fase sem
`target`, e é isso que a distingue das demais.

O campo `ending` da CENA (com os quadros do ônibus) é outra coisa: é a
configuração da animação. Os dois usam o mesmo nome porque pertencem a dicts
diferentes — a porta diz O QUE acontece, a cena diz COMO.

--------------------------------------------------------------------------
DUAS PORTAS POR CENA: IDA E VOLTA
--------------------------------------------------------------------------
Cada cena a partir do CORREDOR tem DUAS portas: uma avança, outra retorna.

ORDEM IMPORTA: a porta de IDA é SEMPRE A PRIMEIRA da tupla "doors". O código usa
doors[0] para montar a dica do rodapé ("Siga em frente para...").

ONDE A PORTA DE VOLTA FICA
O centro do `rect` dela é o ponto onde o personagem NASCE ao chegar de outra
cena. Por isso a trava de entrada em core/tutorial_phase.py é indispensável: sem
ela, nascer dentro da porta dispararia o retorno no primeiro frame.

--------------------------------------------------------------------------
SOBREPOSIÇÕES (OVERLAYS): ARTE QUE FICA POR CIMA DO PERSONAGEM
--------------------------------------------------------------------------
Telhado, copa de árvore e o ônibus parado existem para o Caleb passar POR TRÁS.
Por isso não são fundo nem obstáculo: são uma camada desenhada DEPOIS do
personagem.

CADA SOBREPOSIÇÃO TEM
  images          nomes de arquivo candidatos, em ordem de preferência
  topleft         canto superior esquerdo na tela (padrão (0, 0))
  center          alternativa a topleft: centro na tela
  scale           MULTIPLICADOR do fator do FUNDO da cena (padrão 1.0)
  size            (largura, altura) explícitos; distorce se a proporção não
                  bater, então prefira `scale`
  hide_on_ending  True esconde a sobreposição durante a cinemática

`hide_on_ending` existe por causa do ônibus: ele fica parado na rua como
sobreposição, e a cinemática desenha o MESMO ônibus em movimento. Sem esconder o
parado, apareceriam dois.

Nenhuma sobreposição bloqueia passagem. Quem bloqueia é `obstacles` ou `circles`.

--------------------------------------------------------------------------
A CINEMÁTICA ("ending")
--------------------------------------------------------------------------
Configuração na cena da rua:

    images    os quadros, na ordem de exibição (onibus_1..4)
    center    centro da animação na tela
    topleft   alternativa a center
    scale     multiplicador do fator do fundo
    fps       quadros por segundo do ciclo
    seconds   duração total
    drift_x   px/s de deslocamento horizontal (0 = parado, só cicla)
    fade      segundos de fade para preto no fim

Os quadros CICLAM: terminado o quarto, volta ao primeiro, até acabar o tempo.

CADA CENA TEM
  key         identificador curto (usado no relatório de depuração)
  title       nome exibido no placeholder e na narração opcional
  background  nomes de arquivo candidatos para o FUNDO, em ordem de preferência
  floor/wall  cores do placeholder (chão e parede)
  spawn       (x, y) de reserva, quando não há porta de chegada
  walkable    pygame.Rect da área em que ele pode andar
  obstacles   retângulos que bloqueiam (podem ficar vazios)
  circles     círculos que bloqueiam: (centro_x, centro_y, RAIO)
  overlays    arte desenhada POR CIMA do personagem (pode ficar vazia)
  ending      SÓ na rua: configuração da cinemática final
  narration   linhas de texto do rodapé
  doors       portas, em ordem. CADA PORTA TEM:
                rect    retângulo da soleira
                target  índice da cena de destino (omitido na porta final)
                ending  True na porta que inicia a cinemática
                hint    texto da dica
                spawn   reserva de posição na cena de destino
                back    True na porta de volta (só muda a COR no F1)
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
    """Devolve a lista das cinco cenas, na ordem do percurso.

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
        # 4. RUA — ÚLTIMA CENA, E ONDE A FASE TERMINA
        #
        # SPAWN: (330, 460) — dentro da calçada (o walkable começa em x=280).
        # Serve só de reserva: chegando de outra cena, o personagem nasce no
        # centro da porta de volta.
        #
        # TRÊS SOBREPOSIÇÕES, todas POR CIMA do personagem:
        #   telhado  — cobre a parte de cima da rua;
        #   copa     — cobre o tronco da árvore (a colisão do tronco está em
        #              `obstacles`, não aqui);
        #   onibus   — o ônibus parado, no ponto onde se embarca.
        #
        # O ÔNIBUS PARADO usa "hide_on_ending": quando a cinemática começa, ele
        # é escondido e a animação assume o mesmo lugar. Sem isso apareceriam
        # dois ônibus sobrepostos.
        #
        # A CINEMÁTICA ("ending") usa os quatro quadros onibus_1..4 ciclando
        # por 10 s, centrados no mesmo ponto do ônibus parado. `drift_x` em 0
        # mantém o ônibus no lugar; ponha um valor positivo (ex.: 140.0) para
        # ele atravessar a tela para a direita enquanto parte.
        #
        # A PORTA DE IDA NÃO TEM "target": ela tem "ending": True. É o que faz
        # a fase entrar na cinemática em vez de trocar de sala.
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

                _r(280, 55, 183, 600)
            ),
            "circles": (
                _c(668, 423, 16.5),
                _c(668, 453, 18),
                _c(455, 175, 25),
                _c(455, 378, 25),
                _c(455, 520, 25),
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
                # ÔNIBUS PARADO — centrado no mesmo ponto do embarque (centro
                # da porta de ida, que é _r(380, 420, 160, 80)). Some quando a
                # cinemática começa.
                {
                    "images": ("onibus.png",),
                    "center": (390, 375),
                    "scale": 0.70,  # ← TAMANHO (multiplicador, não distorce)
                    # "size": (240, 120),      # ← alternativa: pixels exatos, distorce
                    "hide_on_ending": True,
                },
            ),
            # ------------------------------------------------------------------
            # CINEMÁTICA FINAL — o ônibus partindo
            # ------------------------------------------------------------------
            "ending": {
                "images": (
                    "onibus_1.png",
                    "onibus_2.png",
                    "onibus_3.png",
                    "onibus_4.png",
                ),
                "center": (630, 350),
                "scale": 1.0,
                "fps": 6.0,
                "seconds": 10.0,
                "drift_x": 0.0,
                "fade": 1.0,
            },
            "narration": (
                "O ponto fica na esquina. O ônibus passa às sete.",
            ),
            "doors": (
                # IDA / CINEMÁTICA — sem "target": esta porta não leva a outra
                # cena, ela inicia a animação final.
                {
                    "rect": _r(460, 253, 10, 90),
                    "ending": True,
                    "hint": "pegar o ônibus",
                },
                # VOLTA — para a cozinha.
                {
                    "rect": _r(760, 450, 10, 100),
                    "target": 3,
                    "hint": "voltar para a cozinha",
                    "spawn": (350, 460),
                    "back": True,
                },
            ),
        },
    ]


def scene_count():
    """Quantidade de cenas da fase."""
    return len(build_scenes())