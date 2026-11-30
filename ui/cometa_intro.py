"""
ui/cometa_intro.py
A CINEMÁTICA DE ENTRADA DA RUN: a animação do cometa.

O QUE ESTE MÓDULO É
Uma sequência de quadros em tela cheia que roda DEPOIS da escolha de
personagem e ANTES da run. Não conhece o StateManager: expõe `is_finished()` e
quem chamou decide o que fazer com isso.

AS TRÊS FASES
    frames    os quadros rodam em sequência, a COMETA_FPS quadros por segundo;
    hold      o ÚLTIMO quadro fica parado por COMETA_HOLD_SECONDS;
    dissolve  o quadro perde opacidade até zero, revelando a tela do jogo.

POR QUE O ÚLTIMO QUADRO FICA PARADO
A animação termina num quadro de impacto. Emendada direto no jogo, ninguém
teria tempo de lê-lo — e é ele que faz a passagem parecer uma chegada, e não um
corte. Dois segundos é o tempo de respirar.

POR QUE O DISSOLVE ACONTECE AQUI, E NÃO NUMA TELA PRETA
Durante o dissolve, quem está ATRÁS é a tela do jogo, desenhada pelo
PlayingState. O cometa perde opacidade SOBRE ela, então a passagem é uma
dissolução de verdade: o mundo aparece por baixo, com HUD e cenário.

Isso é possível porque o PlayingState já foi inicializado antes da cinemática
começar (`reset_run`), mas ainda não foi atualizado: o mundo está no estado
inicial, parado, que é exatamente o que se quer revelar.

--------------------------------------------------------------------------
COMO OS QUADROS SÃO ENCONTRADOS — E POR QUE MUDOU
--------------------------------------------------------------------------
A primeira versão montava o nome esperado (`cometa_1.png`) e testava arquivo
por arquivo. Quando o nome não batia — por zero à esquerda, por hífen, por
espaço —, nada era encontrado, a cinemática nascia concluída e o jogo abria
direto, sem nenhum aviso.

Agora a busca é pelo NÚMERO dentro do nome:

    cometa_1.png   cometa_01.png   cometa1.png   cometa (1).png   cometa-001.png

Todos produzem o índice 1. A extração é por dígitos: o primeiro número que
aparece no radical do arquivo vira o índice. Isso elimina a classe inteira de
erro "o nome não é exatamente o que o código espera".

A pasta também é procurada, não presumida:
  1. settings.COMETA_DIR, se existir;
  2. SPRITES_DIR/ui/cometa e SPRITES_DIR/cometa;
  3. qualquer pasta chamada "cometa" na árvore do projeto, até 5 níveis.

DIAGNÓSTICO NO CONSOLE — sempre que a cinemática começar
    [cometa] quadros: 22 de 22  ->  ...
    [cometa] NENHUM quadro encontrado. Procurei em: ...

E existe um diagnóstico sob demanda, para rodar no console do PyCharm:

    from ui import cometa_intro
    cometa_intro.diagnose()

Ele lista as pastas varridas, os arquivos com número encontrados e o que falta.

ARTE AUSENTE NÃO TRAVA O JOGO
Se nenhum quadro for encontrado, a fase já nasce concluída e o jogo entra
direto. Perder a cinemática é melhor que impedir a partida.
"""

import re
from pathlib import Path

import pygame

from config import settings


# ---------------------------------------------------------------------------
# Fases
# ---------------------------------------------------------------------------
PHASE_FRAMES = "frames"
PHASE_HOLD = "hold"
PHASE_DISSOLVE = "dissolve"
PHASE_DONE = "done"

# Reservas, usadas quando settings não define os valores.
_DEFAULT_FRAME_COUNT = 22
_DEFAULT_FPS = 24.0
_DEFAULT_HOLD = 2.0
_DEFAULT_FADE = 1.2
_DEFAULT_FADE_IN = 0.20
_DEFAULT_FILL_MODE = "fit"

# Fundo das fases que não têm o jogo atrás. Preto de cinema, não a cor de
# interface — a cinemática não é uma tela de menu.
_BACKDROP_COLOR = (0, 0, 0)

# Extensões aceitas.
_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".webp"})

