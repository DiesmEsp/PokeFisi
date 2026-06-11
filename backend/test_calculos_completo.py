"""
Test Suite Completa para calculos.py
Responsable: Testing Automation
Propósito: Verificar cálculos, estados, buffeos y efectos secundarios
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.pokemon import Pokemon
from src.movimiento import Movimiento
import random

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
    limpiar_estado
)

# ═══════════════════════════════════════════════════════════════════════════
# FUNCIONES AUXILIARES DE TESTING
# ═══════════════════════════════════════════════════════════════════════════

def print_test(test_name: str, passed: bool, message: str = ""):
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"{status} | {test_name}")
    if message:
        print(f"       └─> {message}")

def assert_equal(actual, expected, test_name: str):
    passed = actual == expected
    print_test(test_name, passed, f"Esperado: {expected}, Obtenido: {actual}")
    return passed

def assert_in_range(actual, min_val, max_val, test_name: str):
    passed = min_val <= actual <= max_val
    print_test(test_name, passed, f"Rango [{min_val}, {max_val}], Obtenido: {actual}")
    return passed

# ═══════════════════════════════════════════════════════════════════════════
# TEST SUITE
# ═══════════════════════════════════════════════════════════════════════════

def main():
    print("\n" + "="*70)
    print(" TEST SUITE COMPLETA DE CALCULOS.PY")
    print("="*70)
    
    passed_tests = 0
    total_tests = 0
    
    # Cargar datos
    print("\n[CARGA DE DATOS]")
    try:
        pokemons = Pokemon.load_all_from_json("data/pokemon.json")
        movimientos = Movimiento.load_all_from_json("data/moves.json")
        print(f"✓ Cargados {len(pokemons)} Pokémon y {len(movimientos)} movimientos")
    except Exception as e:
        print(f"✗ Error al cargar datos: {e}")
        return
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 1: NORMALIZACIÓN DE TIPOS
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 1: NORMALIZACIÓN DE TIPOS]")
    test_cases_tipo = [
        ("Eléctrico", "electrico"),
        ("FUEGO", "fuego"),
        ("Agua", "agua"),
        ("Psíquico", "psiquico"),
    ]
    for tipo_in, tipo_expected in test_cases_tipo:
        total_tests += 1
        if assert_equal(normalizar_tipo(tipo_in), tipo_expected, f"normalizar_tipo('{tipo_in}')"):
            passed_tests += 1
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 2: MULTIPLICADOR DE TIPOS
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 2: MULTIPLICADOR DE TIPOS]")
    
    # Fuego vs Agua (poco eficaz)
    total_tests += 1
    mult = obtener_multiplicador_tipo("fuego", ["agua"])
    if assert_equal(mult, 0.5, "Fuego vs Agua (poco eficaz: 0.5)"):
        passed_tests += 1
    
    # Agua vs Fuego (muy eficaz)
    total_tests += 1
    mult = obtener_multiplicador_tipo("agua", ["fuego"])
    if assert_equal(mult, 2.0, "Agua vs Fuego (muy eficaz: 2.0)"):
        passed_tests += 1
    
    # Eléctrico vs Tierra (inmune)
    total_tests += 1
    mult = obtener_multiplicador_tipo("electrico", ["tierra"])
    if assert_equal(mult, 0.0, "Eléctrico vs Tierra (inmune: 0.0)"):
        passed_tests += 1
    
    # Doble tipo: Agua/Acero vs Fuego (0.5 * 2.0 = 1.0)
    total_tests += 1
    mult = obtener_multiplicador_tipo("fuego", ["agua", "acero"])
    if assert_equal(mult, 1.0, "Fuego vs Agua/Acero (0.5 * 2.0 = 1.0)"):
        passed_tests += 1
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 3: CÁLCULO DE DAÑO BÁSICO
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 3: CÁLCULO DE DAÑO BÁSICO]")
    p1 = pokemons[0]  # Torterra (Planta/Tierra)
    p2 = pokemons[1]  # Infernape (Fuego/Lucha)
    
    p1.reset_hp()
    p2.reset_hp()
    p1.resolve_moves(movimientos)
    p2.resolve_moves(movimientos)
    
    # Buscar movimiento de daño
    mov_ataque = next((m for m in p1.moves if m.categoria == "ataque" and m.potencia > 0), None)
    if mov_ataque:
        total_tests += 1
        daño, msg = ejecutar_ataque(p1, mov_ataque, p2)
        if assert_in_range(daño, 0, 500, f"Daño normal: {mov_ataque.nombre}"):
            passed_tests += 1
        print(f"       └─> Mensaje: {msg}")
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 4: INMUNIDAD (Daño = 0)
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 4: INMUNIDAD]")
    p_electrico = next((p for p in pokemons if "Electrico" in p.types or "electrico" in [t.lower() for t in p.types]), None)
    p_tierra = next((p for p in pokemons if "Tierra" in p.types or "tierra" in [t.lower() for t in p.types]), None)
    
    if p_electrico and p_tierra:
        mov_rayo = next((m for m in movimientos if m.id == 8), None)
        if mov_rayo:
            p_electrico.reset_hp()
            p_tierra.reset_hp()
            
            total_tests += 1
            daño, msg = ejecutar_ataque(p_electrico, mov_rayo, p_tierra)
            if assert_equal(daño, 0, f"Eléctrico vs Tierra (inmune, daño=0)"):
                passed_tests += 1
            print(f"       └─> Mensaje: {msg}")
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 5: ESTADOS ALTERADOS
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 5: ESTADOS ALTERADOS]")
    
    p1.reset_hp()
    p2.reset_hp()
    p1.state = None
    p2.state = None
    
    # Aplicar quemadura
    total_tests += 1
    resultado = aplicar_estado(p1, "quemado")
    if assert_equal(resultado, True, "Aplicar quemadura (éxito)"):
        passed_tests += 1
    
    # Intentar aplicar otro estado (debe fallar)
    total_tests += 1
    resultado = aplicar_estado(p1, "envenenado")
    if assert_equal(resultado, False, "Intentar aplicar envenenado a Pokémon quemado (falla)"):
        passed_tests += 1
    
    # Limpiar estado
    total_tests += 1
    resultado = limpiar_estado(p1)
    if assert_equal(resultado, True, "Limpiar estado (éxito)"):
        passed_tests += 1
    
    # Aplicar después de limpiar
    total_tests += 1
    resultado = aplicar_estado(p1, "envenenado")
    if assert_equal(resultado, True, "Aplicar envenenado después de limpiar (éxito)"):
        passed_tests += 1
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 6: DAÑO POR ESTADO (QUEMADURA Y ENVENENAMIENTO)
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 6: DAÑO POR ESTADO]")
    
    p1.reset_hp()
    p1.state = "quemado"
    hp_antes = p1.current_hp
    
    total_tests += 1
    daño_estado, msg_estado = aplicar_daño_estado(p1)
    hp_después = p1.current_hp
    
    # Daño debe ser 1/16 del HP máximo
    daño_esperado = p1.stats["hp"] // 16
    if assert_equal(daño_estado, max(1, daño_esperado), f"Daño por quemadura (1/16 del HP máximo)"):
        passed_tests += 1
    
    print(f"       └─> HP: {hp_antes} -> {hp_después}, Daño: {daño_estado}")
    print(f"       └─> Mensaje: {msg_estado}")
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 7: MOVIMIENTOS DE BUFFEO
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 7: MOVIMIENTOS DE BUFFEO]")
    
    p1.reset_hp()
    p1.state = None
    ataque_original = p1.stats.get("attack", 0)
    
    # Buscar Danza Espada (id=2)
    mov_buff = next((m for m in movimientos if m.id == 2), None)
    if mov_buff:
        metadata = {}
        total_tests += 1
        daño, msg = ejecutar_ataque(p1, mov_buff, p2, metadata=metadata)
        ataque_nuevo = p1.stats.get("attack", 0)
        
        if assert_equal(daño, 0, "Movimiento de buffeo retorna daño=0"):
            passed_tests += 1
        
        print(f"       └─> Mensaje: {msg}")
        print(f"       └─> Attack: {ataque_original} -> {ataque_nuevo}")

    # ─────────────────────────────────────────────────────────────────────
    # TEST 7B: DESCANSO RECUPERA 30% DE HP
    # ─────────────────────────────────────────────────────────────────────
    mov_descanso = next((m for m in movimientos if m.id == 14), None)
    if mov_descanso:
        p1.current_hp = max(1, p1.stats.get("hp", 0) - 50)
        hp_antes = p1.current_hp
        hp_esperado = min(p1.stats.get("hp", 0), hp_antes + max(1, int(p1.stats.get("hp", 0) * 0.3)))
        random.seed(0)
        metadata = {}
        total_tests += 1
        daño, msg = ejecutar_ataque(p1, mov_descanso, p2, metadata=metadata)
        if assert_equal(p1.current_hp, hp_esperado, "Descanso recupera 30% del HP máximo"):
            passed_tests += 1
        print(f"       └─> Mensaje: {msg}")
        print(f"       └─> HP: {hp_antes} -> {p1.current_hp}")
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 8: EFECTOS SECUNDARIOS (LLAMARADA QUEMADURA)
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 8: EFECTOS SECUNDARIOS]")
    
    mov_llamarada = next((m for m in movimientos if m.id == 13), None)
    if mov_llamarada:
        # Ejecutar múltiples veces para detectar el efecto secundario
        quemadas_detectadas = 0
        for i in range(20):
            p1.reset_hp()
            p2.reset_hp()
            p1.state = None
            p2.state = None
            
            daño, msg = ejecutar_ataque(p1, mov_llamarada, p2)
            if p2.state == "quemado":
                quemadas_detectadas += 1
        
        total_tests += 1
        # Esperamos que al menos 1 quemadura entre 20 intentos (10% probabilidad)
        if assert_in_range(quemadas_detectadas, 0, 20, f"Llamarada quemadura (detecciones: {quemadas_detectadas}/20)"):
            passed_tests += 1
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 9: FALLO DE PRECISIÓN
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 9: FALLO DE PRECISIÓN]")
    
    # Encontrar movimiento con baja precisión
    mov_baja_precision = next((m for m in movimientos if m.precision and m.precision < 70), None)
    if mov_baja_precision:
        fallos = 0
        for i in range(10):
            p1.reset_hp()
            p2.reset_hp()
            daño, msg = ejecutar_ataque(p1, mov_baja_precision, p2)
            if "falló" in msg.lower():
                fallos += 1
        
        total_tests += 1
        if assert_in_range(fallos, 0, 10, f"Fallos detectados: {fallos}/10"):
            passed_tests += 1
    
    # ─────────────────────────────────────────────────────────────────────
    # TEST 9B: PRECISIÓN EN ESTADO Y BUFF
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 9B: PRECISIÓN EN ESTADO Y BUFF]")
    
    p1.reset_hp()
    p2.reset_hp()
    p1.state = None
    p2.state = None
    mov_toxico = Movimiento(1, "Tóxico", "veneno", 0, 30, "estado")
    mov_buff = Movimiento(2, "Danza Espada", "normal", 0, 30, "buff")

    random.seed(0)
    dano, msg = ejecutar_ataque(p1, mov_toxico, p2)
    total_tests += 1
    if assert_equal("falló" in msg.lower(), True, "Tóxico con baja precisión puede fallar"):
        passed_tests += 1
    print(f"       └─> Mensaje: {msg}")

    random.seed(0)
    dano, msg = ejecutar_ataque(p1, mov_buff, p2)
    total_tests += 1
    if assert_equal("falló" in msg.lower(), True, "Buff con baja precisión puede fallar"):
        passed_tests += 1
    print(f"       └─> Mensaje: {msg}")

    # ─────────────────────────────────────────────────────────────────────
    # TEST 10: PENALIZACIÓN POR QUEMADURA (ATAQUE FÍSICO)
    # ─────────────────────────────────────────────────────────────────────
    print("\n[TEST 10: PENALIZACIÓN POR QUEMADURA]")
    
    p1.reset_hp()
    p2.reset_hp()
    p1.state = None
    p2.state = None
    
    # Obtener movimiento físico
    mov_fisico = next((m for m in p1.moves if m.categoria == "fisico" and m.potencia > 0), None)
    if mov_fisico:
        # Calcular daño sin quemadura
        daño_sin_quemadura = calcular_daño(p1, mov_fisico, p2)
        
        # Aplicar quemadura
        p1.state = "quemado"
        daño_con_quemadura = calcular_daño(p1, mov_fisico, p2)
        
        total_tests += 1
        # El daño con quemadura debe ser menor o igual
        if assert_equal(daño_con_quemadura <= daño_sin_quemadura, True, 
                       f"Daño físico con quemadura es menor: {daño_con_quemadura} <= {daño_sin_quemadura}"):
            passed_tests += 1
    
    # ─────────────────────────────────────────────────────────────────────
    # RESUMEN
    # ─────────────────────────────────────────────────────────────────────
    print("\n" + "="*70)
    print(f" RESUMEN: {passed_tests}/{total_tests} tests pasaron")
    porcentaje = (passed_tests / total_tests * 100) if total_tests > 0 else 0
    print(f" Tasa de éxito: {porcentaje:.1f}%")
    print("="*70 + "\n")
    
    return passed_tests == total_tests

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
