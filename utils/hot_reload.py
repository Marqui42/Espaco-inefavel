"""
utils/hot_reload.py
Reinício TOTAL do jogo (SHIFT+F4 / CTRL+SHIFT+R).

POR QUE RECRIAR O PROCESSO, E NÃO REIMPORTAR OS MÓDULOS
`importlib.reload` troca as CLASSES por objetos novos, mas os objetos que já
existem continuam apontando para as classes antigas: um `Player` criado antes
do reload não é instância do `Player` recarregado. Como cada subsistema guarda
referências entre si (StateManager -> estados, estado -> câmera, câmera ->
buffer), recarregar um arquivo deixa a teia metade no código velho. Em pygame
isso não vira traceback: vira comportamento errado silencioso.

A alternativa confiável é substituir o PROCESSO INTEIRO. Perde-se o estado da
run — que o jogo já não salva de qualquer forma. O arquivo de saves não é
tocado.

COMO O COMANDO É MONTADO — TRÊS FONTES, EM ORDEM
sys.argv[0] NÃO é confiável: rodando pelo botão Run de uma IDE ou por atalho,
ele pode ser relativo enquanto o diretório de trabalho aponta para outro lugar.
Por isso a ordem é:
  1. o valor ABSOLUTIZADO de sys.argv[0], se existir no disco;
  2. main.py na RAIZ DO PROJETO, calculada a partir de __file__ — esta é a
     fonte que sempre funciona;
  3. o próprio executável, se o jogo estiver empacotado (PyInstaller).

POR QUE O FILHO MORRIA NO WINDOWS
Quando o jogo roda a partir de um terminal de IDE, o Python costuma estar
dentro de um job object com "matar ao fechar", e o filho herda esse vínculo:
ao o pai encerrar, o Windows mata o filho. A proteção é
CREATE_BREAKAWAY_FROM_JOB, que tira o filho do job. Ele só é aceito quando o
job permite fuga; quando não permite, a chamada falha com OSError e o módulo
tenta a próxima combinação de flags.

CREATE_NEW_PROCESS_GROUP isola o filho de Ctrl+C enviado ao console do pai.
DETACHED_PROCESS é o último recurso: roda sem console e não pode ser morto por
fechamento de console, ao custo de não mostrar prints.

O QUE ESTE MÓDULO NÃO FAZ
Não fecha o pygame e não encerra o loop. Quem decide isso é o Game, e ele só
encerra depois de receber True.
"""

import os
import subprocess
import sys
from pathlib import Path


# Variáveis usadas para transportar o estado da janela para o processo novo.
WINDOWED_FLAG = "ESPACO_INEFAVEL_START_WINDOWED"
WINDOW_SIZE_FLAG = "ESPACO_INEFAVEL_WINDOW_SIZE"


def project_root():
    """Raiz do projeto, calculada da posição deste arquivo.

    hot_reload.py está em <raiz>/utils/, então a raiz é duas pastas acima. É a
    única referência que NÃO depende de como o jogo foi iniciado.
    """
    return Path(__file__).resolve().parent.parent


def _frozen():
    """True quando o jogo roda empacotado (PyInstaller, cx_Freeze)."""
    return bool(getattr(sys, "frozen", False))


def _launch_commands():
    """Lista de comandos candidatos, do mais provável ao mais improvisado."""
    executable = sys.executable or ""
    if not executable:
        return []

    arguments = list(sys.argv[1:]) if sys.argv else []

    if _frozen():
        return [[executable] + arguments]

    commands = []

    # 1. sys.argv[0] absolutizado, se apontar para um arquivo real.
    script_argument = sys.argv[0] if sys.argv else ""
    if script_argument:
        absolute = os.path.abspath(script_argument)
        if os.path.isfile(absolute):
            commands.append([executable, absolute] + arguments)

    # 2. main.py na raiz do projeto.
    main_script = project_root() / "main.py"
    try:
        if main_script.is_file():
            candidate = [executable, str(main_script)] + arguments
            if candidate not in commands:
                commands.append(candidate)
    except OSError:
        pass

    return commands


def _creation_flag_sets():
    """Combinações de flags de criação a tentar, na ordem."""
    if os.name != "nt":
        return [0]

    new_group = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
    detached = getattr(subprocess, "DETACHED_PROCESS", 0)

    sets = []

    # Ideal: fora do job object e com grupo próprio.
    if new_group or breakaway:
        sets.append(new_group | breakaway)

    # Sem fuga do job, mas ainda com grupo próprio.
    if new_group:
        sets.append(new_group)

    # Sem console: imune a fechamento do console do pai.
    if detached:
        sets.append(detached)

    sets.append(0)
    return sets


def _spawn(command, flags, root):
    """Tenta lançar o processo. Devolve (True, "") ou (False, motivo)."""
    kwargs = {
        "cwd": str(root),
        "close_fds": True,
        "env": os.environ.copy(),
    }

    if os.name == "nt":
        kwargs["creationflags"] = flags
    else:
        kwargs["start_new_session"] = True

    try:
        subprocess.Popen(command, **kwargs)
    except (OSError, ValueError) as error:
        return False, f"{type(error).__name__}: {error}"

    return True, ""


def restart_process():
    """Lança uma instância nova do jogo.

    Devolve (True, "") quando o processo novo está no ar, ou (False, motivo).

    NÃO encerra o processo atual. Devolver False NÃO encerra nada: é o que
    mantém o jogo vivo para mostrar o motivo na tela.
    """
    commands = _launch_commands()
    if not commands:
        return False, "não encontrei main.py nem um script válido para relançar"

    root = project_root()
    flags_list = _creation_flag_sets()

    reasons = []

    for command in commands:
        for flags in flags_list:
            ok, reason = _spawn(command, flags, root)
            if ok:
                return True, ""
            script = command[1] if len(command) > 1 else command[0]
            reasons.append(f"{Path(script).name} (flags={flags}): {reason}")

    detail = reasons[0] if reasons else "motivo desconhecido"
    return False, f"falha ao relançar — {detail}"