# Pastas que nunca contêm arte e só custam tempo para percorrer.
_SKIP_DIRS = frozenset(
    {
        "__pycache__", ".git", ".idea", ".vscode", "venv", ".venv",
        "env", "build", "dist", "saves", "node_modules",
    }
)

# Profundidade máxima da varredura atrás da pasta "cometa".
_MAX_SEARCH_DEPTH = 5

# Caches. Chaveados por tamanho, contagem e modo: o mesmo arquivo pode ser
# pedido em resoluções diferentes, e uma imagem escalada não serve para outra.
_FRAMES_CACHE = {}
_INDEX_CACHE = {}

# Garante que o aviso de diagnóstico apareça uma vez por execução, não por
# tentativa de criar a cinemática.
_DIAGNOSED = False


# ---------------------------------------------------------------------------
# Leitura de settings tolerante
# ---------------------------------------------------------------------------
def _number(name, fallback, minimum=0.0):
    """Número de settings, com piso. Nunca devolve valor inválido."""
    try:
        value = float(getattr(settings, name, fallback))
    except (TypeError, ValueError):
        return float(fallback)
    return max(minimum, value)


def _frame_count():
    """Quantos quadros a sequência tem."""
    try:
        count = int(getattr(settings, "COMETA_FRAME_COUNT", _DEFAULT_FRAME_COUNT))
    except (TypeError, ValueError):
        return _DEFAULT_FRAME_COUNT
    return max(1, count)


def _fill_mode():
    """Modo de preenchimento, restrito aos três valores válidos."""
    mode = getattr(settings, "COMETA_FILL_MODE", _DEFAULT_FILL_MODE)
    if not isinstance(mode, str):
        return _DEFAULT_FILL_MODE
    mode = mode.strip().lower()
    if mode in ("fit", "cover", "stretch"):
        return mode
    return _DEFAULT_FILL_MODE


def _to_path(value):
    """Converte um valor de settings em Path, ou None."""
    if value is None:
        return None
    try:
        return Path(value)
    except TypeError:
        return None


# ---------------------------------------------------------------------------
# Localização da pasta e dos quadros
# ---------------------------------------------------------------------------
def _known_dirs():
    """Pastas candidatas declaradas ou derivadas de settings.

    Todas por `getattr`: uma constante ausente apenas não entra na lista. A
    pasta é derivada de quatro jeitos diferentes porque este módulo não pode
    exigir que settings declare COMETA_DIR — ele funciona mesmo que você só
    crie a pasta e os PNGs.
    """
    folders = []

    def push(path):
        if path is not None and path not in folders:
            folders.append(path)

    push(_to_path(getattr(settings, "COMETA_DIR", None)))

    sprites_dir = _to_path(getattr(settings, "SPRITES_DIR", None))
    if sprites_dir is not None:
        push(sprites_dir / "ui" / "cometa")
        push(sprites_dir / "cometa")

    base_dir = _to_path(getattr(settings, "BASE_DIR", None))
    if base_dir is not None:
        push(base_dir / "assets" / "sprites" / "ui" / "cometa")
        push(base_dir / "assets" / "sprites" / "cometa")

    # ui/cometa_intro.py -> ui/ -> raiz do projeto
    try:
        here = Path(__file__).resolve()
        push(here.parent.parent / "assets" / "sprites" / "ui" / "cometa")
    except (NameError, OSError, ValueError):
        pass

    return folders


def _walk_for_cometa_dir(root):
    """Desce a árvore de `root` procurando uma pasta chamada "cometa"."""
    current = [root]

    for _ in range(_MAX_SEARCH_DEPTH):
        if not current:
            return None

        following = []

        for folder in current:
            try:
                entries = list(folder.iterdir())
            except (OSError, PermissionError):
                continue

            for entry in entries:
                try:
                    if not entry.is_dir():
                        continue
                except OSError:
                    continue

                name = entry.name.lower()
                if name in _SKIP_DIRS:
                    continue

                # Achou: só vale se houver imagem dentro.
                if name == "cometa" and _folder_has_images(entry):
                    return entry

                following.append(entry)

        current = following

    return None


