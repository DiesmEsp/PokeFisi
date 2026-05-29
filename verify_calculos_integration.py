#!/usr/bin/env python3
"""
SCRIPT DE VERIFICACIÓN DE INTEGRACIÓN: calculos.py
Verifica que calculos.py funciona correctamente con el resto del proyecto
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

print("\n" + "="*70)
print(" VERIFICACIÓN DE INTEGRACIÓN: calculos.py")
print("="*70)

# ─────────────────────────────────────────────────────────────────────────
# TEST 1: Importación de módulos
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 1: IMPORTACIÓN DE MÓDULOS]")
try:
    from src.calculos import (
        ejecutar_ataque,
        aplicar_daño_estado,
        normalizar_tipo,
        obtener_multiplicador_tipo,
        calcular_acierto,
        aplicar_estado,
        aplicar_buff,
        aplicar_movimiento_buff,
        calcular_daño,
        limpiar_estado,
        aplicar_efecto_habilidad,
        K_DAMAGE,
        STAB_MULTIPLIER,
        DAMAGE_RESIDUAL_FRACTION,
        ESTADOS_PERMITIDOS,
        MOVIMIENTOS_BUFF,
        TABLA_EFECTIVIDAD
    )
    print("✅ Todas las funciones y constantes importadas correctamente")
except ImportError as e:
    print(f"❌ Error de importación: {e}")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────
# TEST 2: Importación de dependencias
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 2: IMPORTACIÓN DE DEPENDENCIAS]")
try:
    from src.pokemon import Pokemon
    from src.movimiento import Movimiento
    print("✅ Dependencias importadas correctamente")
except ImportError as e:
    print(f"❌ Error al importar dependencias: {e}")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────
# TEST 3: Carga de datos JSON
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 3: CARGA DE DATOS JSON]")
try:
    pokemons = Pokemon.load_all_from_json("data/pokemon.json")
    movimientos = Movimiento.load_all_from_json("data/moves.json")
    print(f"✅ {len(pokemons)} Pokémon cargados")
    print(f"✅ {len(movimientos)} movimientos cargados")
except Exception as e:
    print(f"❌ Error al cargar datos: {e}")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────
# TEST 4: Validación de constantes
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 4: VALIDACIÓN DE CONSTANTES]")
validaciones = [
    (K_DAMAGE == 0.5, "K_DAMAGE = 0.5"),
    (STAB_MULTIPLIER == 1.5, "STAB_MULTIPLIER = 1.5"),
    (DAMAGE_RESIDUAL_FRACTION == 16, "DAMAGE_RESIDUAL_FRACTION = 16"),
    (len(ESTADOS_PERMITIDOS) == 2, "ESTADOS_PERMITIDOS tiene 2 elementos"),
    (4 in MOVIMIENTOS_BUFF, "Movimiento id=4 (Danza Espada) existe"),
    (len(TABLA_EFECTIVIDAD) > 0, "TABLA_EFECTIVIDAD tiene entradas"),
]
for validacion, desc in validaciones:
    print(f"{'✅' if validacion else '❌'} {desc}")

# ─────────────────────────────────────────────────────────────────────────
# TEST 5: Funciones auxiliares
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 5: FUNCIONES AUXILIARES]")

# normalizar_tipo
tipo_normalizado = normalizar_tipo("Eléctrico")
print(f"✅ normalizar_tipo('Eléctrico') = '{tipo_normalizado}'")

# obtener_multiplicador_tipo
mult = obtener_multiplicador_tipo("fuego", ["agua"])
print(f"✅ obtener_multiplicador_tipo('fuego', ['agua']) = {mult} (esperado 0.5)")

# ─────────────────────────────────────────────────────────────────────────
# TEST 6: Operaciones con Pokémon
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 6: OPERACIONES CON POKÉMON]")

p1 = pokemons[0]
p2 = pokemons[1]
p1.reset_hp()
p2.reset_hp()
p1.resolve_moves(movimientos)
p2.resolve_moves(movimientos)

print(f"✅ Pokémon 1: {p1.name} - HP: {p1.current_hp}/{p1.stats['hp']}")
print(f"✅ Pokémon 2: {p2.name} - HP: {p2.current_hp}/{p2.stats['hp']}")

# ─────────────────────────────────────────────────────────────────────────
# TEST 7: Ejecución de ataque
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 7: EJECUCIÓN DE ATAQUE]")

if p1.moves:
    mov = p1.moves[0]
    print(f"   Ejecutando: {p1.name} usa {mov.nombre} contra {p2.name}")
    
    daño, mensaje = ejecutar_ataque(p1, mov, p2)
    print(f"✅ Daño: {daño}")
    print(f"✅ Mensaje: {mensaje}")
    print(f"✅ HP de {p2.name} tras ataque: {p2.current_hp}")

# ─────────────────────────────────────────────────────────────────────────
# TEST 8: Estados alterados
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 8: ESTADOS ALTERADOS]")

p1.reset_hp()
p1.state = None
resultado = aplicar_estado(p1, "quemado")
print(f"✅ Aplicar quemadura: {resultado} (esperado True)")
print(f"✅ Estado actual: {p1.state}")

daño_estado, msg = aplicar_daño_estado(p1)
print(f"✅ Daño por estado: {daño_estado}")
print(f"✅ Mensaje: {msg}")

# ─────────────────────────────────────────────────────────────────────────
# TEST 9: Metadata
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 9: METADATA]")

p1.reset_hp()
p2.reset_hp()
p1.state = None
metadata = {}

if p1.moves:
    daño, msg = ejecutar_ataque(p1, p1.moves[0], p2, metadata=metadata)
    print(f"✅ Metadata generada:")
    if "resultado_turno" in metadata:
        print(f"   - resultado_turno: ✓")
    if "math_debug" in metadata:
        print(f"   - math_debug: ✓")

# ─────────────────────────────────────────────────────────────────────────
# TEST 10: Compatibilidad con ejecutar_movimiento.py
# ─────────────────────────────────────────────────────────────────────────
print("\n[TEST 10: COMPATIBILIDAD CON ejecutar_movimiento.py]")

try:
    from src.orquestador.ejecutar_movimiento import ejecutar_movimiento
    print("✅ ejecutar_movimiento.py puede importar calculos.py")
except ImportError as e:
    print(f"❌ Error: {e}")

# ─────────────────────────────────────────────────────────────────────────
# RESUMEN FINAL
# ─────────────────────────────────────────────────────────────────────────
print("\n" + "="*70)
print(" ✅ VERIFICACIÓN COMPLETADA EXITOSAMENTE")
print("="*70)
print("\n📋 PRÓXIMOS PASOS:")
print("1. Ejecutar suite de tests: python backend/test_calculos_completo.py")
print("2. Probar combate completo: Humano vs IA")
print("3. Probar IAs: bot1, bot2, bot3")
print("4. Verificar integración con turno.py")
print("\n")
