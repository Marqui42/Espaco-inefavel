"""
ui/menus.py
Telas de interface do Espaço Inefável (T14): menu principal com seleção de
personagem, pausa, game over, jogo ganho e a caixa de confirmação.

A seleção de personagem acontece SOMENTE no menu, antes da run. Reiniciar
depois de um game over mantém o personagem escolhido; para trocar, é preciso
voltar ao menu.

Cada cartão mostra o retrato do personagem (sprite idle_down ampliado) e os
três modificadores de status. O retrato vem de entities.player.character_portrait,
que devolve None quando o sprite falta — nesse caso o cartão mostra só o texto.

Este módulo é a fonte única da geometria das telas: os rects dos cartões e dos
botões são usados tanto para desenhar quanto para interpretar o clique, então
a área clicável é exatamente a área desenhada.

--------------------------------------------------------------------------
A TELA DE FUNDO DO MENU DE PERSONAGENS
--------------------------------------------------------------------------
O menu aceita uma arte de fundo de tela inteira.

ORDEM DE RESOLUÇÃO, do mais explícito ao mais tolerante:
  1. settings.MENU_BG_PATH — caminho direto. Vence tudo. É o caminho de
     ESCAPE: se precisar garantir qual arquivo é usado, é aqui;
  2. pastas declaradas em settings (SPRITES_DIR etc.);
  3. varredura da árvore do projeto, até 5 níveis.

COMO O NOME É COMPARADO — QUATRO NÍVEIS
O motivo real do arquivo "não ser encontrado" era a GRAFIA do nome: o arquivo
se chama tela_fundos_personagens.png (com S) e o código procurava
tela_fundo_personagens.png (sem S). Comparação de texto simples nunca casaria,
porque a diferença está no meio do nome — nem prefixo resolve.

Por isso a comparação passou a ser por PALAVRAS, não por caractere:

  1. nome exato, sem diferenciar maiúsculas;
  2. ASSINATURA: as palavras do nome, normalizadas. "tela_fundos_personagens"
     vira (tela, fundo, personagem) — e "tela_fundo_personagens" vira
     (tela, fundo, personagem). São iguais;
  3. SUBCONJUNTO: arquivo cujas palavras contêm todas as pedidas. Pega
     "tela_fundo_personagens_v2.png" e "tela_fundo_personagens.png.png";
  4. prefixo, como última rede.

A NORMALIZAÇÃO remove o plural simples: "fundos" -> "fundo",
"personagens" -> "personagem". É o que faz 2 e 3 funcionarem.

DIAGNÓSTICO NO CONSOLE — agora com a LISTA de arquivos disponíveis
Quando nada casa, o console mostra o que EXISTE nas pastas candidatas:

    [menus] fundo do menu NAO encontrado: tela_fundo_personagens.png
    [menus] arquivos de imagem disponiveis (7):
      assets/sprites/ui/fundo.png
      assets/sprites/ui/tela_fundo.png
      assets/sprites/ui/tela_fundos_personagens.png
      ...

Assim o nome real aparece na tela, em vez de você ter que adivinhar. Quando
acha, também avisa qual arquivo escolheu.

QUANDO NADA É ACHADO, a varredura se repete a cada 2 segundos. Você salva o
PNG com o jogo aberto e a arte aparece sem reiniciar.

DUAS CAMADAS SOBRE A ARTE, ambas por legibilidade:
  - VÉU (MENU_BG_DIM_ALPHA): escurece a imagem. Texto claro sobre arte clara é
    ilegível.
  - CARTÕES TRANSLÚCIDOS (MENU_CARD_FILL_ALPHA): cartão 100% opaco esconderia
    a arte quase toda.

Os dois aceitam o extremo antigo: 0 no véu e 255 nos cartões devolvem o visual
de antes da arte existir.

--------------------------------------------------------------------------
PERSONAGENS BLOQUEADOS
--------------------------------------------------------------------------
Um personagem bloqueado CONTINUA aparecendo no menu, com o cadeado e o
requisito ("Onda 20"). Ele é propaganda do que vem.

A REGRA de quem está liberado NÃO mora aqui. Ela mora em
systems/unlock_system.py, e quem a aplica é o MenuState, em _start_game().
Este módulo só DESENHA o que recebe no parâmetro `unlocked`.

COMPATIBILIDADE: `unlocked=None` significa "ninguém bloqueado".

--------------------------------------------------------------------------
DUAS TELAS DE FIM: DERROTA E VITÓRIA
--------------------------------------------------------------------------
draw_game_over() e draw_game_won() compartilham o MESMO layout. A diferença é a
cor e o texto do título, e uma linha extra de fecho na vitória.

POR QUE COMPARTILHAM O LAYOUT: as duas telas fazem a mesma pergunta ("quer
jogar de novo?"), e o jogador chega nelas do mesmo jeito.
"""

import math
import re
from pathlib import Path

import pygame

from config import settings
from config import balance
from entities.player import character_portrait


# Ordem dos personagens na tela, derivada do balance (sem lista duplicada).
CHARACTER_ORDER = tuple(balance.PLAYER_CHARACTERS.keys())
DEFAULT_CHARACTER = CHARACTER_ORDER[0]

# Nomes exibidos (conteúdo, não balanceamento).
_CHARACTER_DISPLAY_NAMES = {
    "caleb": "Caleb",
    "eva": "Eva",
    "dr_pj": "Dr. PJ",
    "irina": "Irina",
    "sofia": "Sofia",
}

# Onda mínima quando a tabela de desbloqueio não define nada.
_DEFAULT_UNLOCK_WAVE = 1

# Cor do título da vitória. Verde de conclusão, distinto do vermelho de derrota.
_WIN_COLOR = (110, 210, 130)

