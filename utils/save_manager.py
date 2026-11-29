"""
utils/save_manager.py
Persistência dos saves do Espaço Inefável (até 6 slots).

POR QUE ESTE MÓDULO EXISTE
O jogo não salva a partida em andamento — continua sem estado de run gravado.
O que ele guarda é o que precisa sobreviver ao fechamento do programa:

- qual personagem aquele save usa;
- se aquele save já viu o tutorial;
- um resumo de progresso (onda recorde, runs, abates, tempo total).

É esse terceiro item que permite "todo save novo tem tutorial": a marca de
tutorial visto mora DENTRO do save, não no StateManager. Fechar e abrir o jogo
não apaga a marca, e criar um save novo sempre cria uma marca vazia.

FORMATO: um único arquivo JSON em settings.SAVE_FILE
(BASE_DIR/saves/saves.json). Sem banco de dados, sem dependência nova: json,
pathlib e datetime são da biblioteca padrão.

    {
      "version": 1,
      "slots": [ {...}, null, null, {...}, null, null ]
    }

Um slot vazio é `null`. Isso é o que a tela de saves lê para decidir entre
"Novo jogo" e o resumo de progresso.

INTEGRIDADE
1. Leitura tolerante: arquivo inexistente, JSON inválido ou campo com tipo
   errado NÃO derrubam o jogo. O que não puder ser lido vira slot vazio.
2. Gravação atômica: escreve num .tmp e só então substitui o original com
   os.replace. Uma queda de energia no meio da escrita deixa o arquivo antigo
   intacto, em vez de um JSON pela metade.
3. Cache em memória: o arquivo é lido uma vez por execução. As funções abaixo
   atualizam o cache e regravam o arquivo na hora, então dois pontos do jogo
   nunca veem estados diferentes.

ONDE OS SAVES FICAM
AO LADO DO JOGO, na pasta `saves/`. Apagar saves.json zera os seis slots; é o
"reset de fábrica" do sistema de saves.
"""

import json
from datetime import datetime

from config import settings


# Cache dos seis slots. None = ainda não lido do disco nesta execução.
_cache = None


# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------
def _now():
    """Carimbo de data/hora em ISO 8601, sem microssegundos."""
    return datetime.now().isoformat(timespec="seconds")


def _empty_slots():
    """Lista de slots vazios, do tamanho configurado."""
    return [None] * int(settings.SAVE_SLOT_COUNT)


def _new_entry(index, character):
    """Save recém-criado: tutorial pendente, progresso zerado."""
    return {
        "slot": int(index),
        "character": character or settings.SAVE_DEFAULT_CHARACTER,
        "tutorial_seen": False,
        "created_at": _now(),
        "updated_at": _now(),
        "best_wave": 0,
        "runs": 0,
        "kills_total": 0,
        "time_total": 0.0,
    }


def _normalize(raw, index):
    """Converte um dicionário lido do JSON num save válido.

    Cada campo é convertido com um valor de reserva. Assim um arquivo editado à
    mão (ou de uma versão futura) não quebra a tela de saves: no pior caso o
    progresso aparece zerado.
    """
    entry = _new_entry(index, settings.SAVE_DEFAULT_CHARACTER)

    character = raw.get("character")
    if isinstance(character, str) and character:
        entry["character"] = character

    entry["tutorial_seen"] = bool(raw.get("tutorial_seen", False))

    for field in ("created_at", "updated_at"):
        value = raw.get(field)
        if isinstance(value, str) and value:
            entry[field] = value

    for field in ("best_wave", "runs", "kills_total"):
        try:
            entry[field] = max(0, int(raw.get(field, 0)))
        except (TypeError, ValueError):
            entry[field] = 0

    try:
        entry["time_total"] = max(0.0, float(raw.get("time_total", 0.0)))
    except (TypeError, ValueError):
        entry["time_total"] = 0.0

    return entry


# ---------------------------------------------------------------------------
# Leitura e gravação
# ---------------------------------------------------------------------------
def load():
    """Devolve a lista dos seis slots, lendo o disco na primeira chamada.

    A lista devolvida é a MESMA referência do cache: quem alterar um save deve
    fazer isso pelas funções deste módulo, para a gravação acontecer.
    """
    global _cache

    if _cache is not None:
        return _cache

    slots = _empty_slots()
    path = settings.SAVE_FILE

    try:
        if path.is_file():
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            raw_slots = data.get("slots") if isinstance(data, dict) else None
            if isinstance(raw_slots, list):
                for index in range(min(len(raw_slots), len(slots))):
                    raw = raw_slots[index]
                    if isinstance(raw, dict):
                        slots[index] = _normalize(raw, index)
    except (OSError, ValueError):
        # Arquivo ilegível: começa limpo em vez de impedir o jogo de abrir.
        slots = _empty_slots()

    _cache = slots
    return _cache