def _folder_has_images(folder):
    """True se a pasta tem pelo menos uma imagem."""
    try:
        entries = folder.iterdir()
    except (OSError, PermissionError):
        return False

    for entry in entries:
        try:
            if entry.is_file() and entry.suffix.lower() in _SUFFIXES:
                return True
        except OSError:
            continue

    return False


def _candidate_dirs():
    """Pastas que existem e podem conter os quadros, em ordem de preferência."""
    folders = []

    for folder in _known_dirs():
        try:
            if folder.is_dir():
                folders.append(folder)
        except OSError:
            continue

    if folders:
        return folders

    # Nenhuma pasta derivada existe: procura na árvore do projeto. É o que
    # salva o caso de a arte estar num caminho que settings não declara.
    roots = []
    base_dir = _to_path(getattr(settings, "BASE_DIR", None))
    if base_dir is not None:
        roots.append(base_dir)
    try:
        here = Path(__file__).resolve()
        roots.append(here.parent.parent)
    except (NameError, OSError, ValueError):
        pass

    for root in roots:
        try:
            if not root.is_dir():
                continue
        except OSError:
            continue
        found = _walk_for_cometa_dir(root)
        if found is not None:
            return [found]

    return []


def _index_from_stem(stem):
    """Primeiro número do radical do arquivo, ou None.

    "cometa_7" -> 7 | "cometa_07" -> 7 | "cometa7" -> 7 | "cometa (7)" -> 7

    A extração por dígitos é o que elimina a dependência do nome exato. Um
    arquivo fora do padrão ainda entra, desde que tenha um número.
    """
    match = re.search(r"(\d+)", stem)
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def _scan_folder(folder):
    """Mapa {índice: caminho} dos quadros de uma pasta.

    O resultado fica em cache por caminho da pasta. Um arquivo com nome fora do
    padrão e sem número é ignorado — não há como ordená-lo.
    """
    key = str(folder)
    cached = _INDEX_CACHE.get(key)
    if cached is not None:
        return cached

    found = {}

    try:
        entries = sorted(folder.iterdir())
    except (OSError, PermissionError):
        _INDEX_CACHE[key] = found
        return found

    for entry in entries:
        try:
            if not entry.is_file():
                continue
            if entry.suffix.lower() not in _SUFFIXES:
                continue
        except OSError:
            continue

        index = _index_from_stem(entry.stem)
        if index is None or index in found:
            continue

        found[index] = entry

    _INDEX_CACHE[key] = found
    return found


def _index_map():
    """Mapa {índice: caminho} unindo as pastas candidatas.

    A ORDEM IMPORTA: a primeira pasta que tiver um índice vence. Assim uma
    pasta preferida com 22 quadros não é sobrescrita por uma pasta secundária
    com quadros de mesmo número.
    """
    merged = {}

    for folder in _candidate_dirs():
        for index, path in _scan_folder(folder).items():
            merged.setdefault(index, path)

    return merged


def frames_found():
    """Quantos quadros existem no disco. Diagnóstico."""
    limit = _frame_count()
    index_map = _index_map()
    return sum(1 for index in range(1, limit + 1) if index in index_map)


def missing_frames():
    """Lista dos índices ausentes, até o limite. Diagnóstico."""
    limit = _frame_count()
    index_map = _index_map()
    return [index for index in range(1, limit + 1) if index not in index_map]


# ---------------------------------------------------------------------------
# Escala dos quadros
# ---------------------------------------------------------------------------
def _canvas(size):
    """Superfície de destino, já convertida quando possível.

    SEM SRCALPHA de propósito: uma superfície opaca aceita `set_alpha` de forma
    confiável, e é `set_alpha` que faz o dissolve. Numa superfície com alfa por
    pixel, o `set_alpha` é ignorado em algumas versões do pygame e o cometa
    nunca desapareceria.
    """
    surface = pygame.Surface(size)
    try:
        return surface.convert()
    except pygame.error:
        return surface


