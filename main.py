"""
Ponto de entrada do ESPAÇO INEFÁVEL: delega o loop principal ao core/game.py.
Toda a lógica de estados (ESC, pausa, caixa de confirmação, fechamento) fica
no StateManager e no Game — não aqui.
"""

from core.game import Game


def main() -> None:
    game = Game()
    game.run()


if __name__ == "__main__":
    main()