# Reservas, usadas se settings não definir os valores.
_DEFAULT_BG_NAMES = ("tela_fundo_personagens.png",)
_DEFAULT_BG_DIM_ALPHA = 90
_DEFAULT_CARD_FILL_ALPHA = 225

# Extensões aceitas na varredura. Restringir evita casar com um .txt ou .py de
# nome parecido.
_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".webp"})

# Profundidade máxima da varredura.
_MAX_SEARCH_DEPTH = 5

# Pastas que nunca contêm arte e só custam tempo para percorrer.
_SKIP_DIRS = frozenset(
    {
        "__pycache__", ".git", ".idea", ".vscode", "venv", ".venv",
        "env", "build", "dist", "saves", "node_modules",
    }
)

# Intervalo de nova tentativa quando a busca não acha nada, em milissegundos.
_RETRY_INTERVAL_MS = 2000

# Quantos arquivos listar no diagnóstico de "não encontrei".
_MAX_LISTING = 25

_CENTER_X = settings.WINDOW_WIDTH // 2
_CENTER_Y = settings.WINDOW_HEIGHT // 2

_FONT_CACHE = {}
_PORTRAIT_CACHE = {}
_BG_CACHE = {}

# Cache do CAMINHO encontrado, separado do cache da IMAGEM escalada.
#   {"path": Path ou None, "checked_at": ticks}
_BG_PATH_CACHE = {"path": None, "checked_at": -_RETRY_INTERVAL_MS}


# ---------------------------------------------------------------------------
# Utilidades de texto e botões
# ---------------------------------------------------------------------------
def _get_font(size):
    """Retorna (e cacheia) a fonte padrão do jogo no tamanho pedido."""
    font = _FONT_CACHE.get(size)
    if font is None:
        font = pygame.font.Font(None, size)
        _FONT_CACHE[size] = font
    return font


def _draw_centered_text(surface, text, size, color, center):
    """Desenha um texto centralizado no ponto informado."""
    img = _get_font(size).render(text, True, color)
    rect = img.get_rect(center=center)
    surface.blit(img, rect)
    return rect


def _button_rect(center, size):
    """Retângulo de um botão centrado no ponto informado."""
    rect = pygame.Rect(0, 0, *size)
    rect.center = center
    return rect


def _draw_button(surface, rect, label, highlighted=False):
    """Desenha um botão com preenchimento, borda e rótulo centrado."""
    fill = (
        settings.UI_BUTTON_FILL_SELECTED if highlighted else settings.UI_BUTTON_FILL
    )
    border = settings.UI_HIGHLIGHT if highlighted else settings.UI_BUTTON_BORDER
    pygame.draw.rect(surface, fill, rect, border_radius=settings.UI_BUTTON_RADIUS)
    pygame.draw.rect(
        surface,
        border,
        rect,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BUTTON_RADIUS,
    )
    _draw_centered_text(
        surface, label, settings.FONT_BODY_SIZE, settings.UI_TEXT, rect.center
    )
    return rect


def _draw_panel(surface, rect, color, radius, alpha=255):
    """Preenche um retângulo arredondado, opaco ou translúcido.

    `alpha >= 255` desenha direto na superfície de destino — o caminho rápido,
    e o visual antigo. Abaixo disso, o preenchimento vai para uma camada
    própria, porque pygame.draw.rect NÃO aceita transparência: desenhar com
    uma cor RGBA na superfície de destino simplesmente ignora o alfa.
    """
    alpha = max(0, min(255, int(alpha)))

    if alpha <= 0:
        return
    if alpha >= 255:
        pygame.draw.rect(surface, color, rect, border_radius=radius)
        return

    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(
        layer,
        (color[0], color[1], color[2], alpha),
        pygame.Rect(0, 0, rect.width, rect.height),
        border_radius=radius,
    )
    surface.blit(layer, rect.topleft)


# ---------------------------------------------------------------------------
# Tela de fundo do menu — assinatura de nome
# ---------------------------------------------------------------------------
def _singular(word):
    """Remove o plural simples de uma palavra: 'fundos' -> 'fundo'.

    Só o 's' final, e só em palavras com mais de três letras. Não é uma
    biblioteca de morfologia: é o suficiente para "fundos"/"fundo" e
    "personagens"/"personagem", que são os plurais reais deste projeto.

    Palavras terminadas em 'es' perdem só o 's' — "personagens" vira
    "personagen", e não "personagem". Por isso há o caso seguinte.
    """
    word = word.lower()
    if len(word) <= 3:
        return word
    if word.endswith("es") and len(word) > 4:
        return word[:-2]
    if word.endswith("s"):
        return word[:-1]
    return word


def _signature_from_stem(stem):
    """Assinatura de um nome, a partir do radical (sem extensão).

    Quebra em palavras por qualquer separador e normaliza cada uma. É esta
    função que faz "tela_fundos_personagens" e "tela_fundo_personagens"
    produzirem a MESMA assinatura — e é isso que resolve o nome com S.
    """
    parts = re.split(r"[^a-z0-9]+", stem.lower())
    return tuple(_singular(part) for part in parts if part)


def _signature(name):
    """Assinatura de um nome de arquivo completo."""
    try:
        stem = Path(name).stem
    except (TypeError, ValueError):
        return ()
    return _signature_from_stem(stem)


def _bg_names():
    """Nomes de arquivo candidatos para a arte de fundo."""
    names = getattr(settings, "MENU_BG_IMAGE_NAMES", None)
    if not isinstance(names, (tuple, list)) or not names:
        return _DEFAULT_BG_NAMES
    return tuple(name for name in names if isinstance(name, str) and name)


def _wanted_signatures(names):
    """Assinaturas pedidas, sem repetição."""
    signatures = []
    for name in names:
        sig = _signature(name)
        if sig and sig not in signatures:
            signatures.append(sig)
    return tuple(signatures)


