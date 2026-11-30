"""
systems/unlock_system.py
Desbloqueio de personagens por progresso salvo.

O QUE ESTE MÓDULO É
A regra de "quem já pode ser escolhido" no menu de personagem, isolada do resto
do jogo. Não desenha nada, não conhece estado e não guarda nada em memória: é
consulta pura.

--------------------------------------------------------------------------
POR QUE O DESBLOQUEIO É ANCORADO NO RECORDE, E NÃO NA RUN ATUAL
--------------------------------------------------------------------------
Duas leituras possíveis de "chegar na onda 10":

  1. a onda da RUN ATUAL — desbloquearia ao vivo, mas voltaria atrás ao morrer
     e recomeçar da onda 1. Todo desbloqueio seria temporário, e o jogador
     perderia acesso a um personagem que já tinha usado;
  2. o RECORDE já alcançado, salvo no save — alcançou uma vez, é seu.

Este módulo implementa a segunda. É por isso que ele lê de `save_manager` e
nunca de `wave_manager`: a onda corrente é um dado da partida, o recorde é um
dado do jogador.

O save_manager já grava isso corretamente: `record_run()` usa
`max(entry["best_wave"], wave)`, então o recorde nunca retrocede.

--------------------------------------------------------------------------
A ONDA DE LARGADA: POR QUE O RECORDE 0 VIROU 1
--------------------------------------------------------------------------
Um save recém-criado tem `best_wave: 0` — ele ainda não jogou nada. Se a regra
fosse literal (`0 >= 1` → False), o CALEB nasceria trancado em todo save novo e
o jogador não conseguiria abrir o jogo.

Por isso `_STARTING_WAVE` existe: sempre que HÁ um save, o progresso mínimo é 1
(a largada). Zero fica reservado para "nenhum save aberto", que é o único caso
em que nenhum personagem deveria contar como liberado — e mesmo aí o menu já
foi sincronizado para não mostrar cartão trancado em foco.

--------------------------------------------------------------------------
FONTE DO NÚMERO
--------------------------------------------------------------------------
config/balance.py -> CHARACTER_UNLOCK_WAVES

    {"caleb": 1, "eva": 10, "dr_pj": 20, "irina": 30, "sofia": 40}

Personagem ausente da tabela é tratado como LIVRE (onda 1). Isso é de propósito:
adicionar um personagem novo em ui/menus.py sem tocar em balance não pode deixar
o jogo com um cartão impossível de abrir.

--------------------------------------------------------------------------
LEITURA DEFENSIVA DO SAVE
--------------------------------------------------------------------------
O nome exato do campo de recorde vive em utils/save_manager.py, que este módulo
não importa no topo (evita ciclo: save_manager e state_manager se conhecem).
Por isso `_pick_progress()` aceita vários nomes plausíveis e também procura um
dicionário aninhado "record".

O nome canônico, conferido no save_manager real, é `best_wave`. Os outros são
reserva para o caso de você renomear o campo um dia — e, se renomear, é só
ajustar `_PROGRESS_KEYS`, um lugar só.
"""

from config import balance


# Onda exigida quando a tabela não define nada para o personagem.
_DEFAULT_UNLOCK_WAVE = 1

# Progresso mínimo de quem TEM um save. Ver "A ONDA DE LARGADA" acima.
_STARTING_WAVE = 1

# Nomes aceitos para o recorde de onda dentro do save. A ordem é a preferência:
# o primeiro que existir e for válido vence.
#   "best_wave" é o nome gravado por save_manager.record_run().
#   Os seguintes são reserva, caso o campo seja renomeado.
_PROGRESS_KEYS = (
    "best_wave",
    "record_wave",
    "max_wave",
    "highest_wave",
    "wave",
)


# ---------------------------------------------------------------------------
# Tabela de desbloqueio
# ---------------------------------------------------------------------------
def unlock_table():
    """Dicionário character_key -> onda, ou {} se balance não definir nada."""
    table = getattr(balance, "CHARACTER_UNLOCK_WAVES", None)
    if not isinstance(table, dict):
        return {}
    return table


def unlock_wave(character_key):
    """Onda mínima para liberar o personagem. Nunca menor que 1.

    Valor inválido na tabela (texto, None, negativo) cai no padrão em vez de
    estourar: uma tabela mal editada não pode impedir o menu de abrir.
    """
    raw = unlock_table().get(character_key, _DEFAULT_UNLOCK_WAVE)
    try:
        wave = int(raw)
    except (TypeError, ValueError):
        return _DEFAULT_UNLOCK_WAVE
    return max(_DEFAULT_UNLOCK_WAVE, wave)


