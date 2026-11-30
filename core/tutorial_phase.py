"""
core/tutorial_phase.py
FASE TUTORIAL jogável: do quarto até o ônibus, sem nenhum menu.

O QUE ESTE MÓDULO É
Um mini-jogo dentro do jogo: cinco salas em sequência, movimento WASD, colisão
com paredes e mobília, animação de caminhada e de repouso, tiro de brinquedo
com alvos, fade preto na troca de cena, marcador nas saídas, camada de
sobreposição, narração no rodapé, cinemática final e calibração por F1. Não
conhece o StateManager, não conhece save e não desenha HUD de combate — recebe
um personagem, roda, e avisa quando termina.

POR QUE AUTOSSUFICIENTE
A fase não usa Camera nem Player nem WorldMap. As salas têm o tamanho da tela e
não têm scroll; reutilizar a câmera do combate traria o clamp de bordas do mundo
(2560x1440) e a fase passaria a rolar sem motivo.

--------------------------------------------------------------------------
TIRO DE BRINQUEDO: A LIÇÃO DE MIRA
--------------------------------------------------------------------------
O tutorial ensina a atirar antes de o jogador ver combate de verdade. São duas
etapas encadeadas, e a segunda depende da primeira:

    QUARTO    -> encostar no brinquedo equipa a arma (`has_weapon = True`)
    CORREDOR  -> clicar dispara; acertar os quatro alvos libera a saída

NÃO EXISTE INVENTÁRIO: a arma é um booleano. Há uma só, ela não acaba e não
tem munição — o objetivo é ensinar o GESTO (mirar com o mouse, clicar), não
gerenciar recurso.

MIRA: o projétil sai do centro do corpo na direção do mouse. A posição vem de
`viewport.mouse_position()`, que devolve coordenada LÓGICA — a mesma em que esta
fase desenha, porque ela não tem câmera nem zoom.

O PROJÉTIL expira por TEMPO e por SAIR DA ÁREA CAMINHÁVEL. A segunda regra é o
que impede um tiro de atravessar a parede e acertar um alvo do outro lado: o
`walkable` é a sala, e sair dele é sair da sala.

CADÊNCIA: um clique por tiro, com intervalo mínimo
(TUTORIAL_SHOT_COOLDOWN). Segurar o botão não metralha — o gesto ensinado é o
clique deliberado.

A LIÇÃO É OBRIGATÓRIA, E ISSO É UMA ESCOLHA
Duas portas carregam a exigência:
    porta do quarto     -> "requires_weapon": True
    porta do corredor   -> "requires_targets": True

Uma lição opcional é uma lição que a maioria pula. Mas obrigar cria risco de
bloqueio, então há três válvulas:

  1. settings.TUTORIAL_COMBAT_REQUIRED = False desliga as duas exigências de
     uma vez, sem tocar em mais nada;
  2. os alvos são estáticos e não revidam: não existe falha, só demora;
  3. o brinquedo fica a poucos passos do spawn do quarto.

--------------------------------------------------------------------------
ONDE O PERSONAGEM NASCE AO TROCAR DE CENA: A REGRA GEOMÉTRICA
--------------------------------------------------------------------------
A regra NÃO é "cada porta tem um ponto de chegada escrito à mão". É calculada:

    Ao entrar na cena de destino, o personagem nasce no CENTRO DO QUADRADO da
    porta dessa cena cujo `target` aponta de volta para a cena de onde veio.

POR QUE ISSO É MELHOR QUE UM `spawn` FIXO
O par de portas de duas cenas é simétrico por definição: a porta do corredor que
leva ao quarto é o mesmo lugar que a porta do quarto vista do outro lado.
Escrever coordenadas à mão duplica essa informação em dois lugares, e as duas
cópias saem de sincronia na primeira vez que o `rect` de uma porta muda.

QUANDO A REGRA NÃO ENCONTRA PORTA
Só em dois casos: na PRIMEIRA cena (o quarto), que não é alcançada por porta; e
se alguém criar uma cena sem porta de volta. Aí o código cai no `spawn` da porta
que trouxe o jogador e, por último, no `spawn` da própria cena.

A TRAVA DE ENTRADA ganhou importância com isso: o personagem nasce DENTRO do
quadrado da porta, então sem a trava o primeiro frame já dispararia o retorno.

--------------------------------------------------------------------------
COLISÃO: CÍRCULO COM EMPURRÃO, NUNCA BLOQUEIO
--------------------------------------------------------------------------
O corpo do Caleb é um CÍRCULO de raio settings.TUTORIAL_PLAYER_RADIUS.

A regra de resolução é a diferença central deste arquivo:

    ANTES  -> o passo era TESTADO. Se a posição candidata encostasse em algo,
              o passo era DESCARTADO e o personagem ficava parado.
    AGORA  -> o passo é SEMPRE aceito. Se ele terminou dentro de algo, a
              posição é EMPURRADA para fora pela normal do contato.

POR QUE A VERSÃO ANTIGA TRAVAVA
Testar e descartar funciona numa parede alinhada aos eixos, porque o eixo
bloqueado é um só e o outro continua valendo. Mas falha em três situações
concretas desta fase:

  1. quina de móvel (cama, balcão): empurrar na diagonal, os dois eixos são
     recusados e o personagem para no ar;
  2. obstáculo CIRCULAR (tronco, esfera): a tangente não é horizontal nem
     vertical, então os dois eixos são recusados em quase todo o contato;
  3. corredor estreito entre uma cerca e a borda da área: idem.

Com empurrão, a componente do movimento PARALELA à superfície sobrevive. É isso
que o jogador sente como "escorregar" em vez de "bater".

ITERAÇÃO: o empurrão é reaplicado algumas vezes por frame
(settings.TUTORIAL_COLLISION_ITERATIONS). Num canto fechado, resolver um
obstáculo pode empurrar o corpo para dentro do outro; a segunda passada resolve
o segundo.

SUB-PASSO: o deslocamento do frame é dividido em trechos menores que meio raio.
Sem isso, um pico de delta time moveria o corpo mais que o próprio diâmetro e
ele atravessaria uma cerca de 5 px.

O sprite é ancorado no FUNDO do círculo: o pé fica em `player_y + raio`.

--------------------------------------------------------------------------
UM ÚNICO FATOR DE AMPLIAÇÃO POR CENA
--------------------------------------------------------------------------
Fundo, sobreposições e cinemática precisam compartilhar a MESMA unidade de
pixel, senão o telhado fica gigante sobre uma rua pequena.

Por isso o fator de ampliação é calculado UMA vez por cena, em
`_background_factor()`, a partir do tamanho NATIVO da arte do fundo e do modo de
preenchimento (settings.TUTORIAL_BG_FILL_MODE):

    "height" -> factor = 720 / altura_nativa   (com o limite de largura)
    "cover"  -> factor = maior quociente
    "fit"    -> factor = menor quociente

Esse número é usado em três lugares:

  1. no fundo, para ampliar a arte até preencher a tela;
  2. nas SOBREPOSIÇÕES, multiplicado por settings.TUTORIAL_OVERLAY_SCALE;
  3. na CINEMÁTICA, multiplicada pelo `scale` dela.

BUG QUE ISSO CORRIGE
Uma versão anterior usava um fator ABSOLUTO para as sobreposições (4.615),
copiado da arte do quarto (156 -> 720). Funciona no quarto e falha em qualquer
outra cena.

--------------------------------------------------------------------------
A ORDEM DE DESENHO
--------------------------------------------------------------------------
    1. FUNDO (arte da sala)
    2. ALVOS e BRINQUEDO   (pintura de parede e item de chão)
    3. PERSONAGEM          (suprimido durante a cinemática)
    4. TIROS e estouros    (por cima do personagem)
    5. SOBREPOSIÇÕES       <- telhado, copa, ônibus parado
    6. CINEMÁTICA          <- o ônibus partindo
    7. MARCADORES DE SAÍDA
    8. MIRA                (só com a arma na mão)
    9. DEPURAÇÃO (F1)
    10. NARRAÇÃO e AVISO
    11. FADE

Os ALVOS vêm ANTES do personagem porque são pintura de parede: se fossem
depois, um alvo no chão pareceria flutuar sobre o pé do Caleb.

Os TIROS vêm DEPOIS porque são rápidos e precisam ser lidos — por baixo do
telhado, um tiro na parte de cima da tela desapareceria.

Os MARCADORES vêm DEPOIS das sobreposições: são aviso de interface, não arte de
cenário.

--------------------------------------------------------------------------
DUAS FAMÍLIAS DE OBSTÁCULO
--------------------------------------------------------------------------
  obstacles -> pygame.Rect (cerca, cama, bancada)
  circles   -> tupla (centro_x, centro_y, RAIO)

A escolha é pela ARTE. Um tronco redondo dentro de uma caixa bloqueia os quatro
cantos vazios e o personagem para no ar; com círculo, ele encosta onde o desenho
termina — e escorrega em volta.

--------------------------------------------------------------------------
DUAS ANIMAÇÕES POR DIREÇÃO: WALK E IDLE
--------------------------------------------------------------------------
    andando   -> sequência `walk`
    parado    -> sequência `idle`

RESERVA CRUZADA: se a arte de `idle` de uma direção não existir, usa o quadro 0
da `walk` daquela direção, e vice-versa. O diagnóstico do F1 marca com `!`.

--------------------------------------------------------------------------
NOMES DOS SPRITES: O ÍNDICE E OS DOIS LADOS
--------------------------------------------------------------------------
    caleb_walk_down_0.png        caleb_walk_down_1.png
    caleb_walk_up_0.png          caleb_walk_up_1.png
    caleb_walk_side_left_0.png   caleb_walk_side_left_1.png
    caleb_walk_side_right_0.png  caleb_walk_side_right_1.png

    caleb_idle_down_0.png
    caleb_idle_up_0.png
    caleb_idle_side_left_0.png
    caleb_idle_side_right_0.png

TRÊS DIFERENÇAS EM RELAÇÃO À CONVENÇÃO GENÉRICA:

1. O ÍNDICE COMEÇA EM 0. Uma versão anterior procurava `_1.._8` e ignorava o
   `_0`, que é o primeiro quadro — a caminhada parecia congelada.
2. A LATERAL SE CHAMA `side_left` / `side_right`, não `left` / `right`.
3. E OS DOIS LADOS ESTÃO INVERTIDOS EM RELAÇÃO AO CONTEÚDO:
   `caleb_walk_side_right_*.png` contém o Caleb olhando para a ESQUERDA. A arte
   está correta; o nome está trocado. A correção está em _SPRITE_FALLBACKS e é
   deliberadamente documentada — quem abrir este arquivo no futuro precisa saber
   que a inversão é intencional, e não um bug reintroduzido.

--------------------------------------------------------------------------
RECARGA AO VIVO (F4)
--------------------------------------------------------------------------
refresh() reaplica settings e cenas SEM perder a posição do personagem nem o
progresso da lição (arma na mão, alvos acertados). Mexer no raio, na cadência do
tiro, na posição de um alvo ou no `topleft` de uma sobreposição e apertar F4
mostra a mudança na hora.

Duas coisas do refresh() que parecem detalhe e não são:
1. `tutorial_scenes.build_scenes()` por ATRIBUTO DE MÓDULO, nunca por nome
   importado — `from x import build_scenes` congelaria a função antiga.
2. Os caches de arte são limpos, inclusive o de FATOR do fundo e o de
   BRINQUEDO. Sem isso, um PNG recém-adicionado continuaria invisível.

--------------------------------------------------------------------------
ARTE DA SALA — TRÊS MODOS
--------------------------------------------------------------------------
settings.TUTORIAL_BG_FILL_MODE:
- "height" (padrão): fator ÚNICO pela altura; sobra lateral vira PRETO e a arte
  fica centralizada. Uma arte 156x156 vira 720x720 com 280 px de preto de cada
  lado. A largura cresce pelo MESMO fator, então NUNCA há esticamento.
- "cover": preenche tudo, cortando o excedente.
- "fit": cabe inteira, com margem preta em toda a volta.

TUTORIAL_BG_SNAP_INTEGER = True arredonda o fator para baixo, uniformizando o
tamanho dos pixels ao custo de não preencher a altura.

--------------------------------------------------------------------------
TROCA DE CENA
--------------------------------------------------------------------------
Encostar numa porta inicia o fade, troca a cena no ponto mais escuro e volta a
aparecer. Durante o fade a entrada é ignorada. A posição de chegada é calculada
pela regra geométrica descrita acima.

--------------------------------------------------------------------------
SEM MENU, DE PROPÓSITO
--------------------------------------------------------------------------
Nenhuma tecla abre pausa, confirmação ou seleção. ESC não faz nada. A única
tecla de serviço é F1. F4 e SHIFT+F4 são tratados pelo Game, não aqui.
"""

