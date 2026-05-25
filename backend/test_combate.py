# test_calculos.py - Script de prueba para el módulo de cálculos
import sys
from pathlib import Path

# Agrega la raíz del proyecto al path (por si acaso)
sys.path.insert(0, str(Path(__file__).parent))

from src.pokemon import Pokemon
from src.movimiento import Movimiento
from backend.src.calculos import ejecutar_ataque, aplicar_daño_estado

def main():
    print("Cargando datos...")
    pokemons = Pokemon.load_all_from_json("data/pokemon.json")
    movimientos = Movimiento.load_all_from_json("data/moves.json")
    print(f"Se cargaron {len(pokemons)} Pokémon y {len(movimientos)} movimientos.\n")

    # Asignar movimientos a dos Pokémon
    p1 = pokemons[0]  # Torterra
    p2 = pokemons[1]  # Infernape
    p1.resolve_moves(movimientos)
    p2.resolve_moves(movimientos)

    print("=== ESTADO INICIAL ===")
    print(f"{p1} - HP: {p1.current_hp}/{p1.stats['hp']}")
    print(f"{p2} - HP: {p2.current_hp}/{p2.stats['hp']}")
    print(f"Movimientos de {p1.name}: {[m.nombre for m in p1.moves]}")
    print(f"Movimientos de {p2.name}: {[m.nombre for m in p2.moves]}\n")

    # ---- PRUEBA 1: Tóxico (movimiento de estado) ----
    mov = p1.moves[0]  # Generalmente es Tóxico (id 1)
    print(f"--- {p1.name} ataca con {mov.nombre} ---")
    dano, msg = ejecutar_ataque(p1, mov, p2)
    print(msg)
    print(f"{p2.name} HP restante: {p2.current_hp}/{p2.stats['hp']}\n")

    # Aplicar daño por estado al final del turno
    dano_estado, msg_estado = aplicar_daño_estado(p2)
    if dano_estado > 0:
        print(msg_estado)
        print(f"{p2.name} HP tras estado: {p2.current_hp}/{p2.stats['hp']}\n")

    # ---- PRUEBA 2: Ataque normal de Infernape ----
    mov2 = p2.moves[0]  # Primer movimiento de Infernape (ej. Danza Espada, que no hace daño)
    print(f"--- {p2.name} ataca con {mov2.nombre} ---")
    dano2, msg2 = ejecutar_ataque(p2, mov2, p1)
    print(msg2)
    print(f"{p1.name} HP restante: {p1.current_hp}/{p1.stats['hp']}\n")

    # Daño por estado a Torterra (si tuviera, pero no tiene)
    dano_estado2, msg_estado2 = aplicar_daño_estado(p1)
    if dano_estado2 > 0:
        print(msg_estado2)
        print(f"{p1.name} HP tras estado: {p1.current_hp}")

    # ---- PRUEBA 3: INMUNIDAD (Eléctrico vs Tierra) ----
    print("\n=== PRUEBA DE INMUNIDAD ===")
    p_electrico = pokemons[4]   # Luxray (Eléctrico)
    # Buscar a Hippowdon por nombre (más seguro que índice fijo)
    p_tierra = next((p for p in pokemons if p.name == "Hippowdon"), None)
    if p_tierra is None:
        print("⚠️ No se encontró a Hippowdon. Prueba de inmunidad omitida.")
    else:
        # Buscar movimiento Rayo (id 8)
        mov_rayo = next((m for m in movimientos if m.id == 8), None)
        if mov_rayo is None:
            print("⚠️ No se encontró el movimiento Rayo (id 8). Prueba omitida.")
        else:
            p_electrico.moves = [mov_rayo]
            p_electrico.reset_hp()
            p_tierra.reset_hp()

            print(f"{p_electrico.name} (tipo {p_electrico.types}) ataca con {mov_rayo.nombre} a {p_tierra.name} (tipo {p_tierra.types})")
            dano_inm, msg_inm = ejecutar_ataque(p_electrico, mov_rayo, p_tierra)
            print(msg_inm)
            print(f"Daño causado: {dano_inm}, HP restante de {p_tierra.name}: {p_tierra.current_hp}/{p_tierra.stats['hp']}")
if __name__ == "__main__":
    main()