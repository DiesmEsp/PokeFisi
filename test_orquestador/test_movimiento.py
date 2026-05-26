"""Test para ejecutar_movimiento."""
import sys
import os

# --- CORRECCIÓN DEFINITIVA DE RUTAS MULTINIVEL ---
backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
src_path = os.path.abspath(os.path.join(backend_path, "src"))

if backend_path not in sys.path:
    sys.path.insert(0, backend_path)
if src_path not in sys.path:
    sys.path.insert(0, src_path)
# -------------------------------------------------

from src.pokemon import Pokemon
from orquestador.ejecutar_movimiento import ejecutar_movimiento

# 1. Crear Pokémon de prueba (incluyendo el current_hp en el constructor)
atacante_obj = Pokemon(
    name="Garchomp", level=50,
    types=["Dragón", "Tierra"],
    stats={"hp": 215, "attack": 150, "defense": 156, "special_attack": 90, "special_defense": 105, "speed": 127},
    abilities=["Velo Arena"],
    current_hp=215
)

defensor_obj = Pokemon(
    name="Infernape", level=50,
    types=["Fuego", "Lucha"],
    stats={"hp": 151, "attack": 111, "defense": 92, "special_attack": 156, "special_defense": 91, "speed": 176},
    abilities=["Mar Llamas"],
    current_hp=151
)

# 2. Empaquetarlos en la estructura de 'Player' que espera el orquestador
player_dict = {
    "name": "Jugador 1",
    "team": [atacante_obj.to_dict()]
}

target_dict = {
    "name": "Jugador 2",
    "team": [defensor_obj.to_dict()]
}

# IMPORTANTE: Este nombre de movimiento debe existir en tu backend/data/moves.json
nombre_movimiento = "Terremoto"

print(f"=== Antes ===")
print(f"  {player_dict['team'][0]['name']} HP: {player_dict['team'][0]['current_hp']}/{player_dict['team'][0]['stats']['hp']}")
print(f"  {target_dict['team'][0]['name']} HP: {target_dict['team'][0]['current_hp']}/{target_dict['team'][0]['stats']['hp']}")

# 3. Ejecutamos la función con la nueva firma
resultado = ejecutar_movimiento(player=player_dict, move=nombre_movimiento, target=target_dict)

print(f"\n=== Resultado ===")
print(f"  Daño: {resultado['daño']}")
print(f"  KO: {resultado['ko']}")
print(f"  Turno interrumpido: {resultado['turno_interrumpido']}")
print(f"  Mensajes:")
for msg in resultado["mensajes"]:
    print(f"    → {msg}")
print(f"\n  {resultado['defensor']['name']} HP después: {resultado['defensor']['current_hp']}")

# Test con atacante debilitado
print("\n=== Test atacante debilitado ===")
atacante_ko_obj = Pokemon(
    name="Pichu", level=5,
    types=["Eléctrico"],
    stats={"hp": 20, "attack": 10, "defense": 10, "special_attack": 10, "special_defense": 10, "speed": 10},
    abilities=["Estática"],
    current_hp=0
)

player_ko_dict = {
    "name": "Jugador KO",
    "team": [atacante_ko_obj.to_dict()]
}

resultado2 = ejecutar_movimiento(player=player_ko_dict, move=nombre_movimiento, target=target_dict)
print(f"  Mensajes: {resultado2['mensajes']}")
print(f"  Turno interrumpido: {resultado2['turno_interrumpido']}")
assert resultado2["turno_interrumpido"] is True

print("\n✅ Todos los tests pasaron.")