def requirement_label(character_key):
    """Texto do requisito, para o cartão bloqueado: "Onda 20"."""
    return f"Onda {unlock_wave(character_key)}"


# ---------------------------------------------------------------------------
# Estado de desbloqueio
# ---------------------------------------------------------------------------
def _as_wave(value):
    """Converte um valor qualquer num inteiro >= 0."""
    try:
        wave = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, wave)


def is_unlocked(character_key, best_wave):
    """True quando o recorde alcança a onda exigida pelo personagem."""
    return _as_wave(best_wave) >= unlock_wave(character_key)


def unlocked_flags(character_keys, best_wave):
    """Lista de booleanos na ORDEM recebida, para desenhar os cartões.

    A ordem é a mesma de ui/menus.py, então o índice do cartão na tela é o
    índice nesta lista. É o que permite passar a lista direto para o desenho
    sem mapear nada.
    """
    return [is_unlocked(key, best_wave) for key in character_keys]


def index_of(character_key, character_keys):
    """Índice do personagem na lista, ou -1 se não estiver nela."""
    try:
        return list(character_keys).index(character_key)
    except ValueError:
        return -1


def first_unlocked_index(character_keys, best_wave):
    """Índice do primeiro personagem LIBERADO, ou 0 se nenhum estiver.

    Usado como destino de segurança quando a seleção aponta para um cartão
    trancado.
    """
    for index, key in enumerate(character_keys):
        if is_unlocked(key, best_wave):
            return index
    return 0


def next_lock(character_keys, best_wave):
    """character_key do próximo desbloqueio, ou None se todos estão liberados.

    "Próximo" é o de MENOR onda exigida que o recorde ainda não alcançou — não
    o próximo da ordem da lista. Assim a linha de progresso do menu continua
    correta mesmo se você reordenar os personagens.
    """
    wave = _as_wave(best_wave)
    pending = [key for key in character_keys if unlock_wave(key) > wave]
    if not pending:
        return None
    return min(pending, key=unlock_wave)


# ---------------------------------------------------------------------------
# Leitura do progresso salvo
# ---------------------------------------------------------------------------
def _pick_progress(mapping):
    """Primeiro valor de onda válido dentro de um dicionário."""
    for key in _PROGRESS_KEYS:
        if key in mapping:
            wave = _as_wave(mapping.get(key))
            if wave > 0:
                return wave
    return 0


def best_wave_from_entry(entry):
    """Recorde de onda de uma entrada de save. 0 quando não há registro.

    Procura primeiro num dicionário aninhado "record" (formato em que o save
    agrupa os recordes) e depois no próprio dicionário da entrada.
    """
    if not isinstance(entry, dict):
        return 0

    record = entry.get("record")
    if isinstance(record, dict):
        nested = _pick_progress(record)
        if nested > 0:
            return nested

    return _pick_progress(entry)


def best_wave_from_save(save_index):
    """Recorde do save ativo, ou 0 se não houver save.

    O IMPORT DE save_manager É LOCAL DE PROPÓSITO. No topo, este módulo entraria
    em ciclo: save_manager é importado por state_manager, que importa este
    módulo. Local, o import só acontece na chamada, quando tudo já está
    carregado.

    A ONDA DE LARGADA ENTRA AQUI: save existente sem recorde é onda 1, não 0.
    Sem isso, o recorde 0 de um save recém-criado trancaria o Caleb.
    """
    if save_index is None:
        return 0

    from utils import save_manager

    try:
        entry = save_manager.get(save_index)
    except Exception:
        # Um save corrompido não pode derrubar o menu: sem registro, o
        # recorde é 0 e só o personagem livre fica disponível.
        return 0

    if not isinstance(entry, dict):
        return 0

    return max(_STARTING_WAVE, best_wave_from_entry(entry))


# ---------------------------------------------------------------------------
# Mensagens
# ---------------------------------------------------------------------------
def locked_message(character_key):
    """Texto do aviso ao tentar jogar com um personagem trancado."""
    return (
        f"Alcance a {requirement_label(character_key)} "
        f"para desbloquear este personagem"
    )


def progress_summary(character_keys, best_wave):
    """Linha de progresso do rodapé do menu.

    Dois formatos, porque a informação útil muda conforme o estado: com algo
    ainda trancado, interessa o próximo alvo; com tudo liberado, não há alvo.
    """
    wave = _as_wave(best_wave)
    pending = next_lock(character_keys, wave)

    if pending is None:
        return f"Recorde: onda {wave}   |   Todos os personagens liberados"

    return (
        f"Recorde: onda {wave}   |   "
        f"Próximo desbloqueio na {requirement_label(pending)}"
    )