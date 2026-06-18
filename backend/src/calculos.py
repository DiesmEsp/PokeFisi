"""
═══════════════════════════════════════════════════════════════════════════
  MÓDULO: calculos.py - Motor de Cálculo de Combate y Estados Pokémon
═══════════════════════════════════════════════════════════════════════════

RESPONSABLE: Yessly Poma de la Cruz
PROYECTO: PokeFisi - Sistema de Combate Pokémon
FECHA: Mayo 2026

DESCRIPCIÓN:
Contiene toda la lógica matemática para resolver un turno de combate.
Diseñado para integrarse con:
- El Orquestador (Brenis): Usa `ejecutar_ataque()`
- El Frontend (Nicolás): Lee la variable `metadata` para UI y animaciones
- Los Bots (Diego): Usa las probabilidades de daño y acierto.
- Reglas de Luis: Sin climas, sin confusión, solo estados quemado/envenenado.
═══════════════════════════════════════════════════════════════════════════
"""

import random
import unicodedata
from typing import Tuple, List, Dict, Any, Optional
from .pokemon import Pokemon
from .movimiento import Movimiento

# ═══════════════════════════════════════════════════════════════════════════
# CONSTANTES Y CONFIGURACIÓN GLOBAL
# ═══════════════════════════════════════════════════════════════════════════

K_DAMAGE = 0.5  # Factor de ajuste de velocidad en fórmula de daño
STAB_MULTIPLIER = 1.5  # Multiplicador por Same Type Attack Bonus
DAMAGE_RESIDUAL_FRACTION = 16  # Daño residual de estados (1/16 de HP máximo)

# Restricciones dictadas por Luis (Solo estos estados permitidos)
ESTADOS_PERMITIDOS = ["quemado", "envenenado"]

# Catálogo de movimientos de buffeo/debuffeo soportados
MOVIMIENTOS_BUFF = {
    2: {"tipo": "buff", "stat": "attack", "multiplicador": 1.5, "nombre": "Danza Espada"},
    12: {"tipo": "buff", "stat": "defense", "multiplicador": 1.5, "nombre": "Fortaleza"},
    14: {"tipo": "descanso", "stat": "hp", "multiplicador": 0.3, "nombre": "Descanso"},
}

# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 1: UTILIDADES Y NORMALIZACIÓN
# ═══════════════════════════════════════════════════════════════════════════

def normalizar_tipo(tipo: str) -> str:
    """
    Limpia los tipos de Pokémon para compararlos con la tabla de efectividad.
    Convierte a minúsculas y quita tildes (ej. "Eléctrico" -> "electrico").
    """
    tipo = tipo.lower()
    tipo = ''.join(
        c for c in unicodedata.normalize('NFD', tipo)
        if unicodedata.category(c) != 'Mn'
    )
    return tipo

