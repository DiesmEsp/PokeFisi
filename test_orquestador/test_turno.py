"""Tests para cambio_pokemon y turno."""
import sys
sys.path.insert(0, "backend/src")

from orquestador.selector_pokemones import selector_pokemones
from orquestador.cambio_pokemon import cambio_pokemon
from orquestador.turno import crear_accion, resolver_orden, ACCION_CAMBIO, ACCION_ATAQUE

# ═══ Preparar equipos ═══
equipo1 = selector_pokemones(["Torterra", "Lucario", "Garchomp"])
equipo2 = selector_pokemones(["Infernape", "Empoleon", "Staraptor"])

# ═══ Test cambio_pokemon ═══
print("=== Test cambio_pokemon ===")
print(f"Antes:  [0]={equipo1[0]['name']}  [2]={equipo1[2]['name']}")
cambio_pokemon(equipo1, 2)
print(f"Después: [0]={equipo1[0]['name']}  [2]={equipo1[2]['name']}")
assert equipo1[0]["name"] == "Garchomp", "El swap no funcionó"
assert equipo1[0]["activo"] is True
assert equipo1[2]["name"] == "Torterra"
assert equipo1[2]["activo"] is False
print("✅ Swap correcto\n")

# Test: índice fuera de rango
print("=== Test índice fuera de rango ===")
try:
    cambio_pokemon(equipo1, 10)
except ValueError as e:
    print(f"OK ValueError: {e}")

# Test: cambiar a sí mismo (index 0)
print("\n=== Test cambio a index 0 (no-op) ===")
nombre_antes = equipo1[0]["name"]
cambio_pokemon(equipo1, 0)
assert equipo1[0]["name"] == nombre_antes
print(f"OK: sigue siendo {nombre_antes}\n")

# ═══ Test turno: cambio vs ataque ═══
print("=== Test prioridad: cambio vs ataque ===")
ac_cambio = crear_accion("j1", ACCION_CAMBIO, equipo1, indice_cambio=1)
ac_ataque = crear_accion("j2", ACCION_ATAQUE, equipo2, movimiento_id=5)
primero, segundo = resolver_orden(ac_cambio, ac_ataque)
print(f"Primero: {primero['jugador']} ({primero['tipo']})")
print(f"Segundo: {segundo['jugador']} ({segundo['tipo']})")
assert primero["tipo"] == ACCION_CAMBIO, "El cambio debería ir primero"
print("✅ Cambio tiene prioridad\n")

# ═══ Test turno: ataque vs ataque (speed) ═══
print("=== Test prioridad: ataque vs ataque (speed) ===")
# Garchomp speed=127, Infernape speed=176 → Infernape primero
ac1 = crear_accion("j1", ACCION_ATAQUE, equipo1, movimiento_id=1)
ac2 = crear_accion("j2", ACCION_ATAQUE, equipo2, movimiento_id=2)
speed1 = equipo1[0]["stats"]["speed"]
speed2 = equipo2[0]["stats"]["speed"]
print(f"  {equipo1[0]['name']} speed={speed1}")
print(f"  {equipo2[0]['name']} speed={speed2}")
primero, segundo = resolver_orden(ac1, ac2)
print(f"Primero: {primero['jugador']} ({primero['equipo'][0]['name']})")
assert primero["jugador"] == "j2", "Infernape (speed 176) debería ir primero"
print("✅ Mayor speed ataca primero\n")

# ═══ Test turno: empate speed ═══
print("=== Test prioridad: empate speed (aleatorio) ===")
eq_a = [{"name": "A", "stats": {"speed": 100}, "activo": True}]
eq_b = [{"name": "B", "stats": {"speed": 100}, "activo": True}]
ac_a = crear_accion("jA", ACCION_ATAQUE, eq_a, movimiento_id=1)
ac_b = crear_accion("jB", ACCION_ATAQUE, eq_b, movimiento_id=1)
resultados = set()
for _ in range(50):
    p, _ = resolver_orden(ac_a, ac_b)
    resultados.add(p["jugador"])
print(f"Jugadores que fueron primero en 50 ejecuciones: {resultados}")
assert len(resultados) == 2, "Con empate deberían alternarse aleatoriamente"
print("✅ Empate resuelto de forma aleatoria\n")

print("✅ Todos los tests pasaron.")