# ---------------------------------------------------------------------------
# Tela de fundo do menu — resolução do arquivo
# ---------------------------------------------------------------------------
def _settings_path():
    """Caminho direto de settings.MENU_BG_PATH, ou None.

    Aceita caminho absoluto, relativo à raiz do projeto ou ao diretório atual.
    Este é o caminho de ESCAPE: apontar aqui resolve sem depender de varredura.
    """
    configured = getattr(settings, "MENU_BG_PATH", None)
    if not configured:
        return None

    try:
        path = Path(configured)
    except (TypeError, ValueError):
        print(f"[menus] MENU_BG_PATH invalido: {configured!r}")
        return None

    candidates = [path]

    if not path.is_absolute():
        base = getattr(settings, "BASE_DIR", None)
        if base is not None:
            try:
                candidates.append(Path(base) / path)
            except TypeError:
                pass
        try:
            candidates.append(Path(__file__).resolve().parent.parent / path)
        except (NameError, OSError, ValueError):
            pass

    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue

    print(f"[menus] MENU_BG_PATH definido mas o arquivo nao existe: {configured}")
    return None


def _search_roots():
    """Raízes de onde a varredura começa, em ordem de preferência.

    Todas por `getattr`: uma pasta ausente em settings simplesmente não entra
    na lista. A raiz do projeto é derivada de DOIS jeitos — settings.BASE_DIR e
    a posição deste arquivo —, então a varredura funciona mesmo que settings
    não declare nada.
    """
    roots = []

    base = getattr(settings, "BASE_DIR", None)
    if base is not None:
        try:
            roots.append(Path(base))
        except TypeError:
            pass

    # ui/menus.py -> ui/ -> raiz do projeto
    try:
        here = Path(__file__).resolve()
        roots.append(here.parent.parent)
        roots.append(here.parent)
    except (NameError, OSError, ValueError):
        pass

    for name in (
        "SPRITES_DIR",
        "SPRITES_UI_DIR",
        "TUTORIAL_SCENE_DIR",
        "SPRITES_PLAYER",
        "MENU_BG_DIR",
    ):
        folder = getattr(settings, name, None)
        if folder is None:
            continue
        try:
            path = Path(folder)
        except TypeError:
            continue
        roots.append(path)
        roots.append(path.parent)

    unique = []
    for root in roots:
        try:
            if root in unique or not root.is_dir():
                continue
        except OSError:
            continue
        unique.append(root)

    return unique


def _explicit_folders():
    """Pastas declaradas explicitamente em settings, em ordem de preferência."""
    folders = []
    for name in (
        "MENU_BG_DIR",
        "SPRITES_UI_DIR",
        "TUTORIAL_SCENE_DIR",
        "SPRITES_DIR",
    ):
        folder = getattr(settings, name, None)
        if folder is not None and folder not in folders:
            folders.append(folder)
    return folders


def _score_entry(entry, names, signatures):
    """Pontua o quanto um arquivo combina com os nomes pedidos.

    MAIOR É MELHOR; 0 significa "não serve". A escala é deliberadamente
    espaçada para os níveis não competirem entre si:

        100  nome exato, sem diferenciar maiúsculas
         80  assinatura das palavras idêntica em quantidade e conteúdo
         60  as palavras pedidas aparecem, na ordem, entre as do arquivo
         40  o nome do arquivo começa pelo radical pedido

    O nível 80 é o que resolve "tela_fundos_personagens.png": mesmas palavras
    de "tela_fundo_personagens.png", depois da normalização do plural.
    """
    try:
        if not entry.is_file():
            return 0
    except OSError:
        return 0

    lowered = entry.name.lower()

    if lowered in {name.lower() for name in names}:
        return 100

    try:
        if entry.suffix.lower() not in _IMAGE_SUFFIXES:
            return 0
        stem = entry.stem
    except (AttributeError, ValueError):
        return 0

    file_sig = _signature_from_stem(stem)
    if not file_sig:
        return 0

    for sig in signatures:
        if file_sig == sig:
            return 80

    for sig in signatures:
        if len(sig) > 1 and _contains_run(file_sig, sig):
            return 60

    for name in names:
        try:
            stem_lower = Path(name).stem.lower()
        except (TypeError, ValueError):
            continue
        if stem_lower and lowered.startswith(stem_lower):
            return 40

    return 0


def _contains_run(haystack, needle):
    """True se `needle` aparece como sequência contínua dentro de `haystack`."""
    if not needle or len(needle) > len(haystack):
        return False
    start = 0
    limit = len(haystack) - len(needle) + 1
    while start < limit:
        if haystack[start:start + len(needle)] == needle:
            return True
        start += 1
    return False


def _best_in_folder(folder, names, signatures):
    """Melhor arquivo de uma pasta, ou None. Empate resolve pelo nome."""
    try:
        entries = sorted(folder.iterdir())
    except (OSError, PermissionError):
        return None

    best = None
    best_score = 0

    for entry in entries:
        score = _score_entry(entry, names, signatures)
        if score > best_score:
            best_score = score
            best = entry
            if score >= 100:
                break

    return best


def _walk_best(root, names, signatures):
    """Varre a árvore e devolve o melhor arquivo encontrado, ou None.

    NÍVEL EXATO VENCE: se em qualquer ponto da árvore aparecer um nome exato
    (score 100), a varredura para na hora. Sem isso, um "tela_fundo.png"
    encontrado no nível 1 roubaria o lugar do arquivo bom no nível 4.
    """
    best = None
    best_score = 0
    current = [root]

    for _ in range(_MAX_SEARCH_DEPTH):
        if not current:
            break

        following = []

        for folder in current:
            try:
                entries = sorted(folder.iterdir())
            except (OSError, PermissionError):
                continue

            for entry in entries:
                try:
                    if entry.is_file():
                        score = _score_entry(entry, names, signatures)
                        if score > best_score:
                            best_score = score
                            best = entry
                            if score >= 100:
                                return best
                        continue

                    if entry.is_dir():
                        if entry.name.lower() in _SKIP_DIRS:
                            continue
                        following.append(entry)
                except OSError:
                    continue

        current = following

    return best