# ═══════════════════════════════════════════════════════════════════════════
# TABLA DE EFECTIVIDAD DE TIPOS (claves sin acentos y en minúsculas)
# ═══════════════════════════════════════════════════════════════════════════
TABLA_EFECTIVIDAD = {
    "normal":   {"roca": 0.5, "acero": 0.5, "fantasma": 0.0},
    "fuego":    {"fuego": 0.5, "agua": 0.5, "planta": 2.0, "hielo": 2.0, "bicho": 2.0, "roca": 0.5, "dragon": 0.5, "acero": 2.0},
    "agua":     {"fuego": 2.0, "agua": 0.5, "planta": 0.5, "tierra": 2.0, "roca": 2.0, "dragon": 0.5},
    "planta":   {"fuego": 0.5, "agua": 2.0, "planta": 0.5, "veneno": 0.5, "tierra": 2.0, "volador": 0.5, "bicho": 0.5, "roca": 2.0, "dragon": 0.5, "acero": 0.5},
    "electrico":{"agua": 2.0, "electrico": 0.5, "planta": 0.5, "tierra": 0.0, "volador": 2.0, "dragon": 0.5},
    "hielo":    {"fuego": 0.5, "agua": 0.5, "planta": 2.0, "hielo": 0.5, "tierra": 2.0, "volador": 2.0, "dragon": 2.0, "acero": 0.5},
    "lucha":    {"normal": 2.0, "hielo": 2.0, "veneno": 0.5, "volador": 0.5, "psiquico": 0.5, "bicho": 0.5, "roca": 2.0, "fantasma": 0.0, "siniestro": 2.0, "acero": 2.0},
    "veneno":   {"planta": 2.0, "veneno": 0.5, "tierra": 0.5, "roca": 0.5, "fantasma": 0.5, "acero": 0.0},
    "tierra":   {"fuego": 2.0, "electrico": 2.0, "planta": 0.5, "veneno": 2.0, "volador": 0.0, "bicho": 0.5, "roca": 2.0, "acero": 2.0},
    "volador":  {"planta": 2.0, "lucha": 2.0, "bicho": 2.0, "roca": 0.5, "acero": 0.5, "electrico": 0.5},
    "psiquico": {"lucha": 2.0, "psiquico": 0.5, "siniestro": 0.0, "acero": 0.5, "veneno": 2.0},
    "bicho":    {"fuego": 0.5, "planta": 2.0, "lucha": 0.5, "volador": 0.5, "psiquico": 2.0, "fantasma": 0.5, "siniestro": 2.0, "acero": 0.5, "veneno": 0.5, "volador": 0.5},
    "roca":     {"fuego": 2.0, "hielo": 2.0, "lucha": 0.5, "volador": 2.0, "bicho": 2.0, "tierra": 0.5, "acero": 0.5},
    "fantasma": {"normal": 0.0, "psiquico": 2.0, "fantasma": 2.0, "siniestro": 0.5},
    "dragon":   {"dragon": 2.0, "acero": 0.5},
    "siniestro":{"lucha": 0.5, "psiquico": 2.0, "fantasma": 2.0, "siniestro": 0.5},
    "acero":    {"fuego": 0.5, "hielo": 2.0, "roca": 2.0, "acero": 0.5, "agua": 0.5, "electrico": 0.5},
}

# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 2: VALIDACIONES BÁSICAS Y MATEMÁTICAS DE TIPO/EVASIÓN
# ═══════════════════════════════════════════════════════════════════════════

def validar_pokemon_consciente(pokemon: Pokemon) -> bool:
    """
    Regla de Validación: Un Pokémon debilitado (HP <= 0) no puede atacar ni ser atacado.
    Vital para que el orquestador de Brenis no ejecute turnos inválidos.
    """
    return pokemon.esta_consciente() if hasattr(pokemon, 'esta_consciente') else pokemon.current_hp > 0

def obtener_multiplicador_tipo(tipo_ataque: str, tipos_defensor: List[str]) -> float:
    """
    Calcula la efectividad cruzando el tipo del ataque con los tipos del defensor.
    Si el defensor tiene 2 tipos (ej. Agua/Volador), los multiplicadores se combinan.
    Retorna: 0.0 (inmune), 0.5 (poco eficaz), 1.0 (normal), 2.0/4.0 (supereficaz).
    """
    tipo_ataque_norm = normalizar_tipo(tipo_ataque)
    mult = 1.0
    
    for td in tipos_defensor:
        td_norm = normalizar_tipo(td)
        if tipo_ataque_norm in TABLA_EFECTIVIDAD:
            mult *= TABLA_EFECTIVIDAD[tipo_ataque_norm].get(td_norm, 1.0)
    
    return mult

def calcular_acierto(movimiento: Movimiento, defensor: Pokemon) -> bool:
    """
    Motor de Probabilidad (Para los bots de Diego):
    Fórmula: P(acierto) = (precisión/100) × (1 - evasión_defensor/100)
    """
    precision = movimiento.precision
    
    # Si la precisión es nula o 0, significa que el ataque es ineludible
    if precision is None or precision == 0:
        return True
    
    evasion = getattr(defensor, 'evasion', 0)
    prob_acierto = (precision / 100.0) * (1.0 - evasion / 100.0)
    
    return random.random() < prob_acierto

# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 3: GESTIÓN DE ESTADOS ALTERADOS (Reglas de Luis aplicadas)
# ═══════════════════════════════════════════════════════════════════════════

