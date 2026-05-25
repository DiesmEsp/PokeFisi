"""Tests para cambio_pokemon y turno."""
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

from orquestador.selector_pokemones import selector_pokemones
from orquestador.cambio_pokemon import cambio_pokemon
from orquestador.turno import crear_accion, resolver_orden, ACCION_CAMBIO, ACCION_ATAQUE

# ═══ Preparar equipos (usando el parámetro 'team=') ═══
equipo1 = selector_pokemones(team=["Torterra", "Lucario", "Garchomp"])
equipo2 = selector_pokemones(team=["Infernape", "Empoleon", "Staraptor"])

# Empaquetamos en diccionarios de jugador (como los espera el nuevo orquestador)
player1 = {"name": "j1", "team": equipo1}
player2 = {"name": "j2", "team": equipo2}

# ═══ Test cambio_pokemon ═══
print("=== Test cambio_pokemon ===")
print(f"Antes:  [0]={player1['team'][0]['name']}  [2]={player1['team'][2]['name']}")

# Nuevo formato: le pasamos el player_dict y el string del nombre, no el índice
nuevo_equipo = cambio_pokemon(player=player1, to_pokemon="Garchomp")
player1["team"] = nuevo_equipo

print(f"Después: [0]={player1['team'][0]['name']}  [2]={player1['team'][2]['name']}")
assert player1["team"][0]["name"] == "Garchomp", "El swap no funcionó"
assert player1["team"][0]["activo"] is True
assert player1["team"][2]["name"] == "Torterra"
assert player1["team"][2]["activo"] is False
print("✅ Swap correcto\n")

# Test: Nombre que no existe
print("=== Test nombre no encontrado ===")
try:
    cambio_pokemon(player=player1, to_pokemon="Agumon")
except ValueError as e:
    print(f"OK ValueError: {e}")

# Test: cambiar a sí mismo (index 0)
print("\n=== Test cambio a Pokémon activo (no-op) ===")
nombre_antes = player1["team"][0]["name"]
cambio_pokemon(player=player1, to_pokemon=nombre_antes)
assert player1["team"][0]["name"] == nombre_antes
print(f"OK: sigue siendo {nombre_antes}\n")

# ═══ Test turno: cambio vs ataque ═══
print("=== Test prioridad: cambio vs ataque ===")
# Nuevo formato de crear_accion
ac_cambio = crear_accion(player_dict=player1, tipo=ACCION_CAMBIO, valor_accion="Lucario")
ac_ataque = crear_accion(player_dict=player2, tipo=ACCION_ATAQUE, valor_accion="Terremoto", target_dict=player1)

primero, segundo = resolver_orden(ac_cambio, ac_ataque)
print(f"Primero: {primero['player']['name']} ({primero['tipo']})")
print(f"Segundo: {segundo['player']['name']} ({segundo['tipo']})")
assert primero["tipo"] == ACCION_CAMBIO, "El cambio debería ir primero"
print("✅ Cambio tiene prioridad\n")

# ═══ Test turno: ataque vs ataque (speed) ═══
print("=== Test prioridad: ataque vs ataque (speed) ===")
# Garchomp speed=127, Infernape speed=176 → Infernape primero
ac1 = crear_accion(player_dict=player1, tipo=ACCION_ATAQUE, valor_accion="Terremoto", target_dict=player2)
ac2 = crear_accion(player_dict=player2, tipo=ACCION_ATAQUE, valor_accion="Lanzallamas", target_dict=player1)

speed1 = player1["team"][0]["stats"]["speed"]
speed2 = player2["team"][0]["stats"]["speed"]
print(f"  {player1['team'][0]['name']} speed={speed1}")
print(f"  {player2['team'][0]['name']} speed={speed2}")

primero, segundo = resolver_orden(ac1, ac2)
print(f"Primero: {primero['player']['name']} ({primero['player']['team'][0]['name']})")
assert primero["player"]["name"] == "j2", "Infernape (speed 176) debería ir primero"
print("✅ Mayor speed ataca primero\n")

# ═══ Test turno: empate speed ═══
print("=== Test prioridad: empate speed (aleatorio) ===")
player_a = {"name": "jA", "team": [{"name": "A", "stats": {"speed": 100}, "activo": True}]}
player_b = {"name": "jB", "team": [{"name": "B", "stats": {"speed": 100}, "activo": True}]}

ac_a = crear_accion(player_dict=player_a, tipo=ACCION_ATAQUE, valor_accion="Placaje", target_dict=player_b)
ac_b = crear_accion(player_dict=player_b, tipo=ACCION_ATAQUE, valor_accion="Placaje", target_dict=player_a)

resultados = set()
for _ in range(50):
    p, _ = resolver_orden(ac_a, ac_b)
    resultados.add(p["player"]["name"])
    
print(f"Jugadores que fueron primero en 50 ejecuciones: {resultados}")
assert len(resultados) == 2, "Con empate deberían alternarse aleatoriamente"
print("✅ Empate resuelto de forma aleatoria\n")

print("✅ Todos los tests pasaron.")