def _fit_to_screen(image, size, mode):
    """Encaixa um quadro no tamanho da tela.

    `stretch` distorce para preencher; `cover` preenche cortando o excedente;
    `fit` mantém a arte inteira, com tarja preta. `fit` é o padrão porque a arte
    do cometa tende a ser quadrada: esticá-la para 16:9 deformaria o desenho.
    """
    native_w, native_h = image.get_size()
    target_w, target_h = size

    if native_w <= 0 or native_h <= 0 or target_w <= 0 or target_h <= 0:
        return image

    if mode == "stretch":
        scaled_size = size
    else:
        ratio_w = target_w / native_w
        ratio_h = target_h / native_h
        factor = max(ratio_w, ratio_h) if mode == "cover" else min(ratio_w, ratio_h)
        scaled_size = (
            max(1, int(round(native_w * factor))),
            max(1, int(round(native_h * factor))),
        )

    try:
        scaled = pygame.transform.scale(image, scaled_size)
    except (pygame.error, ValueError):
        return image

    result = _canvas(size)
    result.fill(_BACKDROP_COLOR)
    result.blit(
        scaled,
        (
            (target_w - scaled.get_width()) // 2,
            (target_h - scaled.get_height()) // 2,
        ),
    )
    return result


def _load_frames(size):
    """Todos os quadros escalados, na ordem 1..N. Lista vazia se não houver arte."""
    mode = _fill_mode()
    count = _frame_count()

    cache_key = (tuple(size), count, mode)
    cached = _FRAMES_CACHE.get(cache_key)
    if cached is not None:
        return cached

    index_map = _index_map()
    frames = []

    for index in range(1, count + 1):
        path = index_map.get(index)
        if path is None:
            continue
        try:
            image = pygame.image.load(str(path)).convert_alpha()
        except (pygame.error, OSError) as error:
            print(f"[cometa] falha ao abrir {path}: {error}")
            continue
        frames.append(_fit_to_screen(image, size, mode))

    _FRAMES_CACHE[cache_key] = frames
    return frames


def clear_cache():
    """Descarta os quadros e os índices em memória. Chamado no F4, se quiser."""
    global _DIAGNOSED
    _FRAMES_CACHE.clear()
    _INDEX_CACHE.clear()
    _DIAGNOSED = False


# ---------------------------------------------------------------------------
# Diagnóstico
# ---------------------------------------------------------------------------
def diagnose():
    """Relatório completo no console. Rode no PyCharm quando algo não aparecer:

        from ui import cometa_intro
        cometa_intro.diagnose()
    """
    print("[cometa] ---- diagnostico ----")

    dirs = _candidate_dirs()
    print(f"[cometa] pastas candidatas ({len(dirs)}):")
    for folder in dirs:
        print(f"[cometa]   {folder}")

    index_map = _index_map()
    limit = _frame_count()
    print(f"[cometa] arquivos com numero encontrados: {len(index_map)}")
    for index in sorted(index_map)[:30]:
        print(f"[cometa]   {index}: {index_map[index]}")

    present = [index for index in range(1, limit + 1) if index in index_map]
    missing = [index for index in range(1, limit + 1) if index not in index_map]

    print(f"[cometa] quadros 1..{limit}: {len(present)} presentes")
    if missing:
        print(f"[cometa] faltando: {missing}")

    if not index_map:
        print("[cometa] NENHUM arquivo de imagem com numero foi encontrado.")
        print("[cometa] verifique se os PNGs estao em assets/sprites/ui/cometa/")

    print("[cometa] ---- fim ----")


def _report_once(found, total):
    """Aviso automático, uma vez por execução, ao criar a cinemática."""
    global _DIAGNOSED
    if _DIAGNOSED:
        return
    _DIAGNOSED = True

    if found <= 0:
        print("[cometa] NENHUM quadro encontrado: a cinematica sera pulada.")
        diagnose()
        return

    print(f"[cometa] quadros: {found} de {total}")


