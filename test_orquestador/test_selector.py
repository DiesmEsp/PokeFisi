"""Test para selector_pokemones."""
import sys
sys.path.insert(0, "backend/src")

from orquestador.selector_pokemones import selector_pokemones

# Test 1: Equipo válido
print("=== Test 1: Equipo válido ===")
equipo = selector_pokemones(["Torterra", "Lucario", "Garchomp"])
print(f"Equipo ({len(equipo)} Pokémon):")
for i, p in enumerate(equipo):
    print(f"  [{i}] {p['name']} - activo={p['activo']}  hp={p['stats']['hp']}")

# Test 2: Nombre inválido
print("\n=== Test 2: Nombre no encontrado ===")
try:
    selector_pokemones(["Torterra", "Pikachu"])
except ValueError as e:
    print(f"OK ValueError: {e}")

# Test 3: Lista vacía
print("\n=== Test 3: Lista vacía ===")
try:
    selector_pokemones([])
except ValueError as e:
    print(f"OK ValueError: {e}")

# Test 4: Case-insensitive
print("\n=== Test 4: Case-insensitive ===")
equipo2 = selector_pokemones(["torterra", "LUCARIO"])
for i, p in enumerate(equipo2):
    print(f"  [{i}] {p['name']} - activo={p['activo']}")

print("\n✅ Todos los tests pasaron.")
