# src/calculos.py - Motor de cálculo de daño y estados para combates Pokémon.
# 
# === Fórmula de daño personalizada (NO es la fórmula oficial de Pokémon) ===
# Daño = (Atk / Def) * BasePower - Speed_Def * K
# donde K = 0.5 por defecto.
# 
# Esta fórmula es más simple que la oficial y fue diseñada específicamente
# para este proyecto. No incluye niveles, IVs, EVs ni otros factores
# complejos.
#
# El orquestador (tus compañeros) puede modificar esta fórmula si lo necesita,
# pero debe mantener la misma firma de funciones para no romper los módulos
# que dependen de ella (ejecutar_movimiento, principalmente).

import random
import unicodedata
from typing import Tuple, List
from .pokemon import Pokemon
from .movimiento import Movimiento

# ============================================================
# FUNCIÓN PARA NORMALIZAR TIPOS (quitar acentos y minúsculas)
# ============================================================
def normalizar_tipo(tipo: str) -> str:
    """Convierte un tipo a minúsculas y elimina acentos."""
    tipo = tipo.lower()
    # Eliminar acentos usando unicodedata
    tipo = ''.join(c for c in unicodedata.normalize('NFD', tipo) if unicodedata.category(c) != 'Mn')
    return tipo

# ============================================================
# 1. TABLA DE EFECTIVIDAD DE TIPOS (claves sin acentos y en minúsculas)
# ============================================================
TABLA_EFECTIVIDAD = {
    "normal":   {"roca": 0.5, "acero": 0.5, "fantasma": 0.0},
    "fuego":    {"fuego": 0.5, "agua": 0.5, "planta": 2.0, "hielo": 2.0, "bicho": 2.0, "roca": 0.5, "dragon": 0.5, "acero": 2.0},
    "agua":     {"fuego": 2.0, "agua": 0.5, "planta": 0.5, "tierra": 2.0, "roca": 2.0, "dragon": 0.5},
    "planta":   {"fuego": 0.5, "agua": 2.0, "planta": 0.5, "veneno": 0.5, "tierra": 2.0, "volador": 0.5, "bicho": 0.5, "roca": 2.0, "dragon": 0.5, "acero": 0.5},
    "electrico":{"agua": 2.0, "electrico": 0.5, "planta": 0.5, "tierra": 0.0, "volador": 2.0, "dragon": 0.5, "acero": 0.5},
    "hielo":    {"fuego": 0.5, "agua": 0.5, "planta": 2.0, "hielo": 0.5, "tierra": 2.0, "volador": 2.0, "dragon": 2.0, "acero": 0.5},
    "lucha":    {"normal": 2.0, "hielo": 2.0, "veneno": 0.5, "volador": 0.5, "psiquico": 0.5, "bicho": 0.5, "roca": 2.0, "fantasma": 0.0, "siniestro": 2.0, "acero": 2.0},
    "veneno":   {"planta": 2.0, "veneno": 0.5, "tierra": 0.5, "roca": 0.5, "fantasma": 0.5, "acero": 0.0},
    "tierra":   {"fuego": 2.0, "electrico": 2.0, "planta": 0.5, "veneno": 2.0, "volador": 0.0, "bicho": 0.5, "roca": 2.0, "acero": 2.0},
    "volador":  {"planta": 2.0, "electrico": 0.5, "lucha": 2.0, "bicho": 2.0, "roca": 0.5, "acero": 0.5},
    "psiquico": {"lucha": 2.0, "psiquico": 0.5, "siniestro": 0.0, "acero": 0.5},
    "bicho":    {"fuego": 0.5, "planta": 2.0, "lucha": 0.5, "volador": 0.5, "psiquico": 2.0, "fantasma": 0.5, "siniestro": 2.0, "acero": 0.5},
    "roca":     {"fuego": 2.0, "hielo": 2.0, "lucha": 0.5, "volador": 2.0, "bicho": 2.0, "tierra": 0.5, "acero": 0.5},
    "fantasma": {"normal": 0.0, "psiquico": 2.0, "fantasma": 2.0, "siniestro": 0.5},
    "dragon":   {"dragon": 2.0, "acero": 0.5},
    "siniestro":{"lucha": 0.5, "psiquico": 2.0, "fantasma": 2.0, "siniestro": 0.5},
    "acero":    {"fuego": 0.5, "hielo": 2.0, "lucha": 2.0, "roca": 2.0, "acero": 0.5},
}

def obtener_multiplicador_tipo(tipo_ataque: str, tipos_defensor: List[str]) -> float:
    """Calcula el multiplicador de daño normalizando los tipos (sin acentos)."""
    tipo_ataque_norm = normalizar_tipo(tipo_ataque)
    mult = 1.0
    for td in tipos_defensor:
        td_norm = normalizar_tipo(td)
        if tipo_ataque_norm in TABLA_EFECTIVIDAD:
            mult *= TABLA_EFECTIVIDAD[tipo_ataque_norm].get(td_norm, 1.0)
    return mult