def _list_images():
    """Lista legível dos arquivos de imagem nas pastas candidatas.

    Serve ao diagnóstico. Sem ela, o console só sabia dizer "não achei", e o
    nome real do arquivo ficava invisível — foi exatamente o que travou a
    correção do tela_fundos_personagens.png.
    """
    found = []
    roots = _explicit_folders() or _search_roots()

    for folder in roots[:3]:
        try:
            if not folder.is_dir():
                continue
        except OSError:
            continue

        try:
            entries = sorted(folder.iterdir())
        except (OSError, PermissionError):
            continue

        for entry in entries:
            try:
                if not entry.is_file():
                    continue
                if entry.suffix.lower() not in _IMAGE_SUFFIXES:
                    continue
            except (AttributeError, OSError):
                continue

            try:
                found.append(str(entry))
            except (TypeError, ValueError):
                continue

            if len(found) >= _MAX_LISTING:
                return found

    return found


def background_path(force=False):
    """Caminho do arquivo de fundo, ou None se não existir.

    `force=True` refaz a busca ignorando o cache — útil no console, logo depois
    de salvar o PNG com o jogo aberto.

    QUANDO NADA É ACHADO, a busca é repetida a cada _RETRY_INTERVAL_MS. Custoso
    porém raro, e evita o pior cenário: você salva a arte, olha o menu e
    continua vendo a cor lisa porque o "não achei" ficou em cache para sempre.
    """
    cached = _BG_PATH_CACHE.get("path")
    if cached is not None and not force:
        try:
            if cached.is_file():
                return cached
        except OSError:
            pass
        _BG_PATH_CACHE["path"] = None

    now = pygame.time.get_ticks()
    if not force and now - _BG_PATH_CACHE["checked_at"] < _RETRY_INTERVAL_MS:
        return _BG_PATH_CACHE["path"]

    _BG_PATH_CACHE["checked_at"] = now

    names = _bg_names()
    signatures = _wanted_signatures(names)

    # Nível 1: caminho direto de settings. Vence tudo.
    found = _settings_path()

    # Nível 2: pastas explícitas de settings.
    if found is None:
        best = None
        best_score = 0
        for folder in _explicit_folders():
            try:
                if not Path(folder).is_dir():
                    continue
            except OSError:
                continue
            candidate = _best_in_folder(Path(folder), names, signatures)
            if candidate is None:
                continue
            score = _score_entry(candidate, names, signatures)
            if score > best_score:
                best = candidate
                best_score = score
        found = best

    # Nível 3: varredura da árvore do projeto.
    if found is None:
        for root in _search_roots():
            candidate = _walk_best(root, names, signatures)
            if candidate is not None:
                found = candidate
                break

    _BG_PATH_CACHE["path"] = found

    if found is None:
        try:
            roots = ", ".join(str(root) for root in _search_roots())
        except Exception:
            roots = "?"
        print(
            f"[menus] fundo do menu NAO encontrado: {', '.join(names)}"
        )
        print(f"[menus] procurei em: {roots}")

        available = _list_images()
        if available:
            print(f"[menus] arquivos de imagem disponiveis ({len(available)}):")
            for item in available:
                print(f"[menus]   {item}")
            print(
                "[menus] ajuste MENU_BG_IMAGE_NAMES para o nome exato acima, "
                "ou aponte MENU_BG_PATH para o caminho completo."
            )
        else:
            print(
                "[menus] nenhum arquivo de imagem nas pastas candidatas — "
                "confira se o PNG esta dentro da pasta do projeto."
            )
    else:
        print(f"[menus] fundo do menu: {found}")

    return found


def clear_background_cache():
    """Descarta o cache do caminho e da imagem. Chamado no F4 se você quiser."""
    _BG_PATH_CACHE["path"] = None
    _BG_PATH_CACHE["checked_at"] = -_RETRY_INTERVAL_MS
    _BG_CACHE.clear()


def _load_background(size):
    """Arte de fundo escalada para o tamanho pedido, ou None.

    O cache é por TAMANHO, não só por caminho: o mesmo arquivo pode ser pedido
    em resoluções diferentes, e uma imagem escalada não serve para outra.
    """
    path = background_path()
    if path is None:
        return None

    cache_key = (str(path), tuple(size))
    if cache_key in _BG_CACHE:
        return _BG_CACHE[cache_key]

    try:
        image = pygame.image.load(str(path))
    except (pygame.error, OSError) as error:
        print(f"[menus] falha ao abrir o fundo {path}: {error}")
        _BG_CACHE[cache_key] = None
        return None

    try:
        image = image.convert_alpha()
    except pygame.error:
        # Sem display inicializado: a imagem original ainda é utilizável.
        pass

    # Só escala quando o tamanho difere. Para uma arte já desenhada em
    # 1280x720, este ramo nunca roda e não há perda de nitidez.
    if image.get_size() != tuple(size):
        try:
            image = pygame.transform.scale(image, tuple(size))
        except (pygame.error, ValueError) as error:
            print(f"[menus] falha ao escalar o fundo: {error}")
            _BG_CACHE[cache_key] = None
            return None

    _BG_CACHE[cache_key] = image
    return image


def _bg_dim_alpha():
    """Alfa do véu sobre a arte, com piso e teto."""
    try:
        return max(
            0,
            min(
                255,
                int(
                    getattr(settings, "MENU_BG_DIM_ALPHA", _DEFAULT_BG_DIM_ALPHA)
                ),
            ),
        )
    except (TypeError, ValueError):
        return _DEFAULT_BG_DIM_ALPHA


