"""
core/tutorial_phase.py
FASE TUTORIAL jogável: do quarto até o ônibus, sem nenhum menu.

O QUE ESTE MÓDULO É
Um mini-jogo dentro do jogo: seis salas em sequência, movimento WASD, colisão
com paredes e mobília, animação de caminhada e de repouso, fade preto na troca
de cena, marcador nas saídas, camada de sobreposição, narração no rodapé e
calibração por F1. Não conhece o StateManager, não conhece save e não desenha
HUD de combate — recebe um personagem, roda, e avisa quando termina.

POR QUE AUTOSSUFICIENTE
A fase não usa Camera nem Player nem WorldMap. As salas têm o tamanho da tela e
não têm scroll; reutilizar a câmera do combate traria o clamp de bordas do mundo
(2560x1440) e a fase passaria a rolar sem motivo.

--------------------------------------------------------------------------
COLISÃO: O CORPO É UM CÍRCULO
--------------------------------------------------------------------------
O corpo do Caleb é um CÍRCULO de raio settings.TUTORIAL_PLAYER_RADIUS.

Por que círculo: um retângulo trava nos cantos. Ao contornar a quina de uma
cama, o retângulo encosta com o vértice e o personagem para de repente; o
círculo desliza pela mesma quina sem solavanco.

QUATRO CONSEQUÊNCIAS QUE MUDAM O CÓDIGO:
1. Estar dentro da área caminhável significa que o CÍRCULO INTEIRO cabe — o
   teste é `centro ± raio` contra os quatro lados, não um `Rect.contains`.
2. Bater num RETÂNGULO é a distância do centro ao PONTO MAIS PRÓXIMO do
   retângulo, comparada ao raio. Não é `colliderect`.
3. Bater em OUTRO CÍRCULO é a distância entre os centros comparada à SOMA dos
   raios. É a checagem mais simples das três e a que melhor corresponde a um
   tronco de árvore ou a um poste.
4. O sprite é ancorado no FUNDO do círculo: o pé fica em `player_y + raio`.

DUAS FAMÍLIAS DE OBSTÁCULO NA CENA
  obstacles  -> retângulos (cerca, cama, bancada)
  circles    -> tuplas (centro_x, centro_y, raio) — tronco, poste, barril

A escolha é pela ARTE. Um tronco redondo dentro de uma caixa bloqueia os quatro
cantos vazios e o personagem para no ar; com círculo, ele encosta onde o desenho
termina.

O raio declarado na cena é do OBSTÁCULO. O corpo soma o próprio raio: um tronco
de raio 82 é contornado a 82 + 14 = 96 px do centro.

--------------------------------------------------------------------------
UM ÚNICO FATOR DE AMPLIAÇÃO POR CENA — A CHAVE DESTE ARQUIVO
--------------------------------------------------------------------------
Fundo, sobreposições e personagem precisam compartilhar a MESMA unidade de
pixel, senão o telhado fica gigante sobre uma rua pequena.

Por isso o fator de ampliação é calculado UMA vez por cena, em
`_background_factor()`, a partir do tamanho NATIVO da arte do fundo e do modo de
preenchimento (settings.TUTORIAL_BG_FILL_MODE):

    "height" -> factor = 720 / altura_nativa   (com o limite de largura)
    "cover"  -> factor = maior quociente
    "fit"    -> factor = menor quociente

Esse número é a "escala da cena". Ele é usado em dois lugares:

  1. no fundo, para ampliar a arte até preencher a tela;
  2. nas SOBREPOSIÇÕES, multiplicado por settings.TUTORIAL_OVERLAY_SCALE.

BUG QUE ISSO CORRIGE
Uma versão anterior usava um fator ABSOLUTO para as sobreposições (4.615),
copiado da arte do quarto (156 -> 720). Funciona no quarto e falha em qualquer
outra cena: o fundo da rua tem outra resolução, e o fator fixo ampliava o
telhado muito além da proporção. Derivar do fundo resolve por construção.

--------------------------------------------------------------------------
CAMADA DE SOBREPOSIÇÃO: O QUE FICA POR CIMA DO PERSONAGEM
--------------------------------------------------------------------------
Alguma arte precisa cobrir o personagem — o telhado de uma casa na rua, a copa
de uma árvore. Isso não é fundo (ficaria atrás) nem obstáculo (bloquearia o
passo): é uma terceira camada, desenhada DEPOIS do corpo do Caleb.

A ORDEM DE DESENHO da cena é, nesta sequência:

    1. FUNDO (arte da sala)
    2. PERSONAGEM
    3. SOBREPOSIÇÕES  <- telhado, copa: cobrem o personagem
    4. MARCADORES DE SAÍDA
    5. DEPURAÇÃO (F1)
    6. NARRAÇÃO
    7. FADE

Os MARCADORES vêm DEPOIS das sobreposições de propósito: são aviso de
interface, não arte de cenário.

As sobreposições NÃO colidem. Quem bloqueia é `obstacles` / `circles`.

--------------------------------------------------------------------------
PORTAS DE IDA E DE VOLTA — E A TRAVA DE ENTRADA
--------------------------------------------------------------------------
Cada cena a partir do corredor tem DUAS portas: uma avança, outra retorna.

Quando a porta de volta fica onde o personagem nasce, o primeiro
`_check_exits()` já a detectaria e a fase voltaria uma cena no mesmo frame — e
de novo, e de novo, em pingue-pongue infinito.

A TRAVA DE ENTRADA resolve: ao carregar uma cena, `_exits_locked` vira True e
TODAS as saídas ficam inertes até o personagem sair de todos os retângulos de
saída. Efeito prático: você nasce DENTRO da porta de volta, vê o brilho ciano
ali e, ao dar o primeiro passo para fora, as portas passam a valer.

--------------------------------------------------------------------------
DUAS ANIMAÇÕES POR DIREÇÃO: WALK E IDLE
--------------------------------------------------------------------------
    andando   -> sequência `walk`
    parado    -> sequência `idle`

Parado no meio do movimento, o personagem precisa voltar ao repouso. Uma versão
anterior carregava SÓ `walk` e, ao parar, fixava o índice em 0 — mostrando o
primeiro quadro da caminhada para sempre.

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
refresh() reaplica settings e cenas SEM perder a posição do personagem: mexa no
raio, na escala, num retângulo, num CÍRCULO ou no `topleft` de uma arte, aperte
F4 e a mudança aparece na hora.

Duas coisas do refresh() que parecem detalhe e não são:
1. `tutorial_scenes.build_scenes()` por ATRIBUTO DE MÓDULO, nunca por nome
   importado — `from x import build_scenes` congelaria a função antiga.
2. Os caches de arte são limpos, inclusive o de FATOR do fundo.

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
aparecer. Durante o fade a entrada é ignorada. Se a porta trouxer "spawn", a
nova cena começa naquele ponto; sem ele, usa o spawn da cena.

--------------------------------------------------------------------------
SEM MENU, DE PROPÓSITO
--------------------------------------------------------------------------
Nenhuma tecla abre pausa, confirmação ou seleção. ESC não faz nada. A única
tecla de serviço é F1. F4 e SHIFT+F4 são tratados pelo Game, não aqui.
"""