def aplicar_estado(pokemon: Pokemon, estado: str) -> bool:
    """
    Aplica un estado si el Pokémon está limpio.
    Solo se permiten 'quemado' y 'envenenado'. Confusión/Parálisis omitidos.
    """
    if pokemon.state is not None:
        return False  # Ya sufre un problema de estado
    
    estado_norm = estado.lower()
    if estado_norm not in ESTADOS_PERMITIDOS:
        return False  # Rechaza estados no autorizados por Luis
    
    pokemon.state = estado_norm
    return True

def aplicar_daño_estado(pokemon: Pokemon, metadata: Optional[Dict[str, Any]] = None) -> Tuple[int, str]:
    """
    Calcula y aplica el daño residual (1/16 de la vida máxima) al final del turno.
    Brenis debe llamar a esta función justo antes de cambiar de turno.
    """
    if not validar_pokemon_consciente(pokemon) or pokemon.state is None:
        return 0, ""
    
    hp_max = pokemon.stats.get("hp", 1)
    dano_residual = max(1, hp_max // DAMAGE_RESIDUAL_FRACTION)
    
    mensaje = ""
    if pokemon.state == "quemado":
        mensaje = f"{pokemon.name} sufre daño por la quemadura."
    elif pokemon.state == "envenenado":
        mensaje = f"{pokemon.name} sufre daño por el veneno."
    
    pokemon.recibir_dano(dano_residual)
    
    if metadata is not None:
        metadata["dano_estado_aplicado"] = {
            "estado": pokemon.state,
            "daño": dano_residual
        }
    
    return dano_residual, mensaje

def limpiar_estado(pokemon: Pokemon) -> bool:
    """Elimina estados alterados. Útil para movimientos curativos como Descanso."""
    if pokemon.state is None:
        return False
    pokemon.state = None
    return True

# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 4: MOVIMIENTOS DE BUFFEO Y CÁLCULO DE DAÑO
# ═══════════════════════════════════════════════════════════════════════════

def aplicar_buff(pokemon: Pokemon, buff_type: str, stat: str, multiplicador: float,
                 metadata: Optional[Dict[str, Any]] = None) -> bool:
    """Modifica dinámicamente las estadísticas o la vida de un Pokémon en combate."""
    if stat == "hp":
        hp_max = pokemon.stats.get("hp", 0)
        if hp_max <= 0:
            return False
        restauracion = max(1, int(hp_max * multiplicador))
        nuevo_hp = min(hp_max, pokemon.current_hp + restauracion)
        previo_hp = pokemon.current_hp
        pokemon.current_hp = nuevo_hp
        if metadata is not None:
            metadata["historial_buff"] = {"stat": "hp", "previo": previo_hp, "nuevo": nuevo_hp}
        return True

    if stat not in pokemon.stats:
        return False
    
    valor_original = pokemon.stats.get(stat, 0)
    nuevo_valor = max(1, int(valor_original * multiplicador))
    pokemon.stats[stat] = nuevo_valor
    
    if metadata is not None:
        metadata["historial_buff"] = {"stat": stat, "previo": valor_original, "nuevo": nuevo_valor}
    
    return True

def aplicar_movimiento_buff(pokemon_atacante: Pokemon, movimiento: Movimiento,
                            metadata: Optional[Dict[str, Any]] = None) -> str:
    """Resuelve un movimiento de categoría 'buff' y retorna el mensaje para la UI."""
    if movimiento.id not in MOVIMIENTOS_BUFF:
        return f"{pokemon_atacante.name} usó {movimiento.nombre}."
    
    buff_info = MOVIMIENTOS_BUFF[movimiento.id]
    stat_modificado = buff_info.get("stat", "attack")
    
    if aplicar_buff(pokemon_atacante, buff_info["tipo"], stat_modificado, buff_info["multiplicador"], metadata):
        if buff_info["tipo"] == "buff":
            verbo = "aumentó"
        elif buff_info["tipo"] == "descanso":
            verbo = "recuperó"
        else:
            verbo = "bajó"
        return f"{pokemon_atacante.name} usó {movimiento.nombre}. ¡Su {stat_modificado} {verbo}!"
    
    return f"{pokemon_atacante.name} usó {movimiento.nombre}, pero falló."

def calcular_daño(atacante: Pokemon, movimiento: Movimiento, defensor: Pokemon,
                  k: float = K_DAMAGE, metadata: Optional[Dict[str, Any]] = None) -> int:
    """
    Aplica la fórmula matemática core del proyecto PokeFisi.
    Damage = (Atk / Def) × BasePower - Speed_Def × K
    """
    # 1. Determinar Attack y Defense según categoría (Físico/Especial)
    if movimiento.categoria == "fisico":
        atk = atacante.stats.get("attack", 0)
        defense = max(1, defensor.stats.get("defense", 1))  # Prevención división por cero
        
        # Penalización por quemadura: reduce ataque físico a la mitad
        if atacante.state == "quemado":
            atk = max(1, atk // 2)
    else:  
        atk = atacante.stats.get("special_attack", 0)
        defense = max(1, defensor.stats.get("special_defense", 1))
    
    speed_def = defensor.stats.get("speed", 0)
    
    # 2. Fórmula Base
    # daño_bruto = max(1, int((atk / defense) * movimiento.potencia - (speed_def * k)))
    daño_bruto = max(1, int(((((atk / defense) * movimiento.potencia * 2) + 20) / 50) + 2))

    # 3. Multiplicadores
    mult_tipo = obtener_multiplicador_tipo(movimiento.tipo, defensor.types)
    if mult_tipo == 0.0:
        return 0  # Inmunidad total
    
    tipos_atacante_norm = [normalizar_tipo(t) for t in atacante.types]
    stab = STAB_MULTIPLIER if normalizar_tipo(movimiento.tipo) in tipos_atacante_norm else 1.0
    
    # 4. Cálculo final
    daño_final = max(1, int(daño_bruto * mult_tipo * stab * random.uniform(8.5, 10.0)))  # Variabilidad de daño ±15%

    if metadata is not None:
        metadata["math_debug"] = {"atk_usado": atk, "def_usada": defense, "mult_tipo": mult_tipo, "stab": stab}
    
    return daño_final

# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 5: FUNCIÓN PRINCIPAL (CORE) Y HABILIDADES
# ═══════════════════════════════════════════════════════════════════════════

def ejecutar_ataque(atacante: Pokemon, movimiento: Movimiento, defensor: Pokemon,
                    k: float = K_DAMAGE, metadata: Optional[Dict[str, Any]] = None) -> Tuple[int, str]:
    """
    FUNCIÓN MAESTRA DEL COMBATE (Punto de entrada para Brenis).
    Resuelve todo: Validaciones -> Buffs -> Acierto -> Daño -> Efectividad -> Efectos Secundarios.
    
    Estructura la variable 'metadata' para que Nicolás (Frontend) tenga todos los
    datos del turno (daño exacto, si hubo críticos, efectividad, estados, etc).
    """
    if metadata is None:
        metadata = {}

    # Objeto preparado para la comunicación con el Frontend de Nicolás
    resultado_ui = {
        "origen": "ejecutar_ataque",
        "daño_infligido": 0,
        "mensaje": "",
        "efectividad": "normal",  # puede ser 'super', 'poco', 'inmune'
        "nuevo_estado": None,
        "ataque_exitoso": False
    }

    # PASO 1: Validar que ambos estén vivos
    if not validar_pokemon_consciente(atacante) or not validar_pokemon_consciente(defensor):
        resultado_ui["mensaje"] = "No se puede atacar. Uno de los Pokémon está debilitado."
        metadata["resultado_turno"] = resultado_ui
        return 0, resultado_ui["mensaje"]

    # PASO 2: Movimientos de Buffeo
    if movimiento.categoria == "buff":
        if not calcular_acierto(movimiento, defensor):
            resultado_ui["mensaje"] = f"{atacante.name} usó {movimiento.nombre}, pero falló."
            metadata["resultado_turno"] = resultado_ui
            return 0, resultado_ui["mensaje"]

        resultado_ui["mensaje"] = aplicar_movimiento_buff(atacante, movimiento, metadata)
        resultado_ui["ataque_exitoso"] = True
        metadata["resultado_turno"] = resultado_ui
        return 0, resultado_ui["mensaje"]

    # PASO 3: Movimientos de Estado Puro (ej. Tóxico)
    if movimiento.categoria == "estado":
        if not calcular_acierto(movimiento, defensor):
            resultado_ui["mensaje"] = f"{atacante.name} usó {movimiento.nombre}, pero falló."
            metadata["resultado_turno"] = resultado_ui
            return 0, resultado_ui["mensaje"]

        if movimiento.id == 1 and aplicar_estado(defensor, "envenenado"):
            resultado_ui["mensaje"] = f"{atacante.name} usó {movimiento.nombre}. ¡{defensor.name} fue envenenado!"
            resultado_ui["nuevo_estado"] = "envenenado"
            resultado_ui["ataque_exitoso"] = True
        else:
            resultado_ui["mensaje"] = f"{atacante.name} usó {movimiento.nombre}, pero falló."
    
        metadata["resultado_turno"] = resultado_ui
        return 0, resultado_ui["mensaje"]

    # PASO 4: Precisión (Para los movimientos de ataque)
    if not calcular_acierto(movimiento, defensor):
        resultado_ui["mensaje"] = f"¡El ataque de {atacante.name} falló!"
        metadata["resultado_turno"] = resultado_ui
        return 0, resultado_ui["mensaje"]

    # PASO 5: Matemáticas de Daño y Efectividad
    daño = calcular_daño(atacante, movimiento, defensor, k, metadata)
    mult_tipo = obtener_multiplicador_tipo(movimiento.tipo, defensor.types)
    
    mensaje = f"{atacante.name} usó {movimiento.nombre}."
    
    if mult_tipo > 1.0:
        mensaje += " ¡Es muy eficaz!"
        resultado_ui["efectividad"] = "super"
    elif 0 < mult_tipo < 1.0:
        mensaje += " No es muy eficaz..."
        resultado_ui["efectividad"] = "poco"
    elif mult_tipo == 0.0:
        resultado_ui["mensaje"] = f"{atacante.name} usó {movimiento.nombre}, pero no afectó a {defensor.name}."
        resultado_ui["efectividad"] = "inmune"
        metadata["resultado_turno"] = resultado_ui
        return 0, resultado_ui["mensaje"]

    # PASO 6: Aplicación de daño
    if daño > 0:
        defensor.recibir_dano(daño)
        mensaje += f" Hizo {daño} de daño."
        resultado_ui["daño_infligido"] = daño
        resultado_ui["ataque_exitoso"] = True

    # PASO 7: Efectos Secundarios (10% de quemar con Llamarada ID=13)
    if movimiento.id == 13 and daño > 0 and random.random() < 0.1:
        if aplicar_estado(defensor, "quemado"):
            mensaje += f" Además, {defensor.name} quedó quemado."
            resultado_ui["nuevo_estado"] = "quemado"

    resultado_ui["mensaje"] = mensaje
    metadata["resultado_turno"] = resultado_ui
    return daño, mensaje

def aplicar_efecto_habilidad(pokemon: Pokemon, efecto_habilidad: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
    """
    Motor de habilidades pasivas.
    Filtro de Luis aplicado: Si la habilidad menciona climas, se ignora por completo.
    """
    palabras_prohibidas_clima = ["lluvia", "soleado", "tormenta", "arena", "clima", "granizo"]
    efecto_lower = efecto_habilidad.lower()
    
    # Verifica si alguna palabra prohibida está en la descripción de la habilidad
    if any(palabra in efecto_lower for palabra in palabras_prohibidas_clima):
        if metadata is not None:
            metadata["habilidad_status"] = f"Habilidad ignorada (Regla sin climas): {efecto_habilidad}"
        return False
    
    # Lógica futura para otras habilidades (ej. aumentar stat permanentemente)
    if metadata is not None:
        metadata["habilidad_status"] = f"Habilidad aplicada: {efecto_habilidad}"
    return True     