def _card_fill_alpha():
    """Alfa do preenchimento dos cartões."""
    try:
        return max(
            0,
            min(
                255,
                int(
                    getattr(
                        settings, "MENU_CARD_FILL_ALPHA", _DEFAULT_CARD_FILL_ALPHA
                    )
                ),
            ),
        )
    except (TypeError, ValueError):
        return _DEFAULT_CARD_FILL_ALPHA


def _draw_menu_background(surface):
    """Pinta a arte de fundo, ou a cor lisa quando ela não existe.

    Devolve True quando a arte foi desenhada.
    """
    image = _load_background(surface.get_size())

    if image is None:
        surface.fill(settings.BACKGROUND_COLOR)
        return False

    surface.blit(image, (0, 0))

    # Véu: garante contraste para título, nomes e status, que são texto claro
    # desenhado diretamente sobre a arte.
    dim = _bg_dim_alpha()
    if dim > 0:
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, dim))
        surface.blit(overlay, (0, 0))

    return True


# ---------------------------------------------------------------------------
# Desbloqueio (leitura da tabela, para o TEXTO do requisito)
# ---------------------------------------------------------------------------
def unlock_wave(key):
    """Onda exigida pelo personagem, lida de balance. Nunca menor que 1.

    Duplicar aqui a leitura da tabela é intencional: este módulo precisa do
    NÚMERO para escrever "Onda 20" no cartão, e importar systems/unlock_system
    só por causa de uma string criaria uma dependência de ui/ para systems/.
    """
    table = getattr(balance, "CHARACTER_UNLOCK_WAVES", None)
    if not isinstance(table, dict):
        return _DEFAULT_UNLOCK_WAVE
    try:
        return max(_DEFAULT_UNLOCK_WAVE, int(table.get(key, _DEFAULT_UNLOCK_WAVE)))
    except (TypeError, ValueError):
        return _DEFAULT_UNLOCK_WAVE


def requirement_label(key):
    """Texto do requisito no cartão bloqueado: "Onda 20"."""
    return f"Onda {unlock_wave(key)}"


def _unlocked_flags(unlocked):
    """Normaliza o parâmetro `unlocked` em uma lista de booleanos.

    Três casos tolerados:
    - None (ou lista vazia): todos liberados, comportamento anterior;
    - lista mais curta que a ordem dos personagens: o que falta conta como
      liberado, para um cartão novo nunca nascer trancado por omissão;
    - item não-booleano: convertido com bool().
    """
    total = characters_total()
    if not unlocked:
        return [True] * total

    flags = []
    for index in range(total):
        try:
            flags.append(bool(unlocked[index]))
        except (IndexError, TypeError):
            flags.append(True)
    return flags


# ---------------------------------------------------------------------------
# Personagens
# ---------------------------------------------------------------------------
def character_display_name(key):
    """Nome exibido do personagem (ou a própria chave, se desconhecida)."""
    return _CHARACTER_DISPLAY_NAMES.get(key, key)


def characters_total():
    """Quantidade de personagens selecionáveis."""
    return len(CHARACTER_ORDER)


def character_at(index):
    """Chave do personagem no índice informado, com volta circular."""
    return CHARACTER_ORDER[index % len(CHARACTER_ORDER)]


def character_index(key):
    """Índice do personagem na ordem da tela. Desconhecido cai no primeiro."""
    if key in CHARACTER_ORDER:
        return CHARACTER_ORDER.index(key)
    return 0


def _multiplier_text(multiplier):
    """Texto de um modificador: 'padrão', '+20%' ou '-10%'."""
    difference = round((multiplier - 1.0) * 100)
    if difference == 0:
        return "padrão"
    return f"{difference:+d}%"


def character_status_lines(key):
    """Três linhas (rótulo, valor) com Vida, Velocidade e Dano do personagem."""
    char = balance.PLAYER_CHARACTERS[key]
    return (
        ("Vida", _multiplier_text(char["hp_mult"])),
        ("Velocidade", _multiplier_text(char["speed_mult"])),
        ("Dano", _multiplier_text(char["damage_mult"])),
    )


def _cached_portrait(key):
    """Retrato do personagem, carregado uma vez por execução."""
    if key not in _PORTRAIT_CACHE:
        _PORTRAIT_CACHE[key] = character_portrait(key, settings.CARD_PORTRAIT_SIZE)
    return _PORTRAIT_CACHE[key]


def character_card_rect(index):
    """Retângulo do cartão de personagem no índice informado."""
    width, height = settings.MENU_CHARACTER_CARD_SIZE
    gap = settings.MENU_CHARACTER_CARD_GAP
    total = characters_total() * width + (characters_total() - 1) * gap
    left = _CENTER_X - total // 2
    return pygame.Rect(
        left + index * (width + gap),
        settings.MENU_CHARACTER_CARD_TOP_Y,
        width,
        height,
    )


def character_card_at(pos):
    """Índice do cartão sob o ponto informado, ou None."""
    for index in range(characters_total()):
        if character_card_rect(index).collidepoint(pos):
            return index
    return None