import math

import pygame

from config import settings
from world import tutorial_scenes


# ---------------------------------------------------------------------------
# Caches de módulo
# ---------------------------------------------------------------------------
_FONT_CACHE = {}
_BG_CACHE = {}          # (caminho, tamanho) -> fundo escalado
_BG_FACTOR_CACHE = {}   # (caminho, tamanho) -> fator de ampliação da cena
_OVERLAY_CACHE = {}     # (caminho, tamanho) -> sobreposição escalada
_FRAME_CACHE = {}       # (id do quadro, tamanho, espelhado) -> quadro pronto

# Chaveados por (personagem, direção, tipo), onde tipo é "walk" ou "idle".
# A SEPARAÇÃO POR TIPO é o que permite andar e parar mostrarem animações
# diferentes: uma versão anterior tinha uma chave só por direção e a segunda
# animação sobrescrevia a primeira.
_PLAYER_CACHE = {}      # (ch, direção, tipo) -> (lista de quadros, espelhado)
_PLAYER_BASE = {}       # (ch, direção, tipo) -> base usada ("down", "side_left")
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

# Cor da porta de VOLTA. Distinta do amarelo da ida para o jogador saber, sem
# ler texto, qual das duas o faz recuar. CIANO já existe em settings.
_BACK_DOOR_COLOR = settings.CYAN

