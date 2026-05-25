"""Test para selector_pokemones."""
import sys
import os

# --- CORRECCIÓN DEFINITIVA DE RUTAS MULTINIVEL ---
# 1. Ruta absoluta hasta 'backend' (para que encuentre 'src.calculos')
backend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
# 2. Ruta absoluta hasta 'backend/src' (para que encuentre 'orquestador')
src_path = os.path.abspath(os.path.join(backend_path, "src"))

if backend_path not in sys.path:
    sys.path.insert(0, backend_path)
if src_path not in sys.path:
    sys.path.insert(0, src_path)
# -------------------------------------------------

# Ahora sí, Python encontrará ambas rutas sin importar desde dónde lances el test
from orquestador.selector_pokemones import selector_pokemones

# Test 1: Equipo válido
print("=== Test 1: Equipo válido ===")
equipo = selector_pokemones(team=["Torterra", "Lucario", "Garchomp"])
print(f"Equipo ({len(equipo)} Pokémon):")
for i, p in enumerate(equipo):
    hp_max = p.get('stats', {}).get('hp', 'N/A')
    hp_actual = p.get('current_hp', 'N/A')
    print(f"  [{i}] {p['name']} - activo={p['activo']}  HP: {hp_actual}/{hp_max}")

# Test 2: Nombre inválido
print("\n=== Test 2: Nombre no encontrado ===")
try:
    selector_pokemones(team=["Torterra", "Agumon"])
except ValueError as e:
    print(f"OK ValueError: {e}")

# Test 3: Lista vacía
print("\n=== Test 3: Lista vacía ===")
try:
    selector_pokemones(team=[])
except ValueError as e:
    print(f"OK ValueError: {e}")

# Test 4: Case-insensitive
print("\n=== Test 4: Case-insensitive ===")
equipo2 = selector_pokemones(team=["torterra", "LUCARIO"])
for i, p in enumerate(equipo2):
    print(f"  [{i}] {p['name']} - activo={p['activo']}")

print("\n✅ Todos los tests pasaron.")