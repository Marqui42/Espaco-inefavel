"""
utils/live_reload.py
Recarga AO VIVO dos módulos de DADOS, sem reiniciar o aplicativo.

O QUE ELE FAZ, E O QUE DELIBERADAMENTE NÃO FAZ
Recarrega apenas módulos que são PURA TABELA: constantes e funções que devolvem
dados novos a cada chamada. Nesses módulos não existe classe instanciada em
tempo de execução, então recarregar não deixa nenhum objeto órfão.

NA LISTA:
- config/settings.py ....... constantes de aparência, layout, caminhos;
- config/balance.py ........ números de gameplay;
- world/tutorial_scenes.py . retângulos de hitbox, portas e spawn.

NUNCA NA LISTA:
- core/*, entities/*, systems/*, ui/* — todos criam objetos que guardam
  referências entre si. Recarregar um deles troca as classes por versões novas
  enquanto os objetos vivos apontam para as antigas: o isinstance quebra e o
  jogo erra em silêncio. Para mudanças nesses arquivos, SHIFT+F4.

A REGRA DE IMPORT QUE FAZ ISSO FUNCIONAR
`importlib.reload(module)` reaproveita o MESMO objeto de módulo e reescreve o
dicionário dele. Então:

    from config import settings      # guarda o MÓDULO  -> funciona
    settings.TILE_SIZE               # leitura de atributo

    from config.settings import TILE_SIZE   # guarda o VALOR -> NÃO atualiza
    TILE_SIZE

O mesmo vale para funções: `from world.tutorial_scenes import build_scenes`
copia a função antiga. `from world import tutorial_scenes` +
`tutorial_scenes.build_scenes()` busca na hora e pega a versão nova.

LIMITE CONHECIDO: NOMES APAGADOS
O reload reexecuta o módulo sobre o dicionário existente, sem limpá-lo. Se você
RENOMEAR uma constante, o nome antigo continua vivo até o processo reiniciar —
e um acesso a ele devolve o valor velho em vez de dar AttributeError. Para
renomeações, use SHIFT+F4.
"""

import importlib
import sys


# Só acrescente aqui arquivos que sejam pura tabela.
LIVE_MODULES = (
    "config.settings",
    "config.balance",
    "world.tutorial_scenes",
)


def reload_data_modules(modules=None):
    """Recarrega os módulos de dados, na ordem da lista.

    Devolve (recarregados, falhas):
      recarregados = nomes que foram recarregados com sucesso;
      falhas       = lista de (nome, erro) para os que levantaram exceção.

    UM ERRO EM UM MÓDULO NÃO IMPEDE OS OUTROS. Se você deixou um erro de
    sintaxe em balance.py, o settings novo ainda entra e o jogo continua
    utilizável — com o balance anterior e o erro listado na faixa da tela. Sem
    essa tolerância, um typo derrubaria a sessão e você perderia a posição no
    meio da calibragem.
    """
    names = LIVE_MODULES if modules is None else modules

    reloaded = []
    failures = []

    for name in names:
        module = sys.modules.get(name)
        if module is None:
            # Nunca importado nesta execução: não há o que recarregar.
            continue

        try:
            importlib.reload(module)
            reloaded.append(name)
        except Exception as error:      # noqa: BLE001 - queremos QUALQUER erro
            failures.append((name, f"{type(error).__name__}: {error}"))

    return reloaded, failures