def save():
    """Grava os slots no disco. Devolve True se conseguiu."""
    slots = load()
    path = settings.SAVE_FILE

    try:
        path.parent.mkdir(parents=True, exist_ok=True)

        payload = {"version": int(settings.SAVE_VERSION), "slots": slots}
        temporary = path.parent / (path.name + ".tmp")

        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)

        # os.replace é atômico no mesmo sistema de arquivos: o original só
        # desaparece quando o novo já está escrito por inteiro.
        temporary.replace(path)
        return True
    except OSError:
        return False


def reload():
    """Descarta o cache e relê o arquivo. Útil em teste."""
    global _cache
    _cache = None
    return load()


# ---------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------
def slot_count():
    """Quantidade de slots configurada."""
    return int(settings.SAVE_SLOT_COUNT)


def get(index):
    """Save de um slot, ou None se estiver vazio/fora da faixa."""
    slots = load()
    if 0 <= int(index) < len(slots):
        return slots[int(index)]
    return None


def is_empty(index):
    """True quando o slot não tem save."""
    return get(index) is None


def first_empty():
    """Índice do primeiro slot vazio, ou None se os seis estiverem ocupados."""
    for index, entry in enumerate(load()):
        if entry is None:
            return index
    return None


def any_save():
    """True se existe pelo menos um save."""
    return any(entry is not None for entry in load())


# ---------------------------------------------------------------------------
# Alterações
# ---------------------------------------------------------------------------
def create(index, character=None):
    """Cria um save vazio no slot. Devolve a entrada criada, ou None."""
    slots = load()
    index = int(index)
    if not (0 <= index < len(slots)):
        return None

    entry = _new_entry(index, character or settings.SAVE_DEFAULT_CHARACTER)
    slots[index] = entry
    save()
    return entry


def delete(index):
    """Apaga o save do slot. Devolve True se havia algo para apagar."""
    slots = load()
    index = int(index)
    if not (0 <= index < len(slots)) or slots[index] is None:
        return False

    slots[index] = None
    save()
    return True


def mark_tutorial_seen(index):
    """Marca o tutorial daquele save como já visto."""
    entry = get(index)
    if entry is None:
        return False

    entry["tutorial_seen"] = True
    entry["updated_at"] = _now()
    save()
    return True


def needs_tutorial(index):
    """True quando aquele save ainda não viu o tutorial."""
    entry = get(index)
    if entry is None:
        return False
    return not bool(entry.get("tutorial_seen"))


def set_character(index, character):
    """Guarda o personagem escolhido naquele save."""
    entry = get(index)
    if entry is None or not character:
        return False

    entry["character"] = character
    entry["updated_at"] = _now()
    save()
    return True


def record_run(index, stats):
    """Atualiza o resumo de progresso com o resultado de uma run.

    `stats` é o dicionário montado por PlayingState._build_run_stats():
    character, time_survived, wave, deaths, kills, fragments, essences.

    O save guarda apenas RECORDES — onda recorde, quantidade de runs, abates
    somados e tempo somado. A run em si não é retomável, então não há nada além
    disso para gravar.
    """
    entry = get(index)
    if entry is None or not stats:
        return False

    try:
        wave = max(0, int(stats.get("wave", 0)))
    except (TypeError, ValueError):
        wave = 0

    try:
        kills = max(0, int(stats.get("kills", 0)))
    except (TypeError, ValueError):
        kills = 0

    try:
        survived = max(0.0, float(stats.get("time_survived", 0.0)))
    except (TypeError, ValueError):
        survived = 0.0

    entry["best_wave"] = max(int(entry.get("best_wave", 0)), wave)
    entry["runs"] = int(entry.get("runs", 0)) + 1
    entry["kills_total"] = int(entry.get("kills_total", 0)) + kills
    entry["time_total"] = float(entry.get("time_total", 0.0)) + survived

    character = stats.get("character")
    if isinstance(character, str) and character:
        entry["character"] = character

    entry["updated_at"] = _now()
    save()
    return True