# ============================================================
# 2. PRECISIÓN Y EVASIÓN
# ============================================================
def calcular_acierto(movimiento: Movimiento, defensor: Pokemon) -> bool:
    precision = movimiento.precision
    if precision is None or precision == 0:
        return True
    evasion = getattr(defensor, 'evasion', 0)
    prob = (precision / 100.0) * (1.0 - evasion / 100.0)
    return random.random() < prob

# ============================================================
# 3. ESTADOS (QUEMADURA Y ENVENENAMIENTO)
# ============================================================
def aplicar_estado(pokemon: Pokemon, estado: str) -> bool:
    if pokemon.state is not None:
        return False
    if estado.lower() in ["quemado", "envenenado"]:
        pokemon.state = estado.lower()
        return True
    return False

def aplicar_daño_estado(pokemon: Pokemon) -> Tuple[int, str]:
    if not pokemon.esta_consciente() or pokemon.state is None:
        return 0, ""
    hp_max = pokemon.stats.get("hp", 1)
    dano = max(1, hp_max // 16)
    mensaje = ""
    if pokemon.state == "quemado":
        mensaje = f"{pokemon.name} sufre daño por la quemadura."
    elif pokemon.state == "envenenado":
        mensaje = f"{pokemon.name} sufre daño por el veneno."
    pokemon.recibir_dano(dano)
    return dano, mensaje

# ============================================================
# 4. CÁLCULO DE DAÑO (con corrección de inmunidad)
# ============================================================
def calcular_daño(atacante: Pokemon, movimiento: Movimiento, defensor: Pokemon, k: float = 0.5) -> int:
    """
    Fórmula: Damage = (Attack / Defense_op) * BasePower - Speed_op * K
    Retorna 0 si el ataque es inmune.
    """
    if movimiento.categoria == "fisico":
        atk = atacante.stats.get("attack", 0)
        defense = defensor.stats.get("defense", 1)
        if atacante.state == "quemado":
            atk = max(1, atk // 2)
    else:  # especial
        atk = atacante.stats.get("special_attack", 0)
        defense = defensor.stats.get("special_defense", 1)
    
    defense = max(1, defense)
    speed_def = defensor.stats.get("speed", 0)
    
    daño_bruto = (atk / defense) * movimiento.potencia - (speed_def * k)
    daño_bruto = max(1, int(daño_bruto))
    
    # Multiplicador de tipos (puede ser 0 = inmunidad)
    mult_tipo = obtener_multiplicador_tipo(movimiento.tipo, defensor.types)
    if mult_tipo == 0.0:
        return 0  # Inmunidad: no hay daño
    
    stab = 1.5 if normalizar_tipo(movimiento.tipo) in [normalizar_tipo(t) for t in atacante.types] else 1.0
    daño_final = int(daño_bruto * mult_tipo * stab)
    return max(1, daño_final)

# ============================================================
# 5. FUNCIÓN PRINCIPAL DE ATAQUE
# ============================================================
def ejecutar_ataque(atacante: Pokemon, movimiento: Movimiento, defensor: Pokemon, k: float = 0.5) -> Tuple[int, str]:
    """
    Ejecuta un ataque completo.
    Retorna (daño_infligido, mensaje_descriptivo).
    """
    if not atacante.esta_consciente():
        return 0, f"{atacante.name} está debilitado y no puede atacar."
    if not defensor.esta_consciente():
        return 0, f"{defensor.name} ya está debilitado."

    # Movimientos de estado (solo Tóxico implementado)
    if movimiento.categoria == "estado":
        if movimiento.id == 1:  # Tóxico
            if aplicar_estado(defensor, "envenenado"):
                return 0, f"{atacante.name} usó {movimiento.nombre}. ¡{defensor.name} fue gravemente envenenado!"
            else:
                return 0, f"{atacante.name} usó {movimiento.nombre}, pero falló."
        return 0, f"{atacante.name} usó {movimiento.nombre}."

    # Movimientos de daño: verificar acierto
    if not calcular_acierto(movimiento, defensor):
        return 0, f"¡El ataque de {atacante.name} falló!"

    # Calcular daño (puede ser 0 por inmunidad)
    daño = calcular_daño(atacante, movimiento, defensor, k)
    
    # Construir mensaje según efectividad
    mult = obtener_multiplicador_tipo(movimiento.tipo, defensor.types)
    mensaje = f"{atacante.name} usó {movimiento.nombre}."
    if mult > 1.0:
        mensaje += " ¡Es muy eficaz!"
    elif 0 < mult < 1.0:
        mensaje += " No es muy eficaz..."
    elif mult == 0.0:
        mensaje = f"{atacante.name} usó {movimiento.nombre}, pero no afectó a {defensor.name}."

    if daño > 0:
        defensor.recibir_dano(daño)
        mensaje += f" Hizo {daño} de daño."
    else:
        # Si daño es 0, el mensaje de inmunidad ya está puesto
        pass

    # Efectos secundarios (solo Llamarada puede quemar)
    if movimiento.id == 13 and daño > 0:
        if random.random() < 0.1:
            if aplicar_estado(defensor, "quemado"):
                mensaje += f" Además, {defensor.name} quedó quemado."

    return daño, mensaje