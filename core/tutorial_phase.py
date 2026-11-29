"""
core/tutorial_phase.py
FASE TUTORIAL jogável: do quarto até o ônibus, sem nenhum menu.

O QUE ESTE MÓDULO É
Um mini-jogo dentro do jogo: seis salas em sequência, movimento WASD, colisão
circular com paredes e mobília, animação de caminhada e de repouso, fade preto
na troca de cena, marcador na saída, narração no rodapé e calibração por F1.
Não conhece o StateManager, não conhece save e não desenha HUD de combate —
recebe um personagem, roda, e avisa quando termina.

POR QUE AUTOSSUFICIENTE
A fase não usa Camera nem Player nem WorldMap. As salas têm o tamanho da tela e
não têm scroll; reutilizar a câmera do combate traria o clamp de bordas do mundo
(2560x1440) e a fase passaria a rolar sem motivo.

--------------------------------------------------------------------------
COLISÃO: CÍRCULO, NÃO RETÂNGULO
--------------------------------------------------------------------------
O corpo do Caleb é um CÍRCULO de raio settings.TUTORIAL_PLAYER_RADIUS.

Por que círculo: um retângulo trava nos cantos. Ao contornar a quina de uma
cama, o retângulo encosta com o vértice e o personagem para de repente; o
círculo desliza pela mesma quina sem solavanco.

TRÊS CONSEQUÊNCIAS QUE MUDAM O CÓDIGO:
1. Estar dentro da área caminhável significa que o CÍRCULO INTEIRO cabe — o
   teste é `centro ± raio` contra os quatro lados, não um `Rect.contains`.
2. Bater num obstáculo é a distância do centro ao PONTO MAIS PRÓXIMO do
   retângulo, comparada ao raio. Não é `colliderect`.
3. O sprite é ancorado no FUNDO do círculo: o pé fica em `player_y + raio`.

--------------------------------------------------------------------------
DUAS ANIMAÇÕES POR DIREÇÃO: WALK E IDLE
--------------------------------------------------------------------------
Cada direção tem DUAS animações independentes, e qual entra em cena depende do
estado de movimento:

    andando   -> sequência `walk` (quadros 0..8)
    parado    -> sequência `idle` (quadros 0..4)

Isso corrige um bug real: uma versão anterior carregava SÓ a sequência `walk` e,
ao parar, apenas fixava o índice em 0. Resultado: parado no meio do movimento, o
personagem continuava exibindo o PRIMEIRO QUADRO DA CAMINHADA — os arquivos
`caleb_idle_*_0.png` existiam no projeto e nunca eram lidos. O sintoma era "ele
para, mas não volta para o repouso".

RESERVA CRUZADA, E POR QUE ELA EXISTE
Se a arte de `idle` de uma direção não existir, o código usa o quadro 0 da
caminhada daquela mesma direção — e vice-versa. É melhor um pé no chão da
caminhada do que um círculo cinza, e o diagnóstico do F1 marca a substituição
para você saber que falta arte.

--------------------------------------------------------------------------
NOMES DOS SPRITES: O ÍNDICE E OS DOIS LADOS
--------------------------------------------------------------------------
Os arquivos do Caleb seguem esta nomenclatura, conferida nos arquivos reais:

    caleb_walk_down_0.png        caleb_walk_down_1.png
    caleb_walk_up_0.png          caleb_walk_up_1.png
    caleb_walk_side_left_0.png   caleb_walk_side_left_1.png
    caleb_walk_side_right_0.png  caleb_walk_side_right_1.png

    caleb_idle_down_0.png
    caleb_idle_up_0.png
    caleb_idle_side_left_0.png
    caleb_idle_side_right_0.png

    caleb_sleep_down_0.png       (não usado na fase tutorial)

TRÊS DIFERENÇAS EM RELAÇÃO À CONVENÇÃO GENÉRICA:

1. O ÍNDICE COMEÇA EM 0. Uma versão anterior procurava `_1.._8` e ignorava
   silenciosamente o `_0`, que é justamente o primeiro quadro — a caminhada
   parecia congelada. Aqui a varredura vai de 0 a 8 (walk) e de 0 a 4 (idle),
   atendendo as duas convenções sem configuração extra.

2. A LATERAL SE CHAMA `side_left` / `side_right`, e não `left` / `right`.

3. E OS DOIS LADOS ESTÃO INVERTIDOS EM RELAÇÃO AO CONTEÚDO.
   `caleb_walk_side_right_*.png` contém o Caleb olhando para a ESQUERDA. A arte
   está correta; o nome está trocado. O sintoma era "vira para a direita, anima
   para o lado errado". A correção está em _SPRITE_FALLBACKS e é deliberadamente
   documentada: quem abrir este arquivo no futuro precisa saber que a inversão é
   intencional, e não um bug reintroduzido.

DIAGNÓSTICO (F1): a última linha da tela mostra, por direção, quantos quadros
carregaram em CADA animação (`w` = walk, `i` = idle), de qual base vieram e se
houve substituição ou espelhamento. É o que responde "por que não volta para o
repouso" num olhar.

--------------------------------------------------------------------------
RECARGA AO VIVO (F4)
--------------------------------------------------------------------------
refresh() reaplica settings e cenas SEM perder a posição do personagem: mexa no
raio ou na escala, aperte F4 e a mudança aparece embaixo dele.

Duas coisas do refresh() que parecem detalhe e não são:
1. `tutorial_scenes.build_scenes()` por ATRIBUTO DE MÓDULO, nunca por nome
   importado — `from x import build_scenes` congelaria a função antiga.
2. Os caches de arte são limpos. Sem isso, um PNG recém-adicionado continuaria
   invisível, porque o cache é indexado por caminho.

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
Encostar na porta inicia o fade, troca a cena no ponto mais escuro e volta a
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
_BG_CACHE = {}          # (caminho, tamanho) -> superfície escalada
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

# ---------------------------------------------------------------------------
# Varredura de índices: começam em 0
# ---------------------------------------------------------------------------
# COMEÇA EM 0. Os arquivos do projeto usam `_0` e `_1`, e uma varredura `_1.._8`
# carregava só o segundo quadro. Indo de 0 a 8, os dois padrões de nomenclatura
# (base 0 e base 1) funcionam sem configuração.
_WALK_INDEXES = tuple(range(0, 9))
_IDLE_INDEXES = tuple(range(0, 5))

# Quantos quadros procurar por tipo. Usado pela varredura e pelo diagnóstico.
_KIND_INDEXES = {
    "walk": _WALK_INDEXES,
    "idle": _IDLE_INDEXES,
}

# Tipos que compõem a animação do personagem, na ordem em que são tentados
# quando um deles está faltando.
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
#
# Se um dia os PNGs forem renomeados para o lado correto, é ESTE bloco que
# precisa ser invertido de volta — e nada mais.
#
# "side" é assumido olhando para a DIREITA, por isso entra espelhado em "left".
# "down" fecha a cadeia: feio, mas melhor que um círculo cinza, e o diagnóstico
# do F1 avisa que a direção está em reserva.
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
    As FONTES também caem, porque FONT_* pode ter mudado.
    """
    _FONT_CACHE.clear()
    _BG_CACHE.clear()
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
    """Pastas das artes de SALA, em ordem de preferência."""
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
    """Arquivo de arte de SALA, ou None."""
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