def _draw_lock_icon(surface, center, size, color):
    """Cadeado desenhado com primitivas: arco no topo, corpo arredondado.

    Sem asset novo de propósito. Um PNG a mais seria mais um arquivo para
    faltar no build; quatro chamadas de pygame.draw resolvem, escalam junto com
    o cartão e nunca aparecem como "sprite ausente".
    """
    size = max(10, int(size))

    body_w = size
    body_h = int(size * 0.72)
    body = pygame.Rect(0, 0, body_w, body_h)
    body.center = (int(center[0]), int(center[1] + size * 0.26))

    shackle_w = int(body_w * 0.60)
    shackle_h = int(body_h * 0.92)
    shackle = pygame.Rect(0, 0, shackle_w, shackle_h)
    shackle.midbottom = (int(center[0]), body.top + 2)

    # Arco de 0 a pi é a metade de CIMA do retângulo — o gancho do cadeado.
    pygame.draw.arc(surface, color, shackle, 0.0, math.pi, max(2, size // 8))
    pygame.draw.rect(surface, color, body, border_radius=max(2, size // 6))

    # Fechadura: um furo escuro no meio do corpo.
    hole_radius = max(1, size // 8)
    pygame.draw.circle(surface, settings.BACKGROUND_COLOR, body.center, hole_radius)


def _draw_locked_card_body(surface, rect, key, portrait, portrait_center_y):
    """Parte do cartão bloqueado: retrato escurecido, cadeado e requisito.

    O retrato NÃO é escondido: escurecer preserva a silhueta e dá ao jogador a
    informação de quem é. O cadeado diz "existe, mas ainda não"; o requisito diz
    o quanto falta.
    """
    if portrait is not None:
        portrait_rect = portrait.get_rect(center=(rect.centerx, portrait_center_y))
        surface.blit(portrait, portrait_rect)
    else:
        # Sem arte: um retângulo vazio mantém a área do cadeado previsível.
        portrait_rect = pygame.Rect(0, 0, *settings.CARD_PORTRAIT_SIZE)
        portrait_rect.center = (rect.centerx, portrait_center_y)

    scrim = pygame.Surface(portrait_rect.size, pygame.SRCALPHA)
    scrim.fill(
        (
            *settings.UI_OVERLAY_COLOR,
            min(255, int(settings.OVERLAY_ALPHA * 0.92)),
        )
    )
    surface.blit(scrim, portrait_rect)

    _draw_lock_icon(
        surface,
        portrait_rect.center,
        settings.CARD_PORTRAIT_SIZE[0] // 4,
        settings.UI_HIGHLIGHT,
    )

    _draw_centered_text(
        surface,
        character_display_name(key),
        settings.FONT_BODY_SIZE,
        settings.LIGHT_GRAY,
        (rect.centerx, rect.top + settings.CARD_NAME_TOP_INSET_Y),
    )

    # O requisito ocupa a linha do MEIO do bloco de status, que é onde o olho
    # procura a informação principal do cartão.
    _draw_centered_text(
        surface,
        requirement_label(key),
        settings.FONT_BODY_SIZE,
        settings.UI_HIGHLIGHT,
        (
            rect.centerx,
            rect.top + settings.CARD_STATS_START_Y + settings.CARD_STATS_LINE_SPACING,
        ),
    )


def _draw_character_card(surface, index, key, selected, unlocked=True):
    """Desenha um cartão: número do atalho, retrato, nome e os três status.

    `unlocked=False` troca os status pelo cadeado e pelo requisito. A moldura e
    o número continuam iguais: o cartão bloqueado é o MESMO cartão, então ele
    mantém a posição e a área clicável.

    O preenchimento respeita settings.MENU_CARD_FILL_ALPHA: com fundo de arte,
    um cartão sólido esconderia a imagem. A BORDA continua opaca de propósito —
    é ela que garante o contraste do cartão contra o fundo.
    """
    rect = character_card_rect(index)

    fill = settings.UI_BUTTON_FILL_SELECTED if selected else settings.UI_BUTTON_FILL
    border = settings.UI_HIGHLIGHT if selected else settings.UI_BUTTON_BORDER
    border_width = (
        settings.CARD_SELECTED_LINE_WIDTH if selected else settings.UI_LINE_WIDTH
    )

    _draw_panel(surface, rect, fill, settings.UI_BOX_RADIUS, _card_fill_alpha())
    pygame.draw.rect(
        surface,
        border,
        rect,
        width=border_width,
        border_radius=settings.UI_BOX_RADIUS,
    )

    # Número do atalho de teclado no canto superior esquerdo.
    number_img = _get_font(settings.FONT_SMALL_SIZE).render(
        f"{index + 1}", True, settings.LIGHT_GRAY
    )
    surface.blit(
        number_img,
        (
            rect.left + settings.CARD_NUMBER_INSET_X,
            rect.top + settings.CARD_NUMBER_INSET_X,
        ),
    )

    portrait = _cached_portrait(key)
    portrait_center_y = (
        rect.top
        + settings.CARD_PORTRAIT_TOP_INSET_Y
        + (settings.CARD_PORTRAIT_SIZE[1] // 2)
    )

    if not unlocked:
        _draw_locked_card_body(surface, rect, key, portrait, portrait_center_y)
        return

    # --- cartão liberado: o desenho original, sem alteração ---
    if portrait is not None:
        surface.blit(
            portrait, portrait.get_rect(center=(rect.centerx, portrait_center_y))
        )

    _draw_centered_text(
        surface,
        character_display_name(key),
        settings.FONT_BODY_SIZE,
        settings.UI_TEXT,
        (rect.centerx, rect.top + settings.CARD_NAME_TOP_INSET_Y),
    )

    y = rect.top + settings.CARD_STATS_START_Y
    inset = settings.HUD_MARGIN_X
    for label, value in character_status_lines(key):
        label_img = _get_font(settings.FONT_HUD_SIZE).render(
            label, True, settings.LIGHT_GRAY
        )
        value_color = settings.UI_TEXT if value == "padrão" else settings.UI_HIGHLIGHT
        value_img = _get_font(settings.FONT_HUD_SIZE).render(value, True, value_color)
        surface.blit(label_img, (rect.left + inset, y))
        surface.blit(
            value_img,
            value_img.get_rect(topright=(rect.right - inset, y)),
        )
        y += settings.CARD_STATS_LINE_SPACING


# ---------------------------------------------------------------------------
# Botões das telas (fonte única da geometria)
# ---------------------------------------------------------------------------
def play_button_rect():
    """Botão 'Jogar' do menu principal."""
    return _button_rect(
        (_CENTER_X, settings.MENU_PLAY_BUTTON_Y), settings.PLAY_BUTTON_SIZE
    )


def pause_resume_button_rect():
    """Botão 'Continuar' da tela de pausa."""
    return _button_rect(
        (_CENTER_X, settings.PAUSE_RESUME_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def pause_menu_button_rect():
    """Botão 'Menu' da tela de pausa."""
    return _button_rect(
        (_CENTER_X, settings.PAUSE_MENU_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def gameover_restart_button_rect():
    """Botão 'Reiniciar' da tela de game over."""
    return _button_rect(
        (_CENTER_X, settings.GAMEOVER_RESTART_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def gameover_menu_button_rect():
    """Botão 'Menu' da tela de game over."""
    return _button_rect(
        (_CENTER_X, settings.GAMEOVER_MENU_BUTTON_Y), settings.MAIN_BUTTON_SIZE
    )


def gamewon_restart_button_rect():
    """Botão 'Jogar de novo' da tela de vitória.

    Mesmas coordenadas do botão de reinício da derrota: as duas telas têm o
    mesmo layout, e o jogador não deve reaprender onde clicar.
    """
    return gameover_restart_button_rect()


def gamewon_menu_button_rect():
    """Botão 'Menu' da tela de vitória."""
    return gameover_menu_button_rect()


# ---------------------------------------------------------------------------
# Caixa de confirmação
# ---------------------------------------------------------------------------
def confirm_box_geometry():
    """Retângulos da caixa de confirmação: caixa, botão Sim, botão Não."""
    box = pygame.Rect(0, 0, *settings.CONFIRM_BOX_SIZE)
    box.center = (_CENTER_X, _CENTER_Y)

    total_width = settings.BUTTON_SIZE[0] * 2 + settings.BUTTON_GAP
    left = box.centerx - total_width // 2
    button_y = box.bottom - settings.BUTTON_SIZE[1] - settings.CONFIRM_BUTTON_INSET_Y

    sim_rect = pygame.Rect(left, button_y, *settings.BUTTON_SIZE)
    nao_rect = pygame.Rect(
        left + settings.BUTTON_SIZE[0] + settings.BUTTON_GAP,
        button_y,
        *settings.BUTTON_SIZE,
    )
    return box, sim_rect, nao_rect


def draw_confirm_box(surface, selected, title="Deseja realmente sair?"):
    """Escurece a tela e desenha a caixa de confirmação."""
    box, sim_rect, nao_rect = confirm_box_geometry()

    overlay = pygame.Surface(settings.WINDOW_SIZE, pygame.SRCALPHA)
    overlay.fill((*settings.UI_OVERLAY_COLOR, settings.OVERLAY_ALPHA))
    surface.blit(overlay, (0, 0))

    pygame.draw.rect(
        surface, settings.UI_BUTTON_FILL, box, border_radius=settings.UI_BOX_RADIUS
    )
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        box,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )

    _draw_centered_text(
        surface,
        title,
        settings.FONT_BODY_SIZE,
        settings.UI_TEXT,
        (box.centerx, box.y + settings.CONFIRM_TITLE_INSET_Y),
    )

    for rect, label, index in ((sim_rect, "Sim", 0), (nao_rect, "Não", 1)):
        _draw_button(surface, rect, label, highlighted=(index == selected))

    return sim_rect, nao_rect


def handle_confirm_event(event, selected, sim_rect, nao_rect):
    """Interpreta um evento na caixa de confirmação.

    Retorna (nova_seleção, ação), onde ação é None, 'confirm' ou 'cancel'.
    """
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            return selected, "cancel"
        if event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            return 1 - selected, None
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return selected, ("confirm" if selected == 0 else "cancel")
    elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        if sim_rect.collidepoint(event.pos):
            return selected, "confirm"
        if nao_rect.collidepoint(event.pos):
            return selected, "cancel"

    return selected, None


# ---------------------------------------------------------------------------
# Telas
# ---------------------------------------------------------------------------
def draw_menu(
    surface,
    selected_index,
    confirm_quit=False,
    confirm_selection=1,
    unlocked=None,
    best_wave=0,
):
    """Desenha o menu principal com a seleção de personagem.

    `unlocked` é uma lista de booleanos NA ORDEM de CHARACTER_ORDER, montada
    por systems/unlock_system.py a partir do recorde do save. None significa
    "ninguém bloqueado".

    `best_wave` é o recorde, mostrado na linha de dica. Ele NÃO decide nada
    aqui — quem decide é a lista acima.

    A ARTE DE FUNDO entra primeiro, e tudo o mais é desenhado sobre ela.
    """
    _draw_menu_background(surface)

    _draw_centered_text(
        surface,
        settings.WINDOW_TITLE,
        settings.FONT_TITLE_SIZE,
        settings.UI_TEXT,
        (_CENTER_X, settings.MENU_TITLE_Y),
    )
    _draw_centered_text(
        surface,
        "Proteja a máquina do tempo das anomalias",
        settings.FONT_BODY_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.MENU_SUBTITLE_Y),
    )
    _draw_centered_text(
        surface,
        "Escolha o personagem",
        settings.FONT_HUD_SIZE,
        settings.UI_TEXT,
        (
            _CENTER_X,
            settings.MENU_CHARACTER_CARD_TOP_Y
            - settings.MENU_CHARACTER_LABEL_OFFSET_Y,
        ),
    )

    flags = _unlocked_flags(unlocked)

    for index, key in enumerate(CHARACTER_ORDER):
        _draw_character_card(
            surface,
            index,
            key,
            index == selected_index,
            unlocked=flags[index],
        )

    _draw_button(surface, play_button_rect(), "Jogar")

    # "ESC: voltar" — no menu o ESC sobe para o título, não fecha o jogo. A
    # única saída do programa é o ESC na tela inicial.
    _draw_centered_text(
        surface,
        "A/D ou ←/→: escolher  |  1-5: escolher  |  Enter: jogar  |  ESC: voltar",
        settings.FONT_SMALL_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.MENU_HINT_Y),
    )

    if confirm_quit:
        draw_confirm_box(surface, confirm_selection)


def draw_pause(surface, confirm_quit=False, confirm_selection=1):
    """Desenha a tela de pausa."""
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        "PAUSADO",
        settings.FONT_TITLE_SIZE,
        settings.UI_TEXT,
        (_CENTER_X, settings.PAUSE_TITLE_Y),
    )

    _draw_button(surface, pause_resume_button_rect(), "Continuar")
    _draw_button(surface, pause_menu_button_rect(), "Menu")

    _draw_centered_text(
        surface,
        "ESC: menu",
        settings.FONT_HUD_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.PAUSE_HINT_Y),
    )

    if confirm_quit:
        draw_confirm_box(surface, confirm_selection)


def format_run_stats(stats):
    """Transforma o dicionário de estatísticas da run em linhas de texto."""
    if not stats:
        stats = {}

    def value_or_dash(value):
        return "-" if value is None else str(value)

    character = character_display_name(stats.get("character") or "-")

    time_survived = stats.get("time_survived")
    time_str = "-" if time_survived is None else f"{time_survived:.1f}s"

    return [
        f"Personagem: {character}",
        f"Tempo sobrevivido: {time_str}",
        f"Onda alcançada: {value_or_dash(stats.get('wave'))}",
        f"Mortes: {value_or_dash(stats.get('deaths'))}",
        f"Abates: {value_or_dash(stats.get('kills'))}",
        f"Fragmentos: {value_or_dash(stats.get('fragments'))}",
        f"Essências: {value_or_dash(stats.get('essences'))}",
    ]


def _draw_stats_box(surface):
    """Caixa de estatísticas do fim de jogo. Devolve (rect, x, y_inicial).

    Extraída porque derrota e vitória usam a MESMA caixa. Uma cópia em cada
    função sairia de sincronia na primeira mudança de estilo.
    """
    box = pygame.Rect(0, 0, *settings.GAMEOVER_STATS_BOX_SIZE)
    box.center = (_CENTER_X, settings.GAMEOVER_STATS_BOX_CENTER_Y)

    pygame.draw.rect(
        surface, settings.UI_BUTTON_FILL, box, border_radius=settings.UI_BOX_RADIUS
    )
    pygame.draw.rect(
        surface,
        settings.UI_BUTTON_BORDER,
        box,
        width=settings.UI_LINE_WIDTH,
        border_radius=settings.UI_BOX_RADIUS,
    )

    x = box.left + settings.GAMEOVER_STATS_TEXT_INSET_X
    y = box.top + settings.GAMEOVER_STATS_LINE1_INSET_Y
    return box, x, y


def draw_game_over(surface, stats):
    """Desenha a tela de fim de jogo por DERROTA."""
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        "FIM DE JOGO",
        settings.FONT_TITLE_SIZE,
        settings.RED,
        (_CENTER_X, settings.GAMEOVER_TITLE_Y),
    )

    _, x, y = _draw_stats_box(surface)
    for line in format_run_stats(stats):
        img = _get_font(settings.FONT_HUD_SIZE).render(line, True, settings.UI_TEXT)
        surface.blit(img, (x, y))
        y += settings.GAMEOVER_STATS_LINE_SPACING

    _draw_button(surface, gameover_restart_button_rect(), "Reiniciar")
    _draw_button(surface, gameover_menu_button_rect(), "Menu")

    _draw_centered_text(
        surface,
        "Reiniciar mantém o personagem  |  Menu para trocar",
        settings.FONT_SMALL_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.GAMEOVER_MENU_BUTTON_Y + 52),
    )


def draw_game_won(surface, stats):
    """Desenha a tela de VITÓRIA: o chefe final caiu.

    Mesmo layout da derrota, com três diferenças deliberadas:
      1. título em verde, "JOGO GANHO" — a cor é o primeiro sinal;
      2. uma linha de fecho abaixo do título, que dá sentido à conquista;
      3. o botão diz "Jogar de novo" em vez de "Reiniciar", porque reiniciar
         sugere repetir uma tentativa que falhou.
    """
    surface.fill(settings.BACKGROUND_COLOR)

    _draw_centered_text(
        surface,
        "JOGO GANHO",
        settings.FONT_TITLE_SIZE,
        _WIN_COLOR,
        (_CENTER_X, settings.GAMEOVER_TITLE_Y),
    )

    _draw_centered_text(
        surface,
        "O Devorador caiu. O tempo está a salvo.",
        settings.FONT_BODY_SIZE,
        settings.UI_TEXT,
        (_CENTER_X, settings.GAMEOVER_TITLE_Y + 46),
    )

    _, x, y = _draw_stats_box(surface)
    for line in format_run_stats(stats):
        img = _get_font(settings.FONT_HUD_SIZE).render(line, True, settings.UI_TEXT)
        surface.blit(img, (x, y))
        y += settings.GAMEOVER_STATS_LINE_SPACING

    _draw_button(surface, gamewon_restart_button_rect(), "Jogar de novo")
    _draw_button(surface, gamewon_menu_button_rect(), "Menu")

    _draw_centered_text(
        surface,
        "Escolha outro personagem ou tente outra vez",
        settings.FONT_SMALL_SIZE,
        settings.LIGHT_GRAY,
        (_CENTER_X, settings.GAMEOVER_MENU_BUTTON_Y + 52),
    )