# Cor do contorno dos obstáculos CIRCULARES no F1. CIANO, como a porta de volta,
# mas em TRAÇO FINO de círculo — a porta é uma faixa preenchida. A forma
# distingue os dois; a cor é reaproveitada para não inventar constante nova.
_CIRCLE_DEBUG_COLOR = settings.CYAN

# ---------------------------------------------------------------------------
# Varredura de índices: começam em 0
# ---------------------------------------------------------------------------
# COMEÇA EM 0. Os arquivos do projeto usam `_0` e `_1`, e uma varredura `_1.._8`
# carregava só o segundo quadro. Indo de 0 a 8, os dois padrões de nomenclatura
# funcionam sem configuração.
_WALK_INDEXES = tuple(range(0, 9))
_IDLE_INDEXES = tuple(range(0, 5))

_KIND_INDEXES = {
    "walk": _WALK_INDEXES,
    "idle": _IDLE_INDEXES,
}

# Tipos que compõem a animação do personagem.
_KINDS = ("walk", "idle")

# ---------------------------------------------------------------------------
# TABELA DE TRADUÇÃO: direção na tela -> nomes de base, em ordem de preferência
# ---------------------------------------------------------------------------
# Cada item é (base, espelhar_horizontalmente). O primeiro que tiver arte vence.
#
# !!! ATENÇÃO — OS LADOS ESTÃO INVERTIDOS DE PROPÓSITO !!!
#
# Os arquivos `side_left` e `side_right` estão batizados ao contrário do que
# desenham:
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
# Caches
# ---------------------------------------------------------------------------
def clear_caches():
    """Descarta fontes e artes em memória.

    Chamado no refresh(). Sem isto, um PNG recém-adicionado não apareceria: o
    cache é indexado por caminho e o caminho não muda quando o arquivo surge.

    O _BG_FACTOR_CACHE também é limpo, e isso importa: ele guarda o fator de
    ampliação de CADA fundo. Trocada a arte da rua, o fator muda — e um fator
    velho em cache ampliaria o telhado na proporção errada.
    """
    _FONT_CACHE.clear()
    _BG_CACHE.clear()
    _BG_FACTOR_CACHE.clear()
    _OVERLAY_CACHE.clear()
    _FRAME_CACHE.clear()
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
    """Pastas das artes de SALA e de SOBREPOSIÇÃO, em ordem de preferência."""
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
    """Arquivo de arte de SALA ou de SOBREPOSIÇÃO, ou None."""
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
    a tela, e as sobreposições usam o mesmo número para manter a proporção.

    Três modos, todos com fator ÚNICO — aplicado igual em largura e altura, que
    é o que impede deformar a arte:

    "height" -> fator pela ALTURA, mas limitado pela largura (uma arte
                panorâmica não pode sair cortada nas laterais).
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

    É a peça que faz as sobreposições ficarem na proporção certa. Cada cena tem
    o seu fator — 720 / altura nativa da arte do fundo, no modo "height" —, e
    derivar daqui evita o erro de copiar um número de outra cena.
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

    O fator é aplicado IGUAL em largura e altura: é o que impede esticar o
    personagem para caber numa caixa.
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

    Três casos, resolvidos pelo PONTO MAIS PRÓXIMO:
      1. centro dentro do retângulo -> distância 0, bate sempre;
      2. centro fora, na diagonal  -> o ponto próximo é um vértice;
      3. centro fora, de frente    -> o ponto próximo é o pé da perpendicular.

    Usar o ponto mais próximo resolve os três sem caso especial, e é o que faz
    a quina virar uma curva em vez de uma aresta.
    """
    nearest_x = max(rect.left, min(cx, rect.right))
    nearest_y = max(rect.top, min(cy, rect.bottom))

    dx = cx - nearest_x
    dy = cy - nearest_y

    return (dx * dx + dy * dy) < (radius * radius)


def _circle_hits_circle(cx, cy, radius, circle):
    """True se o corpo encosta num obstáculo CIRCULAR.

    `circle` é a tupla (centro_x, centro_y, raio_do_obstáculo).

    A regra é a soma dos raios: dois círculos se tocam quando a distância entre
    os centros é menor que R1 + R2. Não há ponto mais próximo a calcular, não há
    caso especial de canto — é por isso que uma árvore se comporta tão bem como
    círculo e tão mal como caixa.

    Comparação em distância AO QUADRADO: evita a raiz quadrada, que é a
    operação cara, e o sinal é o mesmo porque tudo é positivo.
    """
    ox, oy, obstacle_radius = circle[0], circle[1], circle[2]
    reach = radius + obstacle_radius

    dx = cx - ox
    dy = cy - oy

    return (dx * dx + dy * dy) < (reach * reach)


# ---------------------------------------------------------------------------
# Fase
# ---------------------------------------------------------------------------
class TutorialPhase:
    """A sequência jogável do quarto ao ônibus.

    Ciclo de uso (feito pelo TutorialState):
        handle_events(events)
        update(dt)
        draw(surface)

    `is_finished()` vira True quando o personagem chega à zona final do ônibus.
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
        self._transition = None     # (indice_destino, spawn_ou_None)
        self.finished = False
        self.show_debug = False

        self._scene_time = 0.0

        # Trava de entrada: True enquanto as saídas estão inertes logo após
        # carregar uma cena.
        self._exits_locked = True

        self._enter_scene(0)

    # ------------------------------------------------------------------
    # Corpo e colisão
    # ------------------------------------------------------------------
    def _radius(self):
        """Raio do corpo de colisão, em px."""
        try:
            return max(
                1.0, float(getattr(settings, "TUTORIAL_PLAYER_RADIUS", 14.0))
            )
        except (TypeError, ValueError):
            return 14.0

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

    def _blocked(self, position):
        """True se o CÍRCULO centrado em `position` não pode ocupar ali.

        QUATRO TESTES, nesta ordem:

        1. CONTEÚDO NA ÁREA CAMINHÁVEL. O círculo INTEIRO precisa caber: por
           isso `centro ± raio` contra os quatro lados, e não `contains` de
           Rect (que testaria só o centro).
        2. OBSTÁCULOS RETANGULARES (`obstacles`): ponto mais próximo.
        3. OBSTÁCULOS CIRCULARES (`circles`): soma dos raios.
        4. Nada bateu -> pode ocupar.

        A ordem não altera o resultado (basta um teste positivo para bloquear),
        mas ler nesta sequência deixa claro que existem duas famílias de
        obstáculo.
        """
        radius = self._radius()
        cx = float(position[0])
        cy = float(position[1])

        walkable = self.scene.get("walkable")
        if walkable is None:
            return True

        if cx - radius < walkable.left or cx + radius > walkable.right:
            return True
        if cy - radius < walkable.top or cy + radius > walkable.bottom:
            return True

        for obstacle in self.scene.get("obstacles", ()):
            if _circle_hits_rect(cx, cy, radius, obstacle):
                return True

        for circle in self.scene.get("circles", ()):
            if _circle_hits_circle(cx, cy, radius, circle):
                return True

        return False

    # ------------------------------------------------------------------
    # Recarga ao vivo
    # ------------------------------------------------------------------
    def refresh(self):
        """Reaplica settings e cenas SEM perder a posição do personagem.

        É o coração da calibragem ao vivo: mexa no raio, na escala, num
        retângulo, num círculo de obstáculo ou no `topleft` de uma
        sobreposição, aperte F4 e a mudança aparece embaixo dele.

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

        self._clamp_into_walkable()

    def _clamp_into_walkable(self):
        """Traz o corpo para dentro da área caminhável, se ele ficou fora.

        Serve de rede de segurança: um `spawn` mal configurado, um raio
        aumentado no F4, ou um CÍRCULO de obstáculo novo em cima do ponto de
        nascimento deixariam o corpo preso. A busca vai em direção ao centro,
        em passos crescentes — o mais perto possível do ponto original.

        ATENÇÃO: se isto está corrigindo o spawn com frequência, o valor no
        tutorial_scenes.py está errado. O correto é nascer num ponto válido.
        """
        if not self._blocked(self.player_pos):
            return

        walkable = self.scene.get("walkable")
        if walkable is None:
            return

        target_x, target_y = walkable.center
        start_x, start_y = self.player_pos

        steps = 40
        for step in range(1, steps + 1):
            fraction = step / steps
            candidate = [
                start_x + (target_x - start_x) * fraction,
                start_y + (target_y - start_y) * fraction,
            ]
            if not self._blocked(candidate):
                self.player_pos = candidate
                return

        self.player_pos = [float(target_x), float(target_y)]

    # ------------------------------------------------------------------
    # Cena
    # ------------------------------------------------------------------
    def _enter_scene(self, index, spawn_pos=None):
        """Carrega uma cena e posiciona o personagem.

        SEMPRE tranca as saídas: como a porta de volta pode estar centrada no
        spawn, sem a trava o primeiro `_check_exits()` devolveria a cena
        anterior e a fase entraria em pingue-pongue.
        """
        if not self.scenes:
            return

        index = max(0, min(index, len(self.scenes) - 1))
        self.index = index
        self.scene = self.scenes[index]

        position = spawn_pos or self.scene.get("spawn", (640, 420))
        self.player_pos = [float(position[0]), float(position[1])]

        self.moving = False
        self._walk_timer = 0.0
        self._scene_time = 0.0
        self._exits_locked = True

        # Rede de segurança, não conserto: o spawn deve ser válido por si.
        self._clamp_into_walkable()

    def scene_key(self):
        """Identificador da cena atual (útil em depuração)."""
        return self.scene.get("key", "")

    def is_finished(self):
        """True quando a fase terminou e o chamador deve seguir o fluxo."""
        return self.finished

    # ------------------------------------------------------------------
    # Eventos
    # ------------------------------------------------------------------
    def handle_events(self, events):
        """Só existe uma tecla de serviço: F1, que liga a calibração.

        Nenhuma outra tecla é tratada: o tutorial não tem menu, não tem pausa e
        não tem confirmação. ESC não faz nada por decisão de projeto.
        """
        for event in events:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F1:
                self.show_debug = not self.show_debug

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        if self.finished:
            return

        self._scene_time += dt

        # Troca de cena em andamento: só o fade avança.
        if self._transition is not None:
            step = dt / max(0.01, settings.TUTORIAL_FADE_SECONDS)
            self.fade = min(1.0, self.fade + step)
            if self.fade >= 1.0:
                target, spawn_pos = self._transition
                self._transition = None
                self._enter_scene(target, spawn_pos)
            return

        # Fade de entrada: o preto vai sumindo enquanto o personagem já anda.
        if self.fade > 0.0:
            step = dt / max(0.01, settings.TUTORIAL_FADE_SECONDS)
            self.fade = max(0.0, self.fade - step)

        self._move_player(dt)
        self._check_exits()

    # ------------------------------------------------------------------
    # Movimento
    # ------------------------------------------------------------------
    def _move_player(self, dt):
        """Lê WASD e anda em X e depois em Y.

        Os eixos são resolvidos SEPARADOS: bater numa parede na diagonal não
        trava as duas direções — o personagem escorrega pela parede, que é o
        comportamento esperado em jogo top-down.

        Com corpo circular, a resolução por eixo é o que produz o deslizamento
        natural em volta de um obstáculo REDONDO: empurrar só em X preserva o Y
        já validado, então a árvore não segura o movimento de frente.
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

        candidate = [self.player_pos[0] + dx, self.player_pos[1]]
        if not self._blocked(candidate):
            self.player_pos = candidate

        candidate = [self.player_pos[0], self.player_pos[1] + dy]
        if not self._blocked(candidate):
            self.player_pos = candidate

    def _update_facing(self, horizontal, vertical):
        """Direção visual: o eixo dominante manda, o vertical ganha empate.

        O vertical ganha empate porque, na descida da escada, andar na diagonal
        parecendo "de lado" fica estranho.

        AQUI NÃO HÁ INVERSÃO. `horizontal > 0` significa mover para a direita
        (+X na tela), e a direção "right" é a correta. A troca de lados acontece
        só na tabela de nomes de arquivo (_SPRITE_FALLBACKS), não aqui.
        """
        if abs(vertical) >= abs(horizontal):
            self.facing = "down" if vertical > 0 else "up"
        else:
            self.facing = "right" if horizontal > 0 else "left"

    # ------------------------------------------------------------------
    # Portas e fim de fase
    # ------------------------------------------------------------------
    def _inside_any_exit(self, cx, cy, radius):
        """True se o corpo encosta em ALGUMA saída (porta ou zona final).

        Usado só pela trava de entrada. Não dispara nada: apenas informa se o
        personagem ainda está sobre uma saída — e enquanto estiver, as saídas
        seguem inertes.
        """
        for door in self.scene.get("doors", ()):
            if _circle_hits_rect(cx, cy, radius, door["rect"]):
                return True

        finish = self.scene.get("finish")
        if finish and _circle_hits_rect(cx, cy, radius, finish["rect"]):
            return True

        return False

    def _check_exits(self):
        """Verifica as portas (ida e volta) e a zona final.

        A TRAVA DE ENTRADA vem primeiro, e é o que impede o pingue-pongue: ao
        carregar uma cena, as saídas ficam inertes até o personagem sair de
        todos os retângulos de saída.

        As portas são testadas na ordem da tupla, e a de IDA vem primeiro.
        """
        radius = self._radius()
        cx, cy = self.player_pos

        if self._exits_locked:
            if self._inside_any_exit(cx, cy, radius):
                return
            self._exits_locked = False

        for door in self.scene.get("doors", ()):
            if _circle_hits_rect(cx, cy, radius, door["rect"]):
                self._begin_transition(door["target"], door.get("spawn"))
                return

        finish = self.scene.get("finish")
        if finish and _circle_hits_rect(cx, cy, radius, finish["rect"]):
            self._finish()

    def _begin_transition(self, target_index, spawn_pos):
        """Começa o fade para a cena de destino."""
        if self._transition is not None or self.finished:
            return
        self._transition = (target_index, spawn_pos)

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
        2. personagem
        3. SOBREPOSIÇÕES (telhado, copa) — por cima do personagem
        4. marcadores de saída — por cima de tudo do mundo, porque são aviso
        5. depuração (F1)
        6. narração
        7. fade

        A posição das sobreposições em 3 é o motivo de existirem: elas precisam
        cobrir o Caleb para ele passar POR TRÁS do telhado e da árvore. Os
        marcadores em 4 vêm depois de propósito — aviso de interface não pode
        ser escondido por cenário.
        """
        self._draw_background(surface)
        self._draw_player(surface)
        self._draw_overlays(surface)
        self._draw_exit_markers(surface)

        if self.show_debug:
            self._draw_debug(surface)

        self._draw_narration(surface)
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

        # No placeholder, o obstáculo circular é desenhado como disco: é a única
        # forma de ver a diferença entre as duas famílias sem arte de fundo.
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
        """Desenha telhado, copa e afins POR CIMA do personagem.

        Não colide e não bloqueia: é arte pura. O que esconde o personagem é a
        ordem de desenho, não a geometria.

        O FATOR DO FUNDO é calculado uma vez por frame (fica em cache por
        caminho e tamanho) e passado a cada sobreposição. É ele que garante que
        o telhado cresça na mesma proporção do cenário.
        """
        overlays = self.scene.get("overlays", ())
        if not overlays:
            return

        bg_factor = _background_factor(
            self.scene.get("background", ()), surface.get_size()
        )

        for entry in overlays:
            image = _load_overlay(entry, bg_factor)
            if image is None:
                continue

            rect = self._overlay_rect(entry, image)
            surface.blit(image, rect)

            # Contorno no F1: sem ele não há como saber onde a arte caiu sem
            # ficar adivinhando coordenada.
            if self.show_debug:
                pygame.draw.rect(surface, settings.MAGENTA, rect, 1)

    def _draw_exit_markers(self, surface):
        """Brilho e seta nas saídas da cena atual.

        Desenhado DEPOIS das sobreposições: o aviso precisa ficar legível mesmo
        quando um telhado cobre aquela parte da rua.

        A COR IDENTIFICA A FUNÇÃO: amarelo avança, CIANO volta, vermelho
        encerra a fase.
        """
        if self.fade > 0.5:
            return

        targets = []

        for door in self.scene.get("doors", ()):
            targets.append((door["rect"], bool(door.get("back")), False))

        finish = self.scene.get("finish")
        if finish:
            targets.append((finish["rect"], False, True))

        if not targets:
            return

        pulse = 0.5 + 0.5 * math.sin(self._scene_time * 4.0)

        for rect, is_back, is_finish in targets:
            distance = math.hypot(
                rect.centerx - self.player_pos[0],
                rect.centery - self.player_pos[1],
            )

            if distance > _EXIT_MARK_RADIUS:
                continue

            nearness = 1.0 - (distance / _EXIT_MARK_RADIUS)
            alpha = max(0, min(255, int(60 + 140 * nearness * pulse)))

            if is_finish:
                color = settings.TUTORIAL_DEBUG_FINISH_COLOR
            elif is_back:
                color = _BACK_DOOR_COLOR
            else:
                color = settings.TUTORIAL_DEBUG_DOOR_COLOR

            marker = pygame.Surface(rect.size, pygame.SRCALPHA)
            marker.fill((*color, alpha))
            surface.blit(marker, rect)

            size = 16
            arrow = pygame.Surface((size * 2 + 4, size * 2 + 4), pygame.SRCALPHA)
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
        """F1: área caminhável, obstáculos, portas, zona final, sobreposições
        e corpo de colisão.

        LEGENDA DAS CORES
          verde   -> área caminhável e obstáculos RETANGULARES
          CIANO   -> obstáculos CIRCULARES (traço de círculo)
          amarelo -> porta de IDA
          ciano   -> porta de VOLTA (faixa preenchida, forma diferente)
          vermelho-> zona final
          magenta -> área ocupada por telhado/copa
          branco  -> círculo do corpo do Caleb

        Ciano aparece duas vezes (obstáculo circular e porta de volta) porque
        são formas distintas: um é contorno de roda, o outro é faixa preenchida.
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

        # Obstáculos CIRCULARES: contorno do raio declarado na cena. É este
        # círculo que precisa abraçar a casca do tronco, não a caixa do sprite.
        for circle in self.scene.get("circles", ()):
            pygame.draw.circle(
                surface,
                _CIRCLE_DEBUG_COLOR,
                (int(circle[0]), int(circle[1])),
                int(circle[2]),
                2,
            )

        for door in self.scene.get("doors", ()):
            color = (
                _BACK_DOOR_COLOR
                if door.get("back")
                else settings.TUTORIAL_DEBUG_DOOR_COLOR
            )
            pygame.draw.rect(surface, color, door["rect"], 2)

        finish = self.scene.get("finish")
        if finish:
            pygame.draw.rect(
                surface, settings.TUTORIAL_DEBUG_FINISH_COLOR, finish["rect"], 2
            )

        # Corpo de colisão: o círculo que realmente decide onde ele bate.
        pygame.draw.circle(
            surface,
            settings.WHITE,
            (int(self.player_pos[0]), int(self.player_pos[1])),
            int(self._radius()),
            1,
        )

        info_font = _font(settings.FONT_SMALL_SIZE)

        overlays = len(self.scene.get("overlays", ()))
        circles = len(self.scene.get("circles", ()))
        lock = "portas travadas" if self._exits_locked else "portas ativas"
        bg_factor = _background_factor(
            self.scene.get("background", ()), surface.get_size()
        )
        overlay_mult = getattr(settings, "TUTORIAL_OVERLAY_SCALE", 1.0)

        label = (
            f"cena {self.index + 1}/{len(self.scenes)}  "
            f"[{self.scene_key()}]  "
            f"pos ({int(self.player_pos[0])}, {int(self.player_pos[1])})  "
            f"raio {self._radius():.0f}  "
            f"olhando {self.facing}  "
            f"anim {self._current_kind()}  "
            f"circ {circles}  "
            f"overlays {overlays}  "
            f"fundo x{bg_factor:.2f} (art x{overlay_mult:.2f})  "
            f"{lock}"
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

    def _exit_hint(self):
        """Texto curto da saída principal da cena atual.

        Sempre aponta para ADIANTE — usa doors[0], que por contrato é a porta de
        ida. No ônibus a zona final tem prioridade, para a dica ser "sentar".
        """
        finish = self.scene.get("finish")
        if finish and finish.get("hint"):
            return f"Vá até o fim da sala para {finish['hint']}"

        doors = self.scene.get("doors", ())
        if doors and doors[0].get("hint"):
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
        """Camada preta do fade entre cenas."""
        if self.fade <= 0.0:
            return

        alpha = int(max(0.0, min(1.0, self.fade)) * 255)
        if alpha <= 0:
            return

        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, alpha))
        surface.blit(overlay, (0, 0))