def _scale_cover(surface, size):
    """Amplia para preencher `size`, cortando o excedente."""
    source_w, source_h = surface.get_size()
    if source_w <= 0 or source_h <= 0:
        return surface

    target_w, target_h = size
    factor = max(target_w / source_w, target_h / source_h)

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
    source_w, source_h = surface.get_size()
    if source_w <= 0 or source_h <= 0:
        return surface

    target_w, target_h = size
    factor = min(target_w / source_w, target_h / source_h)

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

    Dois limites:
    1. se a arte, nesse fator, passar da largura da tela, o fator cai até caber;
    2. TUTORIAL_BG_SNAP_INTEGER arredonda para baixo, uniformizando pixels.
    """
    source_w, source_h = surface.get_size()
    if source_w <= 0 or source_h <= 0:
        return surface

    target_w, target_h = size
    factor = target_h / source_h

    if source_w * factor > target_w:
        factor = target_w / source_w

    if getattr(settings, "TUTORIAL_BG_SNAP_INTEGER", False) and factor >= 1.0:
        factor = max(1.0, float(int(factor)))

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


# ---------------------------------------------------------------------------
# Sprites do personagem
# ---------------------------------------------------------------------------
def _load_sequence(character, base, kind, indexes):
    """Sequência numerada `{ch}_{kind}_{base}_{n}.png`.

    Os índices vêm de _KIND_INDEXES e COMEÇAM EM 0, porque é assim que os
    arquivos do projeto são nomeados. Índice ausente é pulado, então uma
    sequência incompleta apenas encurta a animação — nunca quebra.

    Devolve (quadros, faixa_de_índices). Os quadros ficam na ordem dos índices,
    que é a ordem correta da animação.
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

    Os nomes tentados mantêm o tipo na frente (`_walk_` / `_idle_`) porque
    eles são coisas diferentes: um é o pé no ar, o outro é o pé no chão.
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

    Devolve (frames, espelhado).

    A RESERVA CRUZADA é o que evita o personagem "sumir" quando falta um dos
    dois tipos de arte numa direção: se não houver `idle`, usa o quadro 0 da
    `walk`; se não houver `walk`, usa o quadro 0 do `idle`. A substituição é
    registrada em _PLAYER_NOTE para o diagnóstico do F1 apontar a falta.
    """
    cache_key = (character, facing, kind)
    if cache_key in _PLAYER_CACHE:
        return _PLAYER_CACHE[cache_key]

    frames, mirrored, base, label = _load_kind(character, facing, kind)
    note = ""

    if not frames:
        # Reserva cruzada: o outro tipo, na MESMA direção.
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

    Onde `w` é a caminhada e `i` é o repouso. Um `!` depois do tipo indica
    reserva cruzada (faltou aquela arte e o outro tipo entrou no lugar), e
    `esp` indica espelhamento. É a linha que responde, de uma vez, tanto
    "por que não volta para o repouso" quanto "por que o lado está vazio".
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
    """True se o círculo (cx, cy, raio) encosta no retângulo.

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

        Contenção na área caminhável exige o círculo INTEIRO dentro: por isso
        o teste é `centro ± raio` contra os quatro lados, e não `contains` de
        Rect. Bater num obstáculo é `_circle_hits_rect`, que trata a quina como
        curva.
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

        return False

    # ------------------------------------------------------------------
    # Recarga ao vivo
    # ------------------------------------------------------------------
    def refresh(self):
        """Reaplica settings e cenas SEM perder a posição do personagem.

        É o coração da calibragem ao vivo: mexa no raio ou na escala, aperte F4
        e a mudança aparece embaixo dele, no lugar onde ele está.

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

        Existe por causa do refresh(): aumentar o raio, ou encolher o
        `walkable`, deixaria o corpo preso dentro de uma parede que acabou de
        aparecer. A busca vai em direção ao centro, em passos crescentes — o
        mais perto possível do ponto original, que é onde o jogador olhava.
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
        """Carrega uma cena e posiciona o personagem."""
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

        # O spawn pode ter ficado fora da área (arte nova, raio maior). Corrige
        # na entrada em vez de deixar o personagem travado na primeira parede.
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
        natural: empurrar só em X preserva o Y já validado, então a quina não
        segura o movimento.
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
            # meio da animação em vez do primeiro quadro — o que fazia parecer
            # que ele "arrancava" no meio do ciclo.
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
    def _check_exits(self):
        """Verifica portas e a zona final contra o CÍRCULO do personagem."""
        radius = self._radius()
        cx, cy = self.player_pos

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
        """Desenha fundo, saídas, personagem, debug, narração e fade."""
        self._draw_background(surface)
        self._draw_exit_markers(surface)
        self._draw_player(surface)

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

    def _draw_exit_markers(self, surface):
        """Brilho e seta na saída da cena atual.

        Sem isso o jogador não tem como saber onde a sala termina: a porta é
        uma faixa invisível na arte. O marcador aparece quando ele se aproxima
        e some durante o fade.
        """
        if self.fade > 0.5:
            return

        targets = [door["rect"] for door in self.scene.get("doors", ())]

        finish = self.scene.get("finish")
        if finish:
            targets.append(finish["rect"])

        if not targets:
            return

        pulse = 0.5 + 0.5 * math.sin(self._scene_time * 4.0)

        for rect in targets:
            distance = math.hypot(
                rect.centerx - self.player_pos[0],
                rect.centery - self.player_pos[1],
            )

            if distance > _EXIT_MARK_RADIUS:
                continue

            nearness = 1.0 - (distance / _EXIT_MARK_RADIUS)
            alpha = max(0, min(255, int(60 + 140 * nearness * pulse)))

            marker = pygame.Surface(rect.size, pygame.SRCALPHA)
            marker.fill((*settings.TUTORIAL_DEBUG_DOOR_COLOR, alpha))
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
        """Qual animação toca agora: "walk" se move, "idle" se está parado.

        É a peça que faltava. Antes o código só conhecia `walk` e, ao parar,
        fixava o índice em 0 — mostrando o primeiro quadro da caminhada para
        sempre. A escolha por estado é o que faz o repouso existir.
        """
        return "walk" if self.moving else "idle"

    def _draw_player(self, surface):
        """Desenha o Caleb: sprite quando existe, desenho de reserva se não.

        O sprite é ancorado pelo PÉ (midbottom) no FUNDO DO CÍRCULO de colisão.
        Assim, mudar o raio ou a escala deixa o personagem maior ou menor sem
        tirar o pé do chão.

        A animação vem de _current_kind(): caminhada em movimento, repouso
        parado. As duas são carregadas separadamente e ficam em cache próprio.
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

        Só aparece quando NENHUM sprite foi encontrado em nenhuma direção. Com
        a tabela _SPRITE_FALLBACKS e a reserva cruzada, isso significa que não
        há arte nenhuma do Caleb nas pastas procuradas.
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
        """F1: área caminhável, obstáculos, portas, zona final, corpo e sprites.

        O CÍRCULO do corpo é desenhado em branco: é o que se ajusta em
        TUTORIAL_PLAYER_RADIUS, e ver o tamanho dele sobre a arte é a única
        forma honesta de calibrar.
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

        for door in self.scene.get("doors", ()):
            pygame.draw.rect(
                surface, settings.TUTORIAL_DEBUG_DOOR_COLOR, door["rect"], 2
            )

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

        label = (
            f"cena {self.index + 1}/{len(self.scenes)}  "
            f"[{self.scene_key()}]  "
            f"pos ({int(self.player_pos[0])}, {int(self.player_pos[1])})  "
            f"raio {self._radius():.0f}  "
            f"olhando {self.facing}  "
            f"anim {self._current_kind()}"
        )
        image = info_font.render(label, True, settings.WHITE)
        surface.blit(
            image, (settings.HUD_MARGIN_X, settings.WINDOW_HEIGHT - 48)
        )

        # Diagnóstico do sprite: quadros de walk e idle por direção, com marca
        # de reserva e de espelho.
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
        """Texto curto da saída da cena atual."""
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