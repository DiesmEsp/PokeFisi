"""Test para ejecutar_movimiento."""
import sys
sys.path.insert(0, "backend")

from src.pokemon import Pokemon
from src.movimiento import Movimiento
from src.orquestador.ejecutar_movimiento import ejecutar_movimiento

# Crear Pokémon de prueba
atacante = Pokemon(
    name="Garchomp", level=50,
    types=["Dragón", "Tierra"],
    stats={"hp": 215, "attack": 150, "defense": 156, "special_attack": 90, "special_defense": 105, "speed": 127},
    abilities=["Velo Arena"],
)

defensor = Pokemon(
    name="Infernape", level=50,
    types=["Fuego", "Lucha"],
    stats={"hp": 151, "attack": 111, "defense": 92, "special_attack": 156, "special_defense": 91, "speed": 176},
    abilities=["Mar Llamas"],
)

# Movimiento de prueba (Terremoto-like)
mov = Movimiento(id=9, nombre="Terremoto", tipo="Tierra", potencia=100, precision=100, categoria="fisico")

print(f"=== Antes ===")
print(f"  {atacante.name} HP: {atacante.current_hp}/{atacante.stats['hp']}")
print(f"  {defensor.name} HP: {defensor.current_hp}/{defensor.stats['hp']}")

resultado = ejecutar_movimiento(atacante, mov, defensor)

print(f"\n=== Resultado ===")
print(f"  Daño: {resultado['daño']}")
print(f"  KO: {resultado['ko']}")
print(f"  Turno interrumpido: {resultado['turno_interrumpido']}")
print(f"  Mensajes:")
for msg in resultado["mensajes"]:
    print(f"    → {msg}")
print(f"\n  {defensor.name} HP después: {defensor.current_hp}")

# Test con atacante debilitado
print("\n=== Test atacante debilitado ===")
atacante_ko = Pokemon(
    name="Pichu", level=5,
    types=["Eléctrico"],
    stats={"hp": 20, "attack": 10, "defense": 10, "special_attack": 10, "special_defense": 10, "speed": 10},
    abilities=["Estática"],
)
atacante_ko.current_hp = 0

resultado2 = ejecutar_movimiento(atacante_ko, mov, defensor)
print(f"  Mensajes: {resultado2['mensajes']}")
print(f"  Turno interrumpido: {resultado2['turno_interrumpido']}")
assert resultado2["turno_interrumpido"] is True

print("\n✅ Todos los tests pasaron.")