import math

import pygame

from config import settings
from utils import viewport
from world import tutorial_scenes


# ---------------------------------------------------------------------------
# Constantes internas
# ---------------------------------------------------------------------------
# Margem para considerar dois pontos iguais, em px. Abaixo disso a diferença é
# ruído de ponto flutuante, não deslocamento real.
_EPSILON = 0.001

# Reservas de balanceamento do tiro. Lidas de settings por _tune(); estes são
# os valores usados quando a constante não existe lá.
_SHOT_SPEED_FALLBACK = 900.0
_SHOT_RADIUS_FALLBACK = 5.0
_SHOT_LIFETIME_FALLBACK = 1.4
_SHOT_COOLDOWN_FALLBACK = 0.28
_TARGET_RADIUS_FALLBACK = 22.0

# Tempo que um aviso de requisito fica na tela.
_HINT_SECONDS = 2.6

# Tempo de vida e crescimento do estouro visual de um acerto.
_HIT_FLASH_SECONDS = 0.30
_HIT_FLASH_GROWTH = 26.0

# Paleta dos alvos: três anéis concêntricos, como um alvo de feira.
_TARGET_RED = (198, 62, 58)
_TARGET_WHITE = (232, 226, 214)
_TARGET_OUTLINE = (24, 22, 26)
_TARGET_HIT = (96, 98, 104)
_TARGET_HIT_CROSS = (150, 152, 158)

# Cores do tiro, do brinquedo e da mira.
_SHOT_CORE = (255, 236, 140)
_SHOT_GLOW = (255, 196, 72)
_TOY_BODY = (222, 128, 52)
_TOY_BARREL = (168, 92, 36)
_TOY_GRIP = (96, 62, 42)
_TOY_GLINT = (255, 214, 120)
_CROSSHAIR = (255, 240, 170)

# ---------------------------------------------------------------------------
# Caches de módulo
# ---------------------------------------------------------------------------
_FONT_CACHE = {}
_BG_CACHE = {}              # (caminho, tamanho) -> fundo escalado
_BG_FACTOR_CACHE = {}       # (caminho, tamanho) -> fator de ampliação da cena
_OVERLAY_CACHE = {}         # (caminho, tamanho) -> sobreposição escalada
_FRAME_CACHE = {}           # (id do quadro, tamanho, espelhado) -> quadro pronto
_PICKUP_CACHE = {}          # (caminho,) -> imagem de item coletável
_ENDING_FRAMES_CACHE = {}   # tupla de nomes -> lista de quadros originais
_ENDING_CACHE = {}          # (id do quadro, tamanho) -> quadro escalado

# Chaveados por (personagem, direção, tipo), onde tipo é "walk" ou "idle".
_PLAYER_CACHE = {}      # (ch, direção, tipo) -> (lista de quadros, espelhado)
_PLAYER_BASE = {}       # (ch, direção, tipo) -> base usada
_PLAYER_NOTE = {}       # (ch, direção, tipo) -> "" ou "reserva"

# Preto das faixas. Cor de moldura, não de jogo.
_LETTERBOX_COLOR = (0, 0, 0)

# Cor de reserva por personagem, usada só no desenho de reserva.
_CHARACTER_COLORS = {
    "caleb": (86, 140, 200),
    "eva": (200, 110, 150),
    "dr_pj": (116, 176, 120),
    "irina": (200, 160, 80),
    "sofia": (156, 120, 200),
}

# Deslocamento do traço de direção na cabeça do desenho de reserva.
_FACING_VECTORS = {
    "down": (0, 1),
    "up": (0, -1),
    "left": (-1, 0),
    "right": (1, 0),
}

# Distância (px) a partir da qual a saída começa a brilhar.
_EXIT_MARK_RADIUS = 150

# Cor da porta de VOLTA. CIANO já existe em settings.
_BACK_DOOR_COLOR = settings.CYAN

# Cor do contorno dos obstáculos CIRCULARES no F1.
_CIRCLE_DEBUG_COLOR = settings.CYAN

# ---------------------------------------------------------------------------
# Varredura de índices: começam em 0
# ---------------------------------------------------------------------------
_WALK_INDEXES = tuple(range(0, 9))
_IDLE_INDEXES = tuple(range(0, 5))

_KIND_INDEXES = {
    "walk": _WALK_INDEXES,
    "idle": _IDLE_INDEXES,
}

# Tipos que compõem a animação do personagem.
_KINDS = ("walk", "idle")

# ---------------------------------------------------------------------------
# TABELA DE TRADUÇÃO: direção na tela -> nomes de base
# ---------------------------------------------------------------------------
# Cada item é (base, espelhar_horizontalmente). O primeiro que tiver arte vence.
#
# !!! ATENÇÃO — OS LADOS ESTÃO INVERTIDOS DE PROPÓSITO !!!
#
#     caleb_walk_side_right_*.png   ->  desenha o Caleb olhando para a ESQUERDA
#     caleb_walk_side_left_*.png    ->  desenha o Caleb olhando para a DIREITA
#
# Por isso a direção "left" carrega a base "side_right" e vice-versa. NÃO
# "conserte" isso trocando os nomes aqui de volta: o resultado seria voltar ao
# sintoma original ("vira para a direita, anima para o lado errado").
_SPRITE_FALLBACKS = {
    "down": (
        ("down", False),
    ),
    "up": (
        ("up", False),
    ),
    "left": (
        ("side_right", False),      # nome invertido: este arquivo olha p/ ESQUERDA
        ("left", False),
        ("side", True),
        ("down", False),
    ),
    "right": (
        ("side_left", False),       # nome invertido: este arquivo olha p/ DIREITA
        ("right", False),
        ("side", False),
        ("down", False),
    ),
}


# ---------------------------------------------------------------------------
# Leitura de settings tolerante
# ---------------------------------------------------------------------------
def _tune(name, fallback):
    """Número de settings, com reserva. Nunca devolve valor inválido."""
    try:
        return float(getattr(settings, name, fallback))
    except (TypeError, ValueError):
        return float(fallback)


def _tune_flag(name, fallback):
    """Booleano de settings, com reserva."""
    value = getattr(settings, name, fallback)
    if isinstance(value, bool):
        return value
    return bool(value)


def _combat_required():
    """True quando as portas exigem a lição de tiro cumprida."""
    return _tune_flag("TUTORIAL_COMBAT_REQUIRED", True)


# ---------------------------------------------------------------------------
# Caches
# ---------------------------------------------------------------------------
def clear_caches():
    """Descarta fontes e artes em memória.

    Chamado no refresh(). Sem isto, um PNG recém-adicionado não apareceria: o
    cache é indexado por caminho e o caminho não muda quando o arquivo surge.

    O _BG_FACTOR_CACHE também cai, e isso importa: ele guarda o fator de
    ampliação de CADA fundo. Trocada a arte da rua, o fator muda — e um fator
    velho em cache ampliaria o telhado e o ônibus na proporção errada.

    O _PICKUP_CACHE cai junto: o brinquedo é um PNG que você pode adicionar
    depois de a fase já estar rodando.
    """
    _FONT_CACHE.clear()
    _BG_CACHE.clear()
    _BG_FACTOR_CACHE.clear()
    _OVERLAY_CACHE.clear()
    _FRAME_CACHE.clear()
    _PICKUP_CACHE.clear()
    _ENDING_FRAMES_CACHE.clear()
    _ENDING_CACHE.clear()
    _PLAYER_CACHE.clear()
    _PLAYER_BASE.clear()
    _PLAYER_NOTE.clear()