# ---------------------------------------------------------------------------
# Cinemática
# ---------------------------------------------------------------------------
class CometaIntro:
    """A animação do cometa, do primeiro quadro ao dissolve final.

    Ciclo de uso (feito pelo StateManager):
        update(dt)
        draw(surface, background_draw=...)   # a cada frame
        is_finished()                        # True quando a run deve começar
    """

    def __init__(self, size=None):
        if size is None:
            size = (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)

        self.size = (int(size[0]), int(size[1]))

        self.fps = _number("COMETA_FPS", _DEFAULT_FPS, minimum=1.0)
        self.hold_seconds = _number("COMETA_HOLD_SECONDS", _DEFAULT_HOLD)
        self.fade_seconds = _number("COMETA_FADE_SECONDS", _DEFAULT_FADE)
        self.fade_in_seconds = _number(
            "COMETA_FADE_IN_SECONDS", _DEFAULT_FADE_IN
        )

        self.frames = _load_frames(self.size)

        _report_once(len(self.frames), _frame_count())

        # Sem arte, a cinemática nasce concluída: o jogo entra direto.
        self.phase = PHASE_FRAMES if self.frames else PHASE_DONE

        self.phase_time = 0.0
        self.elapsed = 0.0

    # ------------------------------------------------------------------
    # Tempo
    # ------------------------------------------------------------------
    def frames_seconds(self):
        """Duração da sequência de quadros, calculada sobre o que carregou."""
        if not self.frames:
            return 0.0
        return len(self.frames) / max(0.001, self.fps)

    def total_seconds(self):
        """Duração prevista da cinemática inteira. Usado em depuração."""
        return self.frames_seconds() + self.hold_seconds + self.fade_seconds

    # ------------------------------------------------------------------
    # Consulta
    # ------------------------------------------------------------------
    def is_finished(self):
        """True quando a cinemática acabou e a run deve começar."""
        return self.phase == PHASE_DONE

    def is_dissolving(self):
        """True durante o dissolve, quando o jogo aparece por baixo."""
        return self.phase == PHASE_DISSOLVE

    def frame_index(self):
        """Índice do quadro a desenhar, ou None sem arte."""
        if not self.frames:
            return None

        if self.phase in (PHASE_HOLD, PHASE_DISSOLVE):
            return len(self.frames) - 1

        index = int(self.phase_time * self.fps)
        return max(0, min(len(self.frames) - 1, index))

    def alpha(self):
        """Opacidade do quadro, de 0.0 a 1.0."""
        if self.phase == PHASE_FRAMES:
            if self.fade_in_seconds <= 0.0:
                return 1.0
            return max(0.0, min(1.0, self.phase_time / self.fade_in_seconds))

        if self.phase == PHASE_HOLD:
            return 1.0

        if self.phase == PHASE_DISSOLVE:
            if self.fade_seconds <= 0.0:
                return 0.0
            return max(0.0, min(1.0, 1.0 - (self.phase_time / self.fade_seconds)))

        return 0.0

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt):
        """Avança a cinemática e troca de fase quando o tempo vence."""
        if self.phase == PHASE_DONE:
            return

        self.phase_time += dt
        self.elapsed += dt

        if self.phase == PHASE_FRAMES:
            if self.phase_time >= self.frames_seconds():
                self.phase = PHASE_HOLD
                self.phase_time = 0.0
            return

        if self.phase == PHASE_HOLD:
            if self.phase_time >= self.hold_seconds:
                if self.fade_seconds <= 0.0:
                    self.phase = PHASE_DONE
                else:
                    self.phase = PHASE_DISSOLVE
                    self.phase_time = 0.0
            return

        if self.phase == PHASE_DISSOLVE:
            if self.phase_time >= self.fade_seconds:
                self.phase = PHASE_DONE

    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    def draw(self, surface, background_draw=None):
        """Desenha a cinemática.

        `background_draw` é uma função sem argumentos que desenha a tela do
        jogo. Ela é chamada SÓ durante o dissolve, e é o que transforma o fim da
        animação numa dissolução em vez de um corte para o preto.
        """
        if self.phase == PHASE_DONE:
            return

        if self.phase == PHASE_DISSOLVE and callable(background_draw):
            background_draw()
        else:
            surface.fill(_BACKDROP_COLOR)

        index = self.frame_index()
        if index is None:
            return

        image = self.frames[index]
        alpha = self.alpha()

        if alpha >= 1.0:
            surface.blit(image, (0, 0))
            return

        if alpha <= 0.0:
            return

        image.set_alpha(int(round(alpha * 255)))
        surface.blit(image, (0, 0))
        image.set_alpha(255)