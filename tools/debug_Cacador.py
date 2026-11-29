"""
tools/debug_cacador.py
Diagnóstico do Caçador (T8): lista todas as tabelas de inimigos do balance.py,
mostra as flags de comportamento e simula 2 segundos de perseguição.

Uso: python tools/debug_cacador.py
"""

from entities.enemy_types import _enemy_tables, create_enemy


def _print_tables():
    """Lista as chaves de todas as tabelas de inimigos do balance.py."""
    tables = _enemy_tables()
    if not tables:
        print("NENHUMA tabela de inimigos encontrada no balance.py.")
        return

    for name, table in tables:
        print(f"\n{name} ({len(table)} chaves):")
        for key in table:
            print("  -", key)


def _simulate(enemy, player_active):
    """Simula 2 s de update e mostra as distâncias ao jogador e à esfera."""
    sphere_pos = (640, 360)
    player_pos = (100, 500)
    dt = 1.0 / 60.0
    enemy.spawn_timer = 0.0

    print(f"\n--- player_active={player_active} ---")
    for step in range(120):
        enemy.update(
            dt,
            sphere_pos,
            player_pos,
            others=(),
            towers=(),
            player_active=player_active,
        )
        if step % 30 == 0:
            print(
                f"t={step * dt:.1f}s  pos=({enemy.position[0]:.1f}, "
                f"{enemy.position[1]:.1f})  "
                f"d_player={enemy._distance_to(player_pos):.1f}  "
                f"d_sphere={enemy._distance_to(sphere_pos):.1f}"
            )


def main():
    _print_tables()

    print("\n=== Caçador ===")
    try:
        enemy = create_enemy("cacador", (100, 100))
    except Exception as error:
        print("ERRO ao criar o Caçador:", error)
        return

    print("kind:", enemy.kind)
    print("hunts_player:", enemy.hunts_player)
    print("ranged:", enemy.ranged)
    print("stop_distance:", enemy.stop_distance)
    print("speed:", enemy.speed)
    print("stats:", enemy.stats)

    _simulate(enemy, player_active=True)

    enemy = create_enemy("cacador", (100, 100))
    _simulate(enemy, player_active=False)


if __name__ == "__main__":
    main()