# ---------------------------------------------------------------------------
# Helpers de carregamento
# ---------------------------------------------------------------------------
def _font(size):
    """Fonte do tamanho pedido, com cache por tamanho."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def _unique(folders):
    """Remove None e duplicatas, mantendo a ordem de preferência."""
    result = []
    for folder in folders:
        if folder is None:
            continue
        if folder not in result:
            result.append(folder)
    return result


def _scene_folders():
    """Pastas das artes de SALA, de SOBREPOSIÇÃO, de ITEM e da CINEMÁTICA."""
    return _unique(
        [
            getattr(settings, "TUTORIAL_SCENE_DIR", None),
            getattr(settings, "SPRITES_DIR", None),
        ]
    )


def _player_folders():
    """Pastas das artes do PERSONAGEM, em ordem de preferência.

    TUTORIAL_PLAYER_DIR vem primeiro e aponta para assets/sprites/player/.
    Essa pasta já faltou na lista — e o resultado foi o fundo aparecendo e o
    Caleb virando placeholder, sem nenhum erro no console.
    """
    return _unique(
        [
            getattr(settings, "TUTORIAL_PLAYER_DIR", None),
            getattr(settings, "SPRITES_PLAYER", None),
            getattr(settings, "TUTORIAL_SCENE_DIR", None),
            getattr(settings, "SPRITES_DIR", None),
        ]
    )


def _find_in(folders, names):
    """Primeiro arquivo existente da lista de nomes, nas pastas dadas."""
    for folder in folders:
        try:
            if not folder.is_dir():
                continue
        except OSError:
            continue

        for name in names:
            path = folder / name
            try:
                if path.is_file():
                    return path
            except OSError:
                continue

    return None


def _find_scene_file(names):
    """Arquivo de arte de SALA, SOBREPOSIÇÃO, ITEM ou CINEMÁTICA, ou None."""
    return _find_in(_scene_folders(), names)


def _find_player_file(names):
    """Arquivo de arte do PERSONAGEM, ou None."""
    return _find_in(_player_folders(), names)


def _canvas(size):
    """Superfície de destino do fundo, já convertida quando possível."""
    surface = pygame.Surface(size)
    try:
        return surface.convert()
    except pygame.error:
        return surface


def _blit_centered(target, source):
    """Cola `source` centralizado em `target`."""
    target.blit(
        source,
        (
            (target.get_width() - source.get_width()) // 2,
            (target.get_height() - source.get_height()) // 2,
        ),
    )


def _fill_factor(mode, source_size, target_size):
    """Fator de ampliação da CENA, a partir do modo de preenchimento.

    É a fonte única da "escala da cena": o fundo usa este número para preencher
    a tela, e as sobreposições e a cinemática usam o mesmo número para manter a
    proporção.

    Três modos, todos com fator ÚNICO — aplicado igual em largura e altura, que
    é o que impede deformar a arte:

    "height" -> fator pela ALTURA, mas limitado pela largura.
    "cover"  -> MAIOR quociente: preenche tudo, corta o excedente.
    "fit"    -> MENOR quociente: cabe inteira, com margem em toda a volta.
    """
    source_w, source_h = source_size
    target_w, target_h = target_size

    if source_w <= 0 or source_h <= 0 or target_w <= 0 or target_h <= 0:
        return 1.0

    if mode == "cover":
        return max(target_w / source_w, target_h / source_h)

    if mode == "height":
        factor = target_h / source_h
        if source_w * factor > target_w:
            factor = target_w / source_w
        if getattr(settings, "TUTORIAL_BG_SNAP_INTEGER", False) and factor >= 1.0:
            factor = max(1.0, float(int(factor)))
        return factor

    return min(target_w / source_w, target_h / source_h)


def _scale_cover(surface, size):
    """Amplia para preencher `size`, cortando o excedente."""
    factor = _fill_factor("cover", surface.get_size(), size)
    source_w, source_h = surface.get_size()
    if source_w <= 0 or source_h <= 0:
        return surface

    scaled = pygame.transform.scale(
        surface,
        (
            max(1, int(round(source_w * factor))),
            max(1, int(round(source_h * factor))),
        ),
    )

    result = _canvas(size)
    _blit_centered(result, scaled)
    return result


def _scale_fit(surface, size):
    """Amplia para caber inteira em `size`, com margem em toda a volta."""
    factor = _fill_factor("fit", surface.get_size(), size)
    source_w, source_h = surface.get_size()
    if source_w <= 0 or source_h <= 0:
        return surface

    scaled = pygame.transform.scale(
        surface,
        (
            max(1, int(round(source_w * factor))),
            max(1, int(round(source_h * factor))),
        ),
    )

    result = _canvas(size)
    result.fill(_LETTERBOX_COLOR)
    _blit_centered(result, scaled)
    return result


def _scale_height(surface, size):
    """Amplia até a ALTURA bater com a tela, sem esticar a largura.

    Fator ÚNICO pela altura: a largura cresce pelo MESMO fator, que é o que
    impede a deformação. O que sobra na horizontal é preto, centralizado.

    Dois limites, ambos em _fill_factor: se a arte, nesse fator, passar da
    largura da tela, o fator cai até caber; e TUTORIAL_BG_SNAP_INTEGER
    arredonda para baixo, uniformizando o tamanho dos pixels.
    """
    factor = _fill_factor("height", surface.get_size(), size)
    source_w, source_h = surface.get_size()
    if source_w <= 0 or source_h <= 0:
        return surface

    scaled = pygame.transform.scale(
        surface,
        (
            max(1, int(round(source_w * factor))),
            max(1, int(round(source_h * factor))),
        ),
    )

    result = _canvas(size)
    result.fill(_LETTERBOX_COLOR)
    _blit_centered(result, scaled)
    return result


def _load_background(names, size):
    """Fundo da cena escalado para a tela, ou None se nenhum arquivo existir."""
    path = _find_scene_file(names)
    if path is None:
        return None

    cache_key = (str(path), tuple(size))
    if cache_key in _BG_CACHE:
        return _BG_CACHE[cache_key]

    try:
        surface = pygame.image.load(str(path))
    except (pygame.error, OSError):
        _BG_CACHE[cache_key] = None
        return None

    try:
        surface = surface.convert_alpha()
    except pygame.error:
        pass

    mode = getattr(settings, "TUTORIAL_BG_FILL_MODE", "height")

    if mode == "height":
        scaled = _scale_height(surface, size)
    elif mode == "cover":
        scaled = _scale_cover(surface, size)
    else:
        scaled = _scale_fit(surface, size)

    _BG_CACHE[cache_key] = scaled
    return scaled


def _background_factor(names, size):
    """Fator de ampliação do FUNDO desta cena, ou 1.0 se não houver arte.

    É a peça que faz sobreposições e cinemática ficarem na proporção certa.
    Cada cena tem o seu fator — 720 / altura nativa da arte do fundo, no modo
    "height" —, e derivar daqui evita o erro de copiar um número de outra cena.
    """
    path = _find_scene_file(names)
    if path is None:
        return 1.0

    cache_key = (str(path), tuple(size))
    cached = _BG_FACTOR_CACHE.get(cache_key)
    if cached is not None:
        return cached

    try:
        surface = pygame.image.load(str(path))
        native = surface.get_size()
    except (pygame.error, OSError):
        _BG_FACTOR_CACHE[cache_key] = 1.0
        return 1.0

    mode = getattr(settings, "TUTORIAL_BG_FILL_MODE", "height")
    factor = _fill_factor(mode, native, size)

    _BG_FACTOR_CACHE[cache_key] = factor
    return factor


def _load_overlay(entry, bg_factor):
    """Uma sobreposição escalada, ou None se a arte não existir.

    TAMANHO — três caminhos, nesta ordem:

    1. `size` explícito na entrada: força largura e altura. Distorce a arte se a
       proporção não bater, então só use quando for intencional.
    2. `scale` da entrada x bg_factor: `scale` é MULTIPLICADOR do fator do
       fundo, não um fator absoluto. 0.5 = metade do proporcional.
    3. settings.TUTORIAL_OVERLAY_SCALE x bg_factor: o padrão.

    Em 2 e 3 o fator é UNIFORME, aplicado igual em largura e altura — é o que
    mantém a proporção da arte.
    """
    names = entry.get("images", ())
    path = _find_scene_file(names)
    if path is None:
        return None

    try:
        surface = pygame.image.load(str(path))
    except (pygame.error, OSError):
        return None

    try:
        surface = surface.convert_alpha()
    except pygame.error:
        pass

    native_w, native_h = surface.get_size()
    if native_w <= 0 or native_h <= 0:
        return None

    explicit = entry.get("size")
    if explicit:
        size = (
            max(1, int(round(explicit[0]))),
            max(1, int(round(explicit[1]))),
        )
    else:
        multiplier = entry.get("scale")
        if multiplier is None:
            multiplier = getattr(settings, "TUTORIAL_OVERLAY_SCALE", 1.0)
        try:
            multiplier = float(multiplier)
        except (TypeError, ValueError):
            multiplier = 1.0

        # O fator do FUNDO é a base. Sem ele, um valor absoluto funcionaria numa
        # cena e estouraria na seguinte — foi exatamente o bug do telhado.
        factor = max(0.01, bg_factor * multiplier)

        size = (
            max(1, int(round(native_w * factor))),
            max(1, int(round(native_h * factor))),
        )

    cache_key = (str(path), size)
    cached = _OVERLAY_CACHE.get(cache_key)
    if cached is not None:
        return cached

    scaled = pygame.transform.scale(surface, size)
    _OVERLAY_CACHE[cache_key] = scaled
    return scaled


def _load_pickup_image(entry):
    """Imagem de um item coletável, ou None se a arte não existir.

    DIFERENTE das sobreposições: aqui o tamanho é o NATIVO, porque um item de
    chão precisa caber na caixa `rect` que o define. Ampliar pelo fator do fundo
    faria um brinquedo de 16 px virar uma peça de 74 px, maior que o próprio
    personagem.

    Quem não tiver arte cai no desenho de reserva, em `_draw_pickup_placeholder`.
    """
    names = entry.get("images", ())
    path = _find_scene_file(names)
    if path is None:
        return None

    cache_key = (str(path),)
    if cache_key in _PICKUP_CACHE:
        return _PICKUP_CACHE[cache_key]

    try:
        surface = pygame.image.load(str(path)).convert_alpha()
    except (pygame.error, OSError):
        _PICKUP_CACHE[cache_key] = None
        return None

    _PICKUP_CACHE[cache_key] = surface
    return surface


# ---------------------------------------------------------------------------
# Cinemática: quadros do ônibus
# ---------------------------------------------------------------------------
def _load_ending_frames(config):
    """Carrega os quadros da cinemática, na ordem declarada.

    A ORDEM É A DA LISTA `images` — nada de ordenar por nome. Nomes como
    `onibus_1` a `onibus_4` até ordenariam sozinhos, mas `onibus_10` viria antes
    de `onibus_2` numa ordenação de texto, então a lista explícita elimina a
    classe inteira do problema.

    Quadro ausente é PULADO. Se nenhum carregar, a lista fica vazia e a
    cinemática roda pelo tempo previsto, só sem arte — o que é melhor que travar
    num preto à espera de um PNG.
    """
    names = tuple(config.get("images", ()))
    if not names:
        return []

    cached = _ENDING_FRAMES_CACHE.get(names)
    if cached is not None:
        return cached

    frames = []

    for name in names:
        path = _find_scene_file((name,))
        if path is None:
            continue
        try:
            frames.append(pygame.image.load(str(path)).convert_alpha())
        except (pygame.error, OSError):
            continue

    _ENDING_FRAMES_CACHE[names] = frames
    return frames


def _scaled_ending_frame(frame, factor):
    """Quadro da cinemática ampliado por um fator UNIFORME, com cache."""
    native_w, native_h = frame.get_size()
    if native_w <= 0 or native_h <= 0:
        return frame

    size = (
        max(1, int(round(native_w * factor))),
        max(1, int(round(native_h * factor))),
    )

    cache_key = (id(frame), size)
    cached = _ENDING_CACHE.get(cache_key)
    if cached is not None:
        return cached

    scaled = pygame.transform.scale(frame, size)
    _ENDING_CACHE[cache_key] = scaled
    return scaled


# ---------------------------------------------------------------------------
# Sprites do personagem
# ---------------------------------------------------------------------------
def _load_sequence(character, base, kind, indexes):
    """Sequência numerada `{ch}_{kind}_{base}_{n}.png`.

    Os índices vêm de _KIND_INDEXES e COMEÇAM EM 0, porque é assim que os
    arquivos do projeto são nomeados. Índice ausente é pulado, então uma
    sequência incompleta apenas encurta a animação — nunca quebra.
    """
    frames = []
    found = []

    for index in indexes:
        path = _find_player_file((f"{character}_{kind}_{base}_{index}.png",))
        if path is None:
            continue
        try:
            frames.append(pygame.image.load(str(path)).convert_alpha())
        except (pygame.error, OSError):
            continue
        found.append(index)

    if not frames:
        return [], ""

    if len(found) == 1:
        return frames, f"{found[0]}"
    return frames, f"{found[0]}..{found[-1]}"


def _load_single(character, base, kind):
    """Quadro único do tipo pedido, sem índice.

    Os nomes tentados mantêm o tipo na frente (`_walk_` / `_idle_`) porque eles
    são coisas diferentes: um é o pé no ar, o outro é o pé no chão.
    `{ch}_{base}.png` fica por último, como curinga para arte sem tipo.
    """
    path = _find_player_file(
        (
            f"{character}_{kind}_{base}.png",
            f"{character}_{base}.png",
        )
    )
    if path is None:
        return [], ""

    try:
        return [pygame.image.load(str(path)).convert_alpha()], "unico"
    except (pygame.error, OSError):
        return [], ""


def _load_kind(character, facing, kind):
    """Carrega UMA animação (walk ou idle) numa direção.

    Devolve (frames, espelhado, base, rótulo). Percorre a cadeia de bases de
    _SPRITE_FALLBACKS e, dentro de cada base, tenta a sequência numerada e
    depois o quadro único.
    """
    attempts = _SPRITE_FALLBACKS.get(facing, ((facing, False),))
    indexes = _KIND_INDEXES.get(kind, _WALK_INDEXES)

    for base, flip in attempts:
        frames, label = _load_sequence(character, base, kind, indexes)

        if not frames:
            frames, label = _load_single(character, base, kind)

        if frames:
            return frames, flip, base, label

    return [], False, "", ""


def _load_animation(character, facing, kind):
    """Quadros de uma animação numa direção, com reserva cruzada.

    A RESERVA CRUZADA evita o personagem "sumir" quando falta um dos dois tipos
    de arte numa direção: se não houver `idle`, usa o quadro 0 da `walk`; se não
    houver `walk`, usa o quadro 0 do `idle`. A substituição é registrada em
    _PLAYER_NOTE para o diagnóstico do F1 apontar a falta.
    """
    cache_key = (character, facing, kind)
    if cache_key in _PLAYER_CACHE:
        return _PLAYER_CACHE[cache_key]

    frames, mirrored, base, label = _load_kind(character, facing, kind)
    note = ""

    if not frames:
        other = "idle" if kind == "walk" else "walk"
        frames, mirrored, base, label = _load_kind(character, facing, other)
        if frames:
            note = "reserva"

    result = (frames, mirrored)
    _PLAYER_CACHE[cache_key] = result
    _PLAYER_BASE[cache_key] = f"{base}_{label}" if base else ""
    _PLAYER_NOTE[cache_key] = note
    return result


def player_sprite_status():
    """Texto curto do estado dos sprites. Usado no F1.

    Mostra, por direção, quantos quadros carregaram em CADA animação:

        sprite down w2 i1 | up w2 i1 | left w2 i1 | right w2 i1

    `w` é caminhada, `i` é repouso. `!` indica reserva cruzada e `esp` indica
    espelhamento.
    """
    character = getattr(settings, "TUTORIAL_CHARACTER", "caleb")
    parts = []
    missing = []
    substitutes = []

    for facing in ("down", "up", "left", "right"):
        tokens = []
        has_any = False

        for kind in _KINDS:
            frames, mirrored = _load_animation(character, facing, kind)
            letter = "w" if kind == "walk" else "i"

            if not frames:
                tokens.append(f"{letter}0")
                continue

            has_any = True
            token = f"{letter}{len(frames)}"

            if _PLAYER_NOTE.get((character, facing, kind)) == "reserva":
                token += "!"
                substitutes.append(f"{facing}.{kind}")

            if mirrored:
                token += "esp"

            tokens.append(token)

        if not has_any:
            missing.append(facing)
            parts.append(f"{facing} AUSENTE")
        else:
            parts.append(f"{facing} {' '.join(tokens)}")

    if len(missing) == 4:
        folders = ", ".join(str(folder.name) for folder in _player_folders())
        return f"sprite AUSENTE — {character}_* em [{folders}]"

    text = "sprite " + " | ".join(parts)

    if substitutes:
        text += "  ->  sem arte: " + ", ".join(substitutes)

    return text


def _sprite_factor(frame):
    """Fator de ampliação UNIFORME do sprite.

    Preferência: TUTORIAL_PLAYER_SPRITE_SCALE, se definido e maior que zero.
    Sem ele, o fator é calculado para o sprite chegar perto do diâmetro do
    corpo e ARREDONDADO para inteiro — inteiro mantém todos os pixels do mesmo
    tamanho, que é o que importa em pixel art.

    PARA A PROPORÇÃO COM O CENÁRIO FICAR CERTA, este valor deve ser igual ao
    fator que o fundo da cena recebeu — 720 / altura nativa da arte. No quarto,
    arte de 156 px e sprite de 16 px pedem 4.615.
    """
    explicit = getattr(settings, "TUTORIAL_PLAYER_SPRITE_SCALE", None)
    try:
        if explicit:
            return max(0.1, float(explicit))
    except (TypeError, ValueError):
        pass

    native_h = frame.get_height()
    if native_h <= 0:
        return 1.0

    diameter = 2.0 * max(
        1.0, float(getattr(settings, "TUTORIAL_PLAYER_RADIUS", 14.0))
    )
    return float(max(1, int(round(diameter / native_h))))


def _scaled_frame(frame, mirrored):
    """Quadro já espelhado (se preciso) e ampliado, com cache.

    O espelhamento acontece ANTES da ampliação: flip em 16x16 é 256 pixels;
    depois de ampliar, seriam 2304. E o cache guarda a versão final, então o
    custo é uma vez por quadro.
    """
    factor = _sprite_factor(frame)
    native_w, native_h = frame.get_size()
    if native_w <= 0 or native_h <= 0:
        return frame

    size = (
        max(1, int(round(native_w * factor))),
        max(1, int(round(native_h * factor))),
    )

    cache_key = (id(frame), size, bool(mirrored))
    cached = _FRAME_CACHE.get(cache_key)
    if cached is not None:
        return cached

    working = pygame.transform.flip(frame, True, False) if mirrored else frame
    scaled = pygame.transform.scale(working, size)
    _FRAME_CACHE[cache_key] = scaled
    return scaled


# ---------------------------------------------------------------------------
# Geometria de colisão
# ---------------------------------------------------------------------------
def _circle_hits_rect(cx, cy, radius, rect):
    """True se o círculo (cx, cy, raio) encosta no RETÂNGULO.

    Usado pelas SAÍDAS (portas) e pelos ITENS COLETÁVEIS, que são teste puro:
    encostou, dispara. Não usa folga nem empurrão — aqui não existe
    deslizamento.

    Três casos, resolvidos pelo PONTO MAIS PRÓXIMO:
      1. centro dentro do retângulo -> distância 0, bate sempre;
      2. centro fora, na diagonal  -> o ponto próximo é um vértice;
      3. centro fora, de frente    -> o ponto próximo é o pé da perpendicular.
    """
    nearest_x = max(rect.left, min(cx, rect.right))
    nearest_y = max(rect.top, min(cy, rect.bottom))

    dx = cx - nearest_x
    dy = cy - nearest_y

    return (dx * dx + dy * dy) < (radius * radius)


def _circle_hits_circle(x1, y1, r1, x2, y2, r2):
    """True se dois círculos se tocam. Usado pelo TIRO contra os ALVOS."""
    dx = x1 - x2
    dy = y1 - y2
    reach = r1 + r2
    return (dx * dx + dy * dy) <= (reach * reach)


def _push_out_of_rect(cx, cy, radius, rect, skin):
    """Empurra o CÍRCULO para fora de um RETÂNGULO. Devolve (x, y).

    É o coração do deslizamento: em vez de recusar o passo, esta função
    devolve a posição na borda do obstáculo, e a componente do movimento
    paralela à face continua valendo no frame seguinte.

    A DISTÂNCIA É `raio + skin`, e não `raio`:
      - com skin = 0, o corpo fica exatamente sobre a superfície e dois
        empurrões opostos (parede + quina, por exemplo) podem alternar 1 px a
        cada frame;
      - com skin > 0, sobra uma folga invisível que mata a oscilação.

    Casos:
      1. já fora: devolve a posição intacta;
      2. fora, encostando: projeta ao longo da normal do ponto mais próximo;
      3. centro DENTRO do retângulo: sai pela face mais próxima.
    """
    reach = radius + skin

    nearest_x = max(rect.left, min(cx, rect.right))
    nearest_y = max(rect.top, min(cy, rect.bottom))

    dx = cx - nearest_x
    dy = cy - nearest_y
    distance_sq = dx * dx + dy * dy

    if distance_sq >= reach * reach:
        return cx, cy

    distance = math.sqrt(distance_sq)

    if distance > _EPSILON:
        scale = reach / distance
        return nearest_x + dx * scale, nearest_y + dy * scale

    # Centro dentro do retângulo (ou exatamente sobre a borda): sai pela face
    # mais próxima. A escolha por menor folga evita atravessar o móvel inteiro
    # quando o personagem é pego dentro dele.
    gaps = (
        (cx - rect.left, "left"),
        (rect.right - cx, "right"),
        (cy - rect.top, "top"),
        (rect.bottom - cy, "bottom"),
    )
    _, side = min(gaps)

    if side == "left":
        return rect.left - reach, cy
    if side == "right":
        return rect.right + reach, cy
    if side == "top":
        return cx, rect.top - reach
    return cx, rect.bottom + reach


def _push_out_of_circle(cx, cy, radius, circle, skin):
    """Empurra o CÍRCULO para fora de outro CÍRCULO. Devolve (x, y).

    `circle` é a tupla (centro_x, centro_y, raio_do_obstáculo).

    A regra é a SOMA DOS RAIOS: dois círculos se tocam quando a distância entre
    os centros é menor que R1 + R2. Não há ponto mais próximo a calcular nem
    caso especial de canto — é por isso que um tronco se comporta tão bem como
    círculo e tão mal como caixa.

    A normal do empurrão é a linha entre os centros. Essa é a diferença que o
    jogador sente: empurrar de frente contra a árvore desvia para o lado
    naturalmente, sem travar.
    """
    ox, oy, obstacle_radius = circle[0], circle[1], circle[2]
    reach = radius + obstacle_radius + skin

    dx = cx - ox
    dy = cy - oy
    distance_sq = dx * dx + dy * dy

    if distance_sq >= reach * reach:
        return cx, cy

    distance = math.sqrt(distance_sq)

    if distance <= _EPSILON:
        # Centro exatamente sobre o centro do obstáculo: direção fixa, para não
        # dividir por zero. Sai para a direita.
        return ox + reach, cy

    scale = reach / distance
    return ox + dx * scale, oy + dy * scale


def _clamp_inside_walkable(cx, cy, radius, walkable):
    """Traz o centro para dentro da área caminhável. Devolve (x, y).

    O CÍRCULO INTEIRO precisa caber: por isso o limite é `lado ± raio`, e não
    `Rect.contains`. Se a área for mais estreita que o diâmetro, o eixo é
    centralizado em vez de gerar limites invertidos (que fariam o personagem
    pular de um lado para o outro).
    """
    min_x = walkable.left + radius
    max_x = walkable.right - radius
    if min_x > max_x:
        cx = walkable.centerx
    else:
        cx = min(max(cx, min_x), max_x)

    min_y = walkable.top + radius
    max_y = walkable.bottom - radius
    if min_y > max_y:
        cy = walkable.centery
    else:
        cy = min(max(cy, min_y), max_y)

    return cx, cy


# ---------------------------------------------------------------------------
# Fase
# ---------------------------------------------------------------------------
class TutorialPhase:
    """A sequência jogável do quarto ao ônibus.

    Ciclo de uso (feito pelo TutorialState):
        handle_events(events)
        update(dt)
        draw(surface)

    `is_finished()` vira True quando a cinemática final termina.
    """

    def __init__(self, character=None, on_finish=None):
        self.scenes = tutorial_scenes.build_scenes()

        # O tutorial é a história do Caleb: o personagem é FIXO, e o valor
        # recebido do save é ignorado de propósito.
        self.character = getattr(settings, "TUTORIAL_CHARACTER", "caleb")
        self.on_finish = on_finish

        self.index = 0
        self.scene = self.scenes[0] if self.scenes else {}
        self.player_pos = [0.0, 0.0]

        self.facing = "down"
        self.moving = False
        self._walk_timer = 0.0

        self.fade = 0.0
        self._transition = None     # (destino, spawn_da_porta, origem)
        self.finished = False
        self.show_debug = False

        # Cinemática final. None = fase normal. Dict = {"elapsed", "config"}.
        self.ending = None

        # --- lição de tiro ---
        # A arma é um BOOLEANO: existe uma só, não acaba e não tem munição.
        self.has_weapon = False
        # Itens já recolhidos, como (scene_key, índice). Chaveado pela CENA e
        # não pelo id: duas cenas podem ter itens de mesmo id, e o índice é
        # estável dentro da cena.
        self.taken_pickups = set()
        # Alvos acertados, como (scene_key, índice). Chaveado pela CENA porque
        # refresh() reconstrói os dicionários, mas as chaves `key` são estáveis.
        self.hit_targets = set()
        # Projéteis vivos: {"pos": [x, y], "vel": [vx, vy], "life": segundos}.
        self.shots = []
        self._shot_cooldown = 0.0
        # Estouros de acerto: {"pos": [x, y], "life": segundos}.
        self._hit_flashes = []
        # Aviso transitório (requisito não cumprido).
        self._hint_text = ""
        self._hint_left = 0.0

        self._scene_time = 0.0

        # Trava de entrada: True enquanto as saídas estão inertes logo após
        # carregar uma cena.
        self._exits_locked = True

        self._enter_scene(0)

    # ------------------------------------------------------------------
    # Corpo, empurrão e colisão
    # ------------------------------------------------------------------
    def _radius(self):
        """Raio do corpo de colisão, em px.

        É o CORPO, não a arte: o sprite pode crescer (TUTORIAL_PLAYER_SPRITE_SCALE)
        sem o personagem passar a atravessar paredes.
        """
        try:
            return max(
                1.0, float(getattr(settings, "TUTORIAL_PLAYER_RADIUS", 14.0))
            )
        except (TypeError, ValueError):
            return 14.0

    def _skin(self):
        """Folga do empurrão, em px. Ver _push_out_of_rect."""
        try:
            return max(
                0.0, float(getattr(settings, "TUTORIAL_COLLISION_SKIN", 0.5))
            )
        except (TypeError, ValueError):
            return 0.5

    def _iterations(self):
        """Quantas passadas de empurrão por frame."""
        try:
            return max(
                1, int(getattr(settings, "TUTORIAL_COLLISION_ITERATIONS", 3))
            )
        except (TypeError, ValueError):
            return 3

    def _feet_position(self):
        """Onde o PÉ do sprite fica: o fundo do círculo.

        O corpo é um círculo centrado em player_pos; o fundo dele é
        player_y + raio. Ancorar o sprite aqui é o que mantém o personagem em
        cima do próprio corpo de colisão, em vez de flutuando sobre ele.
        """
        return (
            int(round(self.player_pos[0])),
            int(round(self.player_pos[1] + self._radius())),
        )

    def _resolve_position(self, position):
        """Devolve a posição LIVRE mais próxima de `position`.

        É a única função que decide o que é válido andar. A ordem dos passos
        dentro de cada iteração não é arbitrária:

        1. ÁREA CAMINHÁVEL primeiro — se o corpo saiu da sala, ele volta para
           dentro antes de qualquer outra coisa.
        2. RETÂNGULOS depois: são as paredes e a mobília de maior área.
        3. CÍRCULOS por último: são pontuais (tronco, esfera) e, resolvidos
           por último, o resultado final nunca fica dentro deles.

        As ITERAÇÕES existem para o canto: empurrar para fora de um móvel pode
        empurrar para dentro de outro. Com uma passada, o personagem "vaza"
        pelo canto; com duas ou três, ele assenta no único ponto livre.
        """
        walkable = self.scene.get("walkable")
        if walkable is None:
            return [float(position[0]), float(position[1])]

        radius = self._radius()
        skin = self._skin()
        obstacles = self.scene.get("obstacles", ())
        circles = self.scene.get("circles", ())

        cx = float(position[0])
        cy = float(position[1])

        for _ in range(self._iterations()):
            before_x, before_y = cx, cy

            cx, cy = _clamp_inside_walkable(cx, cy, radius, walkable)

            for rect in obstacles:
                cx, cy = _push_out_of_rect(cx, cy, radius, rect, skin)

            for circle in circles:
                cx, cy = _push_out_of_circle(cx, cy, radius, circle, skin)

            # Convergiu: nada mais a corrigir. Sair cedo evita gastar as
            # iterações restantes em algo já resolvido.
            if (
                abs(cx - before_x) <= _EPSILON
                and abs(cy - before_y) <= _EPSILON
            ):
                break

        return [cx, cy]

    def _clamp_into_walkable(self):
        """Traz o corpo para um ponto válido, sem perder a intenção do spawn."""
        self.player_pos = self._resolve_position(self.player_pos)

    # ------------------------------------------------------------------
    # Chegada em cena — a regra geométrica
    # ------------------------------------------------------------------
    def _arrival_from_door(self, scene_index, from_index):
        """Centro da porta da cena de destino que leva de volta à origem.

        É A REGRA DE CHEGADA de toda troca de cena. Devolve (x, y) ou None.

        A BUSCA é por `target == from_index`, e funciona nos DOIS sentidos sem
        caso especial:
          - indo para a frente (A -> B), a porta de B com target A é a de volta;
          - voltando (A -> B onde A = antiga frente), a porta de B com target A
            é a de ida. Mesmo teste, resultado correto.

        A porta final da fase (a do ônibus) NÃO TEM `target`, então nunca é
        encontrada aqui — o que é o comportamento certo.
        """
        if from_index is None:
            return None

        if not (0 <= scene_index < len(self.scenes)):
            return None

        scene = self.scenes[scene_index]

        for door in scene.get("doors", ()):
            if door.get("target") == from_index:
                rect = door["rect"]
                return (float(rect.centerx), float(rect.centery))

        return None

    # ------------------------------------------------------------------
    # Recarga ao vivo
    # ------------------------------------------------------------------
    def refresh(self):
        """Reaplica settings e cenas SEM perder o estado do jogador.

        É o coração da calibragem ao vivo: mexa no raio, na cadência do tiro, na
        posição de um alvo, num retângulo, num círculo ou no `topleft` de uma
        sobreposição, aperte F4 e a mudança aparece na hora.

        O QUE É PRESERVADO: posição, arma na mão, itens recolhidos e alvos
        acertados. Sem essa preservação, o F4 durante a lição reiniciaria o
        exercício — e calibrar um alvo ficaria impossível.

        A cena é preservada pelo ÍNDICE, não pela referência ao dicionário:
        build_scenes() devolve dicionários NOVOS, e guardar a referência antiga
        faria o personagem continuar andando na geometria velha.
        """
        clear_caches()

        index = self.index
        position = [self.player_pos[0], self.player_pos[1]]

        self.character = getattr(settings, "TUTORIAL_CHARACTER", "caleb")
        self.scenes = tutorial_scenes.build_scenes()

        if not self.scenes:
            return

        index = max(0, min(index, len(self.scenes) - 1))
        self.index = index
        self.scene = self.scenes[index]
        self.player_pos = position

        # Projéteis em voo foram calculados com a geometria antiga: descartar
        # evita um tiro atravessar um alvo que acabou de mudar de lugar.
        self.shots = []
        self._hit_flashes = []

        # Durante a cinemática o personagem não está em cena: não faz sentido
        # reposicioná-lo.
        if self.ending is None:
            self._clamp_into_walkable()

    # ------------------------------------------------------------------
    # Cena
    # ------------------------------------------------------------------
    def _enter_scene(self, index, spawn_pos=None, from_index=None):
        """Carrega uma cena e posiciona o personagem.

        ORDEM DE PREFERÊNCIA DA POSIÇÃO:
        1. centro da porta que leva de volta à origem (`from_index`);
        2. `spawn` declarado na porta que trouxe o jogador — reserva;
        3. `spawn` da própria cena — reserva final, usada na entrada inicial.

        SEMPRE tranca as saídas: como a posição vem do centro de uma porta, sem
        a trava o primeiro `_check_exits()` devolveria a cena anterior.

        ZERA OS PROJÉTEIS: um tiro disparado no quarto não pode aparecer no
        corredor.
        """
        if not self.scenes:
            return

        index = max(0, min(index, len(self.scenes) - 1))
        self.index = index
        self.scene = self.scenes[index]

        position = self._arrival_from_door(index, from_index)

        if position is None:
            position = spawn_pos or self.scene.get("spawn", (640, 420))

        self.player_pos = [float(position[0]), float(position[1])]

        self.moving = False
        self._walk_timer = 0.0
        self._scene_time = 0.0
        self._exits_locked = True
        self.ending = None

        self.shots = []
        self._hit_flashes = []
        self._shot_cooldown = 0.0
        self._hint_text = ""
        self._hint_left = 0.0

        # O centro da porta pode cair meio para fora da área caminhável ou
        # encostado num móvel. Aqui ele vira um ponto realmente livre.
        self._clamp_into_walkable()

    def scene_key(self):
        """Identificador da cena atual (útil em depuração)."""
        return self.scene.get("key", "")

    def is_finished(self):
        """True quando a fase terminou e o chamador deve seguir o fluxo."""
        return self.finished

    # ------------------------------------------------------------------
    # Aviso transitório
    # ------------------------------------------------------------------
    def _show_hint(self, text):
        """Mostra um aviso curto acima da narração."""
        if not text:
            return
        self._hint_text = text
        self._hint_left = _HINT_SECONDS

    # ------------------------------------------------------------------
    # Alvos e itens
    # ------------------------------------------------------------------
    def _target_state(self, index):
        """True quando o alvo `index` da cena atual já foi acertado."""
        return (self.scene_key(), index) in self.hit_targets

    def targets_total(self):
        """Quantidade de alvos na cena atual."""
        return len(self.scene.get("targets", ()))

    def targets_hit(self):
        """Quantos alvos da cena atual já foram acertados."""
        return sum(
            1
            for index in range(self.targets_total())
            if self._target_state(index)
        )

    def all_targets_hit(self):
        """True quando não há alvo pendente na cena atual.

        Cena sem alvos devolve True: nada a cumprir, nada a bloquear. É isso
        que permite a mesma regra valer nas cinco cenas sem caso especial.
        """
        return self.targets_hit() >= self.targets_total()

    def _check_pickups(self):
        """Recolhe o item sob o corpo do personagem.

        A coleta é por ENCOSTO, não por tecla: o jogador pode estar segurando
        WASD e não ter a mão livre. Também é o gesto mais simples possível para
        uma lição — andar até o brinquedo já é a interação.
        """
        if self.ending is not None:
            return

        radius = self._radius()
        cx, cy = self.player_pos

        for index, entry in enumerate(self.scene.get("pickups", ())):
            key = (self.scene_key(), index)
            if key in self.taken_pickups:
                continue

            rect = entry.get("rect")
            if rect is None:
                continue

            if not _circle_hits_rect(cx, cy, radius, rect):
                continue

            self.taken_pickups.add(key)

            if entry.get("weapon"):
                self.has_weapon = True
                self._show_hint("Brinquedo na mão: clique para atirar")
            else:
                hint = entry.get("hint")
                if hint:
                    self._show_hint(hint)

    # ------------------------------------------------------------------
    # Tiro
    # ------------------------------------------------------------------
    def _can_shoot(self):
        """True quando o disparo é permitido neste instante.

        Três bloqueios: sem arma, em troca de cena e durante a cinemática. A
        cadência é checada em separado, em `_try_fire`, porque ela não é uma
        condição de estado — é um cronômetro.
        """
        if not self.has_weapon:
            return False
        if self.ending is not None:
            return False
        if self._transition is not None or self.finished:
            return False
        return True

    def _try_fire(self):
        """Dispara, se a lição permitir.

        A DIREÇÃO sai do centro do corpo em direção ao mouse. O ponto de origem
        é deslocado um raio à frente, para o projétil não nascer DENTRO do
        personagem — o que faria o primeiro frame parecer que ele engoliu o
        tiro.
        """
        if not self.has_weapon:
            self._show_hint("Pegue o brinquedo no quarto primeiro")
            return

        if not self._can_shoot():
            return

        if self._shot_cooldown > 0.0:
            return

        self._shot_cooldown = _tune(
            "TUTORIAL_SHOT_COOLDOWN", _SHOT_COOLDOWN_FALLBACK
        )

        aim_x, aim_y = viewport.mouse_position()
        dx = aim_x - self.player_pos[0]
        dy = aim_y - self.player_pos[1]
        length = math.hypot(dx, dy)

        if length <= _EPSILON:
            return

        dir_x = dx / length
        dir_y = dy / length

        speed = _tune("TUTORIAL_SHOT_SPEED", _SHOT_SPEED_FALLBACK)
        offset = self._radius() + 2.0

        self.shots.append(
            {
                "pos": [
                    self.player_pos[0] + dir_x * offset,
                    self.player_pos[1] + dir_y * offset,
                ],
                "vel": [dir_x * speed, dir_y * speed],
                "life": _tune("TUTORIAL_SHOT_LIFETIME", _SHOT_LIFETIME_FALLBACK),
            }
        )

    def _register_hit(self, x, y):
        """Marca o acerto visual no ponto atingido."""
        self._hit_flashes.append({"pos": [x, y], "life": _HIT_FLASH_SECONDS})

    def _hit_first_target(self, x, y, shot_radius):
        """Acerta o primeiro alvo ainda intacto que contenha o ponto.

        Devolve True quando algo foi acertado. Um alvo já acertado é PULADO, e
        não bloqueia o tiro: assim dois alvos alinhados podem ser atingidos por
        tiros diferentes sem que o primeiro sirva de escudo.
        """
        key = self.scene_key()

        for index, target in enumerate(self.scene.get("targets", ())):
            if (key, index) in self.hit_targets:
                continue

            center = target.get("center", (0, 0))
            target_radius = float(
                target.get(
                    "radius",
                    _tune("TUTORIAL_TARGET_RADIUS", _TARGET_RADIUS_FALLBACK),
                )
            )

            if _circle_hits_circle(
                x, y, shot_radius,
                float(center[0]), float(center[1]), target_radius,
            ):
                self.hit_targets.add((key, index))
                self._register_hit(float(center[0]), float(center[1]))
                return True

        return False

    def _update_shots(self, dt):
        """Move os projéteis, resolve acertos e descarta o que saiu.

        TRÊS MOTIVOS DE DESCARTE:
          1. tempo de vida esgotado;
          2. saiu da ÁREA CAMINHÁVEL — é o que impede um tiro de atravessar a
             parede e acertar um alvo do outro lado;
          3. acertou um alvo.
        """
        if self._shot_cooldown > 0.0:
            self._shot_cooldown = max(0.0, self._shot_cooldown - dt)

        if self._hit_flashes:
            remaining = []
            for flash in self._hit_flashes:
                flash["life"] -= dt
                if flash["life"] > 0.0:
                    remaining.append(flash)
            self._hit_flashes = remaining

        if not self.shots:
            return

        shot_radius = _tune("TUTORIAL_SHOT_RADIUS", _SHOT_RADIUS_FALLBACK)
        walkable = self.scene.get("walkable")

        alive = []

        for shot in self.shots:
            shot["life"] -= dt
            if shot["life"] <= 0.0:
                continue

            shot["pos"][0] += shot["vel"][0] * dt
            shot["pos"][1] += shot["vel"][1] * dt

            x, y = shot["pos"]

            if walkable is not None and not walkable.collidepoint(int(x), int(y)):
                continue

            if self._hit_first_target(x, y, shot_radius):
                continue

            alive.append(shot)

        self.shots = alive

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def handle_events(self, events):
        """Duas teclas de serviço e o clique do tiro.

        F1 alterna a calibração. O clique esquerdo dispara — a MESMA tecla do
        combate real, o que é o ponto da lição: o gesto treinado aqui é o gesto
        usado depois.

        Nenhuma outra tecla é tratada: o tutorial não tem menu, não tem pausa e
        não tem confirmação. ESC não faz nada por decisão de projeto.
        """
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F1:
                    self.show_debug = not self.show_debug
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._try_fire()

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        if self.finished:
            return

        self._scene_time += dt

        # Aviso transitório decai mesmo durante a cinemática, para não ficar
        # congelado na tela até o fim.
        if self._hint_left > 0.0:
            self._hint_left = max(0.0, self._hint_left - dt)

        # Cinemática final: só ela avança, nada mais.
        if self.ending is not None:
            self._update_ending(dt)
            return

        # Troca de cena em andamento: só o fade avança. Os projéteis param
        # junto — eles são zerados na cena nova de qualquer forma.
        if self._transition is not None:
            step = dt / max(0.01, settings.TUTORIAL_FADE_SECONDS)
            self.fade = min(1.0, self.fade + step)
            if self.fade >= 1.0:
                target, spawn_pos, origin = self._transition
                self._transition = None
                self._enter_scene(target, spawn_pos, from_index=origin)
            return

        # Fade de entrada: o preto vai sumindo enquanto o personagem já anda.
        if self.fade > 0.0:
            step = dt / max(0.01, settings.TUTORIAL_FADE_SECONDS)
            self.fade = max(0.0, self.fade - step)

        self._move_player(dt)
        self._check_pickups()
        self._update_shots(dt)
        self._check_exits()

    # ------------------------------------------------------------------
    # Cinemática final
    # ------------------------------------------------------------------
    def _ending_config(self):
        """Configuração da cinemática da cena atual, ou {} se não houver.

        Lida a cada frame em vez de guardada: o F4 troca os dicionários de cena,
        e uma referência antiga continuaria apontando para a configuração velha.
        """
        config = self.scene.get("ending")
        if isinstance(config, dict):
            return config
        return {}

    def _begin_ending(self):
        """Entra na cinemática final.

        Nada de troca de cena: a RUA continua no fundo, o personagem deixa de ser
        desenhado (entrou no ônibus), a sobreposição do ônibus PARADO é
        escondida e os quatro quadros da animação começam a ciclar.

        Também zera os projéteis: durante a cinemática não há tiro, e um tiro
        antigo cruzando a tela no meio do corte chamaria atenção para o lugar
        errado.
        """
        if self.ending is not None or self.finished:
            return

        self.ending = {"elapsed": 0.0, "config": self._ending_config()}
        self.moving = False
        self._walk_timer = 0.0
        self.shots = []
        self._hit_flashes = []
        self._hint_left = 0.0
        self._hint_text = ""

    def _update_ending(self, dt):
        """Avança a cinemática e, no fim, encerra a fase.

        O FADE FINAL é feito com a mesma variável das transições: os últimos
        `fade` segundos sobem o preto até 1.0, e o corte para o menu acontece no
        escuro.
        """
        self.ending["elapsed"] += dt
        config = self.ending["config"]
        elapsed = self.ending["elapsed"]

        seconds = self._float_option(
            config, "seconds", "TUTORIAL_ENDING_SECONDS", 10.0
        )
        fade_seconds = self._float_option(
            config, "fade", "TUTORIAL_ENDING_FADE_SECONDS", 1.0
        )

        fade_start = max(0.0, seconds - fade_seconds)

        if fade_seconds > 0.0 and elapsed > fade_start:
            self.fade = min(1.0, (elapsed - fade_start) / fade_seconds)
        else:
            self.fade = 0.0

        if elapsed >= seconds:
            self.fade = 1.0
            self._finish()

    def _float_option(self, config, key, setting_name, fallback):
        """Lê um número da cena, caindo no setting e depois no padrão."""
        value = config.get(key)
        if value is None:
            value = getattr(settings, setting_name, fallback)
        try:
            return float(value)
        except (TypeError, ValueError):
            return float(fallback)

    # ------------------------------------------------------------------
    # Movimento
    # ------------------------------------------------------------------
    def _move_player(self, dt):
        """Lê WASD, anda e resolve o empurrão.

        O PASSO É SEMPRE ACEITO. Quem decide o destino final é
        `_resolve_position`, e não uma checagem prévia: é essa inversão que faz
        o personagem escorregar em vez de travar.

        SUB-PASSO: o deslocamento é dividido em trechos menores que meio raio.
        Sem isso, um pico de delta time moveria o corpo mais que o diâmetro e
        ele atravessaria uma cerca de 5 px.
        """
        keys = pygame.key.get_pressed()

        horizontal = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        vertical = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(
            keys[pygame.K_w] or keys[pygame.K_UP]
        )

        self.moving = bool(horizontal or vertical)
        if not self.moving:
            # Zera o timer da caminhada. Sem isto, o próximo passo começaria no
            # meio da animação em vez do primeiro quadro.
            self._walk_timer = 0.0
            return

        self._update_facing(horizontal, vertical)
        self._walk_timer += dt

        length = math.hypot(horizontal, vertical)
        step = settings.TUTORIAL_PLAYER_SPEED * dt
        dx = horizontal / length * step
        dy = vertical / length * step

        # Trecho máximo: meio raio. Dois trechos por diâmetro é o mínimo para
        # garantir que nenhuma parede mais fina que o raio seja pulada.
        limit = max(1.0, self._radius() * 0.5)
        distance = math.hypot(dx, dy)
        substeps = max(1, int(math.ceil(distance / limit)))

        step_x = dx / substeps
        step_y = dy / substeps

        position = self.player_pos
        for _ in range(substeps):
            position = self._resolve_position(
                [position[0] + step_x, position[1] + step_y]
            )

        self.player_pos = position

    def _update_facing(self, horizontal, vertical):
        """Direção visual: o eixo dominante manda, o vertical ganha empate.

        AQUI NÃO HÁ INVERSÃO. `horizontal > 0` significa mover para a direita
        (+X na tela), e a direção "right" é a correta. A troca de lados acontece
        só na tabela de nomes de arquivo (_SPRITE_FALLBACKS), não aqui.
        """
        if abs(vertical) >= abs(horizontal):
            self.facing = "down" if vertical > 0 else "up"
        else:
            self.facing = "right" if horizontal > 0 else "left"

    # ------------------------------------------------------------------
    # Portas
    # ------------------------------------------------------------------
    def _inside_any_exit(self, cx, cy, radius):
        """True se o corpo encosta em ALGUMA porta.

        Usado só pela trava de entrada. Não dispara nada: apenas informa se o
        personagem ainda está sobre uma porta — e enquanto estiver, as portas
        seguem inertes.
        """
        for door in self.scene.get("doors", ()):
            if _circle_hits_rect(cx, cy, radius, door["rect"]):
                return True

        return False

    def _door_requirement(self, door):
        """Texto do requisito pendente da porta, ou "" se ela pode abrir.

        A REGRA VIVE AQUI, e não no estado de cada porta, porque é uma consulta
        sobre o mundo — "tenho arma?", "acabei os alvos?" —, não um dado do
        cenário. Um teste só, num lugar só.

        `TUTORIAL_COMBAT_REQUIRED = False` desliga todas as exigências de uma
        vez: é a válvula de escape se a lição travar o jogador.
        """
        if not _combat_required():
            return ""

        if door.get("requires_weapon") and not self.has_weapon:
            return "Pegue o brinquedo no quarto"

        if door.get("requires_targets") and not self.all_targets_hit():
            total = self.targets_total()
            hit = self.targets_hit()
            return f"Alvos: {hit} de {total} — clique para atirar"

        return ""

    def _check_exits(self):
        """Verifica as portas da cena atual.

        A TRAVA DE ENTRADA vem primeiro, e é o que impede o pingue-pongue: como
        o personagem NASCE no centro da porta de volta, sem a trava o primeiro
        frame já o devolveria para a cena anterior.

        REQUISITO PENDENTE: a porta avisa e não abre. O jogador continua livre
        para andar e tentar de novo — nada é consumido e nada é punido.

        DUAS ESPÉCIES DE PORTA, distinguidas por um campo:
          - `"ending": True` -> inicia a CINEMÁTICA final (não troca de cena);
          - `"target": <int>` -> troca de cena.
        """
        radius = self._radius()
        cx, cy = self.player_pos

        if self._exits_locked:
            if self._inside_any_exit(cx, cy, radius):
                return
            self._exits_locked = False

        for door in self.scene.get("doors", ()):
            if not _circle_hits_rect(cx, cy, radius, door["rect"]):
                continue

            requirement = self._door_requirement(door)
            if requirement:
                self._show_hint(requirement)
                return

            if door.get("ending"):
                self._begin_ending()
            else:
                self._begin_transition(door)
            return

    def _begin_transition(self, door):
        """Começa o fade para a cena de destino.

        Guarda a ORIGEM junto com o destino: é ela que permite calcular, na
        chegada, qual porta da cena nova corresponde à que o jogador atravessou.
        """
        if self._transition is not None or self.finished:
            return

        target = door.get("target")
        if target is None:
            # Porta sem destino e sem `ending`: dado inconsistente. Ignorar é
            # melhor que estourar KeyError no meio do jogo.
            return

        self._transition = (target, door.get("spawn"), self.index)

    def _finish(self):
        """Encerra a fase e avisa o chamador."""
        if self.finished:
            return
        self.finished = True
        if callable(self.on_finish):
            self.on_finish()

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface):
        """Desenha a cena na ordem correta de camadas.

        1. fundo
        2. ALVOS e BRINQUEDO       (pintura de parede e item de chão)
        3. personagem              (suprimido durante a cinemática)
        4. TIROS e estouros        (por cima do personagem)
        5. SOBREPOSIÇÕES           (telhado, copa, ônibus parado)
        6. CINEMÁTICA              (o ônibus partindo)
        7. marcadores de saída     (suprimidos durante a cinemática)
        8. MIRA                    (só com a arma na mão)
        9. depuração (F1)
        10. narração e aviso       (suprimidos durante a cinemática)
        11. fade

        A supressão do personagem em 3 é o que faz a cinemática funcionar: ele
        embarcou, não está mais na rua.
        """
        in_ending = self.ending is not None

        self._draw_background(surface)

        if not in_ending:
            self._draw_targets(surface)
            self._draw_pickups(surface)
            self._draw_player(surface)
            self._draw_shots(surface)

        self._draw_overlays(surface)
        self._draw_ending(surface)

        if not in_ending:
            self._draw_exit_markers(surface)
            self._draw_crosshair(surface)

        if self.show_debug:
            self._draw_debug(surface)

        if not in_ending:
            self._draw_narration(surface)

        self._draw_hint(surface)
        self._draw_fade(surface)

    def _draw_background(self, surface):
        """Arte da cena ou placeholder com chão, parede e nome da sala."""
        background = _load_background(
            self.scene.get("background", ()), surface.get_size()
        )

        if background is not None:
            surface.blit(background, (0, 0))
            return

        surface.fill(self.scene.get("wall", (40, 36, 40)))

        walkable = self.scene.get("walkable")
        if walkable is not None:
            pygame.draw.rect(
                surface, self.scene.get("floor", (90, 80, 76)), walkable
            )
            pygame.draw.rect(surface, (0, 0, 0), walkable, 3)

        for obstacle in self.scene.get("obstacles", ()):
            pygame.draw.rect(surface, (58, 48, 46), obstacle)
            pygame.draw.rect(surface, (0, 0, 0), obstacle, 2)

        # No placeholder, o obstáculo circular é desenhado como disco.
        for circle in self.scene.get("circles", ()):
            pygame.draw.circle(
                surface,
                (58, 48, 46),
                (int(circle[0]), int(circle[1])),
                int(circle[2]),
            )
            pygame.draw.circle(
                surface,
                (0, 0, 0),
                (int(circle[0]), int(circle[1])),
                int(circle[2]),
                2,
            )

        title_font = _font(settings.FONT_TITLE_SIZE)
        title = title_font.render(
            self.scene.get("title", ""), True, (220, 220, 220)
        )
        surface.blit(
            title, title.get_rect(center=(settings.WINDOW_WIDTH // 2, 84))
        )

        note_font = _font(settings.FONT_SMALL_SIZE)
        note = note_font.render(
            "placeholder: sprite da cena ainda não encontrada",
            True,
            (150, 150, 160),
        )
        surface.blit(
            note, note.get_rect(center=(settings.WINDOW_WIDTH // 2, 132))
        )

    def _draw_targets(self, surface):
        """Desenha os alvos da cena atual, intactos e acertados.

        Desenhados por PRIMITIVAS, sem PNG: três anéis concêntricos, como um
        alvo de feira. Um alvo é uma forma geométrica pura — não há arte a
        ganhar aqui, e o desenho escala com o raio declarado na cena.

        ACERTADO fica com o contorno apagado e um X no centro: o jogador vê de
        longe o que já resolveu, sem que o alvo suma e o cenário mude.
        """
        for index, target in enumerate(self.scene.get("targets", ())):
            center = target.get("center", (0, 0))
            cx = int(round(center[0]))
            cy = int(round(center[1]))

            radius = max(
                6,
                int(
                    round(
                        float(
                            target.get(
                                "radius",
                                _tune(
                                    "TUTORIAL_TARGET_RADIUS",
                                    _TARGET_RADIUS_FALLBACK,
                                ),
                            )
                        )
                    )
                ),
            )

            if self._target_state(index):
                pygame.draw.circle(surface, _TARGET_HIT, (cx, cy), radius, 2)
                arm = max(3, radius - 6)
                pygame.draw.line(
                    surface, _TARGET_HIT_CROSS,
                    (cx - arm, cy - arm), (cx + arm, cy + arm), 2,
                )
                pygame.draw.line(
                    surface, _TARGET_HIT_CROSS,
                    (cx - arm, cy + arm), (cx + arm, cy - arm), 2,
                )
                continue

            pygame.draw.circle(surface, _TARGET_RED, (cx, cy), radius)
            pygame.draw.circle(
                surface, _TARGET_WHITE, (cx, cy), max(2, int(radius * 0.66))
            )
            pygame.draw.circle(
                surface, _TARGET_RED, (cx, cy), max(1, int(radius * 0.33))
            )
            pygame.draw.circle(surface, _TARGET_OUTLINE, (cx, cy), radius, 2)

    def _draw_pickups(self, surface):
        """Desenha os itens coletáveis ainda não recolhidos.

        O item pulsa de leve para chamar atenção sem competir com a narração:
        o brinco é o único sinal de que aquilo é pegável.
        """
        for index, entry in enumerate(self.scene.get("pickups", ())):
            if (self.scene_key(), index) in self.taken_pickups:
                continue

            rect = entry.get("rect")
            if rect is None:
                continue

            image = _load_pickup_image(entry)

            if image is not None:
                surface.blit(image, rect)
            else:
                self._draw_pickup_placeholder(surface, rect)

            # Brilho de "coletável": anel que respira.
            pulse = 0.5 + 0.5 * math.sin(self._scene_time * 3.2)
            glow = pygame.Surface(
                (rect.width + 16, rect.height + 16), pygame.SRCALPHA
            )
            pygame.draw.ellipse(
                glow,
                (*_TOY_GLINT, int(40 + 70 * pulse)),
                glow.get_rect(),
                2,
            )
            surface.blit(glow, glow.get_rect(center=rect.center))

    def _draw_pickup_placeholder(self, surface, rect):
        """Brinquedo desenhado à mão: cano, corpo e cabo.

        Só aparece quando `brinquedo.png` não existe. Mantém a leitura de "arma
        de brinquedo" com quatro retângulos alinhados à caixa da cena, então
        trocar a arte por um PNG não muda o enquadramento.
        """
        w = rect.width
        h = rect.height

        # Corpo: faixa horizontal que ocupa a metade de cima.
        body = pygame.Rect(
            rect.left,
            rect.top + int(h * 0.22),
            int(w * 0.62),
            int(h * 0.34),
        )
        pygame.draw.rect(surface, _TOY_BODY, body, border_radius=3)

        # Cano: continuação à direita, mais fino e mais escuro.
        barrel = pygame.Rect(
            body.right,
            body.top + int(h * 0.08),
            rect.right - body.right,
            max(3, int(h * 0.18)),
        )
        pygame.draw.rect(surface, _TOY_BARREL, barrel, border_radius=2)

        # Cabo: desce do lado esquerdo do corpo.
        grip = pygame.Rect(
            body.left + int(w * 0.10),
            body.bottom,
            max(3, int(w * 0.22)),
            rect.bottom - body.bottom,
        )
        pygame.draw.rect(surface, _TOY_GRIP, grip, border_radius=2)

        # Um brilho no cano, para ler como brinquedo e não como ferramenta.
        pygame.draw.line(
            surface,
            _TOY_GLINT,
            (barrel.left + 2, barrel.top + 1),
            (barrel.right - 2, barrel.top + 1),
            1,
        )

    def _draw_shots(self, surface):
        """Desenha os projéteis e os estouros de acerto.

        O tiro é um ponto luminoso com um halo: pequeno o bastante para não
        poluir, grande o bastante para ser seguido a olho.
        """
        shot_radius = _tune("TUTORIAL_SHOT_RADIUS", _SHOT_RADIUS_FALLBACK)

        for shot in self.shots:
            x = int(round(shot["pos"][0]))
            y = int(round(shot["pos"][1]))

            pygame.draw.circle(
                surface, _SHOT_GLOW, (x, y), int(round(shot_radius)) + 3
            )
            pygame.draw.circle(
                surface, _SHOT_CORE, (x, y), int(round(shot_radius))
            )

        for flash in self._hit_flashes:
            progress = 1.0 - (flash["life"] / _HIT_FLASH_SECONDS)
            radius = int(round(6 + _HIT_FLASH_GROWTH * progress))
            alpha = max(0, int(200 * (1.0 - progress)))

            burst = pygame.Surface(
                (radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA
            )
            pygame.draw.circle(
                burst,
                (*_SHOT_CORE, alpha),
                (radius + 2, radius + 2),
                radius,
                2,
            )
            surface.blit(
                burst,
                burst.get_rect(
                    center=(int(flash["pos"][0]), int(flash["pos"][1]))
                ),
            )

    def _draw_crosshair(self, surface):
        """Mira na posição do mouse, quando a arma está na mão.

        Só com a arma equipada: antes disso, uma mira na tela prometeria um
        gesto que o jogo ainda não aceita.
        """
        if not self.has_weapon or self.ending is not None:
            return

        x, y = viewport.mouse_position()
        x = int(x)
        y = int(y)

        pygame.draw.circle(surface, _CROSSHAIR, (x, y), 9, 1)
        pygame.draw.line(surface, _CROSSHAIR, (x - 14, y), (x - 4, y), 1)
        pygame.draw.line(surface, _CROSSHAIR, (x + 4, y), (x + 14, y), 1)
        pygame.draw.line(surface, _CROSSHAIR, (x, y - 14), (x, y - 4), 1)
        pygame.draw.line(surface, _CROSSHAIR, (x, y + 4), (x, y + 14), 1)

    def _overlay_rect(self, entry, image):
        """Retângulo onde a sobreposição é desenhada.

        `center` tem prioridade sobre `topleft`; sem nenhum dos dois, o canto
        superior esquerdo é (0, 0).
        """
        rect = image.get_rect()

        center = entry.get("center")
        if center is not None:
            rect.center = (int(round(center[0])), int(round(center[1])))
            return rect

        topleft = entry.get("topleft", (0, 0))
        rect.topleft = (int(round(topleft[0])), int(round(topleft[1])))
        return rect

    def _draw_overlays(self, surface):
        """Desenha telhado, copa e ônibus parado POR CIMA do personagem.

        Não colide e não bloqueia: é arte pura. O que esconde o personagem é a
        ordem de desenho, não a geometria.

        `hide_on_ending` é o que evita DOIS ônibus: o parado some no instante em
        que a cinemática começa, e a animação assume o lugar dele.
        """
        overlays = self.scene.get("overlays", ())
        if not overlays:
            return

        in_ending = self.ending is not None

        bg_factor = _background_factor(
            self.scene.get("background", ()), surface.get_size()
        )

        for entry in overlays:
            if in_ending and entry.get("hide_on_ending"):
                continue

            image = _load_overlay(entry, bg_factor)
            if image is None:
                continue

            rect = self._overlay_rect(entry, image)
            surface.blit(image, rect)

            # Contorno no F1: sem ele não há como saber onde a arte caiu sem
            # ficar adivinhando coordenada.
            if self.show_debug:
                pygame.draw.rect(surface, settings.MAGENTA, rect, 1)

    def _draw_ending(self, surface):
        """Desenha o ônibus partindo, por cima de tudo do mundo.

        O ciclo é puro módulo: `int(elapsed * fps) % len(frames)`. O quarto
        quadro é seguido do primeiro, e assim por diante até o tempo acabar.

        O FATOR é o do FUNDO desta cena multiplicado pelo `scale` da
        configuração — o mesmo raciocínio das sobreposições.

        `drift_x` desloca o desenho para a direita proporcionalmente ao tempo,
        e é o que transforma "quatro quadros de um ônibus" em "um ônibus
        saindo".
        """
        if self.ending is None:
            return

        config = self.ending["config"]

        frames = _load_ending_frames(config)
        if not frames:
            # Sem arte, a cinemática ainda roda pelo tempo previsto e a fase
            # termina. Travar num preto seria pior.
            return

        fps = self._float_option(config, "fps", "TUTORIAL_ENDING_FPS", 6.0)
        fps = max(0.1, fps)

        index = int(self.ending["elapsed"] * fps) % len(frames)
        frame = frames[index]

        bg_factor = _background_factor(
            self.scene.get("background", ()), surface.get_size()
        )
        multiplier = self._float_option(
            config, "scale", "TUTORIAL_ENDING_SCALE", 1.0
        )
        factor = max(0.01, bg_factor * multiplier)

        image = _scaled_ending_frame(frame, factor)

        drift = self._float_option(
            config, "drift_x", "TUTORIAL_ENDING_DRIFT_X", 0.0
        )
        offset_x = drift * self.ending["elapsed"]

        center = config.get("center")

        if center is not None:
            rect = image.get_rect(
                center=(
                    int(round(center[0] + offset_x)),
                    int(round(center[1])),
                )
            )
        else:
            topleft = config.get("topleft", (0, 0))
            rect = image.get_rect(
                topleft=(
                    int(round(topleft[0] + offset_x)),
                    int(round(topleft[1])),
                )
            )

        surface.blit(image, rect)

        if self.show_debug:
            pygame.draw.rect(surface, settings.MAGENTA, rect, 1)

    def _draw_exit_markers(self, surface):
        """Brilho e seta nas saídas da cena atual.

        Desenhado DEPOIS das sobreposições: o aviso precisa ficar legível mesmo
        quando um telhado cobre aquela parte da rua.

        A COR IDENTIFICA A FUNÇÃO: amarelo avança, CIANO volta. A porta final
        (do ônibus) usa amarelo, como as demais de ida.

        PORTA COM REQUISITO PENDENTE pisca com metade da intensidade: o mesmo
        brilho, mais apagado, avisa "existe, mas ainda não abre".
        """
        if self.fade > 0.5:
            return

        targets = []

        for door in self.scene.get("doors", ()):
            targets.append((door["rect"], bool(door.get("back")), door))

        if not targets:
            return

        pulse = 0.5 + 0.5 * math.sin(self._scene_time * 4.0)

        for rect, is_back, door in targets:
            distance = math.hypot(
                rect.centerx - self.player_pos[0],
                rect.centery - self.player_pos[1],
            )

            if distance > _EXIT_MARK_RADIUS:
                continue

            nearness = 1.0 - (distance / _EXIT_MARK_RADIUS)
            alpha = max(0, min(255, int(60 + 140 * nearness * pulse)))

            color = (
                _BACK_DOOR_COLOR
                if is_back
                else settings.TUTORIAL_DEBUG_DOOR_COLOR
            )

            if self._door_requirement(door):
                alpha = max(20, alpha // 2)

            marker = pygame.Surface(rect.size, pygame.SRCALPHA)
            marker.fill((*color, alpha))
            surface.blit(marker, rect)

            size = 16
            arrow = pygame.Surface(
                (size * 2 + 4, size * 2 + 4), pygame.SRCALPHA
            )
            pygame.draw.polygon(
                arrow,
                (*settings.UI_HIGHLIGHT, min(255, alpha + 40)),
                [
                    (size + 2, 2),
                    (2, size + 2 + size // 2),
                    (size * 2 + 2, size + 2 + size // 2),
                ],
            )
            surface.blit(arrow, arrow.get_rect(center=rect.center))

    def _current_kind(self):
        """Qual animação toca agora: "walk" se move, "idle" se está parado."""
        return "walk" if self.moving else "idle"

    def _draw_player(self, surface):
        """Desenha o Caleb: sprite quando existe, desenho de reserva se não.

        O sprite é ancorado pelo PÉ (midbottom) no FUNDO DO CÍRCULO de colisão.
        Assim, mudar o raio ou a escala deixa o personagem maior ou menor sem
        tirar o pé do chão.
        """
        feet_x, feet_y = self._feet_position()

        kind = self._current_kind()
        frames, mirrored = _load_animation(self.character, self.facing, kind)

        if frames:
            index = 0

            # Animação só avança quando há mais de um quadro E quando se está
            # andando. O repouso mostra sempre o primeiro quadro: `idle` é pose,
            # não ciclo.
            if kind == "walk" and self.moving and len(frames) > 1:
                fps = max(0.1, settings.TUTORIAL_WALK_ANIM_FPS)
                index = int(self._walk_timer * fps) % len(frames)

            frame = _scaled_frame(frames[min(index, len(frames) - 1)], mirrored)

            shadow_width = max(
                int(self._radius() * 2), int(frame.get_width() * 0.7)
            )
            shadow = pygame.Surface((shadow_width, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
            surface.blit(shadow, shadow.get_rect(center=(feet_x, feet_y - 2)))

            surface.blit(frame, frame.get_rect(midbottom=(feet_x, feet_y)))
            return

        self._draw_player_placeholder(surface, feet_x, feet_y)

    def _draw_player_placeholder(self, surface, feet_x, feet_y):
        """Figura simples, na cor do personagem.

        Só aparece quando NENHUM sprite foi encontrado em nenhuma direção.
        """
        radius = self._radius()
        width = max(6, int(round(radius * 2)))
        total_height = max(10, int(round(radius * 2.6)))
        color = _CHARACTER_COLORS.get(self.character, (200, 200, 200))

        shadow = pygame.Surface((width + 10, 12), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 90), shadow.get_rect())
        surface.blit(shadow, shadow.get_rect(center=(feet_x, feet_y - 2)))

        body_height = int(total_height * 0.62)
        body = pygame.Rect(0, 0, width, body_height)
        body.midbottom = (feet_x, feet_y)
        pygame.draw.rect(surface, color, body, border_radius=4)
        pygame.draw.rect(surface, (20, 20, 24), body, 2, border_radius=4)

        head_radius = max(4, int(round(radius * 0.6)))
        head_center = (feet_x, body.top - head_radius + 2)
        pygame.draw.circle(surface, (226, 200, 176), head_center, head_radius)
        pygame.draw.circle(surface, (20, 20, 24), head_center, head_radius, 2)

        dx, dy = _FACING_VECTORS[self.facing]
        pygame.draw.line(
            surface,
            (20, 20, 24),
            head_center,
            (
                head_center[0] + dx * head_radius,
                head_center[1] + dy * head_radius,
            ),
            2,
        )

    def _draw_debug(self, surface):
        """F1: geometria, alvos, itens, portas e corpo de colisão.

        LEGENDA DAS CORES
          verde    -> área caminhável e obstáculos RETANGULARES
          CIANO    -> obstáculos CIRCULARES (traço de círculo)
          VERMELHO -> alvos, com o raio de acerto
          AMARELO  -> brinquedo (caixa de coleta)
                     e porta de IDA
          ciano    -> porta de VOLTA (faixa preenchida)
          magenta  -> área ocupada por sobreposição ou cinemática
          branco   -> círculo do corpo do Caleb (raio + folga)

        RODEIA O ALVO com o raio exato: é este círculo que decide o acerto, e
        ele é invisível no jogo normal — sem o F1 não há como calibrar.
        """
        walkable = self.scene.get("walkable")
        if walkable is not None:
            pygame.draw.rect(
                surface, settings.TUTORIAL_DEBUG_COLOR, walkable, 2
            )

        for obstacle in self.scene.get("obstacles", ()):
            pygame.draw.rect(
                surface, settings.TUTORIAL_DEBUG_COLOR, obstacle, 2
            )

        for circle in self.scene.get("circles", ()):
            pygame.draw.circle(
                surface,
                _CIRCLE_DEBUG_COLOR,
                (int(circle[0]), int(circle[1])),
                int(circle[2]),
                2,
            )

        # Alvos: o raio de acerto, e o índice para conferir contra a tabela.
        info_font = _font(settings.FONT_SMALL_SIZE)

        for index, target in enumerate(self.scene.get("targets", ())):
            center = target.get("center", (0, 0))
            radius = max(
                6,
                int(
                    round(
                        float(
                            target.get(
                                "radius",
                                _tune(
                                    "TUTORIAL_TARGET_RADIUS",
                                    _TARGET_RADIUS_FALLBACK,
                                ),
                            )
                        )
                    )
                ),
            )
            cx = int(round(center[0]))
            cy = int(round(center[1]))

            pygame.draw.circle(surface, settings.RED, (cx, cy), radius, 2)

            label = info_font.render(str(index), True, settings.RED)
            surface.blit(label, label.get_rect(center=(cx, cy)))

        # Brinquedos: a caixa de coleta.
        for entry in self.scene.get("pickups", ()):
            rect = entry.get("rect")
            if rect is not None:
                pygame.draw.rect(surface, settings.UI_HIGHLIGHT, rect, 2)

        for door in self.scene.get("doors", ()):
            color = (
                _BACK_DOOR_COLOR
                if door.get("back")
                else settings.TUTORIAL_DEBUG_DOOR_COLOR
            )
            pygame.draw.rect(surface, color, door["rect"], 2)

            # Marca o CENTRO da porta: é exatamente ali que o personagem nasce
            # quando chega de outra cena.
            pygame.draw.circle(
                surface, color,
                (door["rect"].centerx, door["rect"].centery), 3,
            )

        # Corpo de colisão: o círculo que realmente decide onde ele bate. É o
        # raio + folga, então em contato com uma parede o contorno branco fica
        # meio pixel fora dela — é assim mesmo que o empurrão trabalha.
        if self.ending is None:
            pygame.draw.circle(
                surface,
                settings.WHITE,
                (int(self.player_pos[0]), int(self.player_pos[1])),
                int(round(self._radius() + self._skin())),
                1,
            )

        overlays = len(self.scene.get("overlays", ()))
        circles = len(self.scene.get("circles", ()))
        lock = "portas travadas" if self._exits_locked else "portas ativas"
        bg_factor = _background_factor(
            self.scene.get("background", ()), surface.get_size()
        )
        overlay_mult = getattr(settings, "TUTORIAL_OVERLAY_SCALE", 1.0)

        if self.ending is not None:
            config = self.ending["config"]
            seconds = self._float_option(
                config, "seconds", "TUTORIAL_ENDING_SECONDS", 10.0
            )
            frames = len(_load_ending_frames(config))
            state = (
                f"CINEMATICA {self.ending['elapsed']:.1f}/{seconds:.1f}s  "
                f"{frames} quadro(s)"
            )
        else:
            state = (
                f"pos ({int(self.player_pos[0])}, {int(self.player_pos[1])})  "
                f"raio {self._radius():.1f}+{self._skin():.1f}  "
                f"olhando {self.facing}  "
                f"anim {self._current_kind()}  "
                f"arma {'SIM' if self.has_weapon else 'nao'}  "
                f"alvos {self.targets_hit()}/{self.targets_total()}  "
                f"tiros {len(self.shots)}  "
                f"{lock}"
            )

        label = (
            f"cena {self.index + 1}/{len(self.scenes)}  "
            f"[{self.scene_key()}]  "
            f"{state}  "
            f"circ {circles}  "
            f"overlays {overlays}  "
            f"fundo x{bg_factor:.2f} (art x{overlay_mult:.2f})"
        )
        image = info_font.render(label, True, settings.WHITE)
        surface.blit(
            image, (settings.HUD_MARGIN_X, settings.WINDOW_HEIGHT - 48)
        )

        status = player_sprite_status()
        color = (150, 255, 150) if "AUSENTE" not in status else (255, 140, 140)
        image = info_font.render(status, True, color)
        surface.blit(
            image, (settings.HUD_MARGIN_X, settings.WINDOW_HEIGHT - 28)
        )

    def _draw_narration(self, surface):
        """Linhas de narração num painel escuro no rodapé."""
        lines = self.scene.get("narration", ())
        if not lines:
            return

        font = _font(settings.FONT_BODY_SIZE)
        small_font = _font(settings.FONT_SMALL_SIZE)
        padding = settings.TUTORIAL_NARRATION_PADDING
        max_width = settings.TUTORIAL_NARRATION_MAX_WIDTH

        wrapped = []
        for line in lines:
            wrapped.extend(self._wrap(line, font, max_width))

        line_height = font.get_linesize()
        panel_height = len(wrapped) * line_height + padding * 2
        panel_width = max_width + padding * 2

        panel = pygame.Rect(0, 0, panel_width, panel_height)
        panel.midbottom = (
            settings.WINDOW_WIDTH // 2,
            settings.TUTORIAL_NARRATION_Y + panel_height // 2,
        )

        overlay = pygame.Surface(panel.size, pygame.SRCALPHA)
        overlay.fill((*settings.UI_OVERLAY_COLOR, 170))
        surface.blit(overlay, panel)

        pygame.draw.rect(
            surface,
            settings.UI_BUTTON_BORDER,
            panel,
            width=settings.UI_LINE_WIDTH,
            border_radius=settings.UI_BOX_RADIUS,
        )

        y = panel.top + padding
        for line in wrapped:
            image = font.render(line, True, settings.UI_TEXT)
            surface.blit(image, (panel.left + padding, y))
            y += line_height

        hint = self._exit_hint()
        if hint:
            image = small_font.render(hint, True, settings.UI_HIGHLIGHT)
            surface.blit(
                image,
                image.get_rect(
                    midbottom=(settings.WINDOW_WIDTH // 2, panel.top - 8)
                ),
            )

    def _draw_hint(self, surface):
        """Aviso transitório, acima da narração.

        Fica separado da narração porque tem outra vida útil: a narração é do
        cenário e fica; o aviso responde a uma tentativa e some. Misturar os
        dois faria a dica da sala piscar toda vez que o jogador encostasse numa
        porta trancada.
        """
        if self._hint_left <= 0.0 or not self._hint_text:
            return

        font = _font(settings.FONT_BODY_SIZE)
        image = font.render(self._hint_text, True, settings.UI_HIGHLIGHT)
        rect = image.get_rect(
            center=(settings.WINDOW_WIDTH // 2, settings.WINDOW_HEIGHT - 168)
        )

        backdrop = pygame.Surface(
            (rect.width + 28, rect.height + 14), pygame.SRCALPHA
        )
        backdrop.fill((*settings.UI_OVERLAY_COLOR, 190))
        surface.blit(backdrop, backdrop.get_rect(center=rect.center))
        surface.blit(image, rect)

    def _exit_hint(self):
        """Texto curto da saída principal da cena atual.

        Sempre aponta para ADIANTE — usa doors[0], que por contrato é a porta de
        ida. Quando existe requisito pendente, a dica troca o "siga em frente"
        pelo requisito: é a mesma linha, resolvendo o problema do momento.
        """
        doors = self.scene.get("doors", ())
        if not doors:
            return ""

        requirement = self._door_requirement(doors[0])
        if requirement:
            return requirement

        if doors[0].get("hint"):
            return f"Siga em frente para {doors[0]['hint']}"

        return ""

    def _wrap(self, text, font, max_width):
        """Quebra o texto por palavra, para caber na largura dada."""
        if not text:
            return [""]

        words = text.split(" ")
        lines = []
        current = ""

        for word in words:
            candidate = word if not current else f"{current} {word}"
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word

        if current:
            lines.append(current)

        return lines

    def _draw_fade(self, surface):
        """Camada preta do fade entre cenas e no fim da cinemática."""
        if self.fade <= 0.0:
            return

        alpha = int(max(0.0, min(1.0, self.fade)) * 255)
        if alpha <= 0:
            return

        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, alpha))
        surface.blit(overlay, (0, 0))