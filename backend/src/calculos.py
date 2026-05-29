"""
═══════════════════════════════════════════════════════════════════════════
  MÓDULO: calculos.py - Motor de Cálculo de Combate y Estados Pokémon
═══════════════════════════════════════════════════════════════════════════

RESPONSABLE: Yessly Poma de la Cruz
PROYECTO: PokeFisi - Sistema de Combate Pokémon
FECHA: Mayo 2026

═══════════════════════════════════════════════════════════════════════════
  DESCRIPCIÓN
═══════════════════════════════════════════════════════════════════════════

Este módulo contiene toda la lógica matemática y de negocio para resolver
un turno de combate Pokémon, incluyendo:

1. CÁLCULO DE DAÑO
   ├─ Fórmula: Damage = (Atk/Def) × BasePower - Speed_Def × K
   ├─ Multiplicador por tipo (supereficaz, poco eficaz, inmune)
   ├─ STAB (Same Type Attack Bonus) = 1.5x si tipo coincide
   └─ Diferencia entre físico y especial

2. PRECISIÓN Y EVASIÓN
   ├─ Cálculo de probabilidad: P = (precision/100) × (1 - evasion/100)
   ├─ Movimientos pueden fallar según precisión del movimiento
   └─ Evasión del defensor reduce probabilidad de acierto

3. ESTADOS ALTERADOS
   ├─ Quemadura: reduce ataque físico 50% + daño residual 1/16 HP
   ├─ Envenenamiento: daño residual 1/16 HP
   └─ Un único estado activo por Pokémon

4. MOVIMIENTOS DE BUFFEO
   ├─ Danza Espada: aumenta ataque
   ├─ Doble Equipo: aumenta evasión
   ├─ Descanso: cura HP (y limpia estados)
   └─ Otros movimientos de buff que modifican stats

5. HABILIDADES
   ├─ Modificadores de stats según habilidad
   ├─ Efectos en combate (velocidad, defensa, etc.)
   └─ Ignorar climas (tormenta, lluvia, día soleado) como indicó Luis

═══════════════════════════════════════════════════════════════════════════
  NOTAS IMPORTANTES
═══════════════════════════════════════════════════════════════════════════

• Fórmula: Personalizada para este proyecto (NO oficial de Pokémon)
• Estados: Solo Quemadura y Envenenamiento (como indicó Luis)
• Climas: Ignorados completamente (como indicó Luis)
• Confusión: NO implementada (como indicó Luis)
• Metadata: Usada para trazabilidad de ejecución (para debugging)

═══════════════════════════════════════════════════════════════════════════
  EXPORTACIÓN DE FUNCIONES (Usadas por ejecutar_movimiento.py)
═══════════════════════════════════════════════════════════════════════════

✓ ejecutar_ataque(atacante, movimiento, defensor, k, metadata) → (daño, mensaje)
✓ aplicar_daño_estado(pokemon) → (daño, mensaje)
✓ normalizar_tipo(tipo) → str
✓ obtener_multiplicador_tipo(tipo_ataque, tipos_defensor) → float
✓ calcular_acierto(movimiento, defensor) → bool
✓ aplicar_estado(pokemon, estado) → bool
✓ aplicar_buff(pokemon, buff_type, multiplicador) → bool
✓ validar_pokemon_consciente(pokemon) → bool

═══════════════════════════════════════════════════════════════════════════
"""

import random
import unicodedata
from typing import Tuple, List, Dict, Any, Optional
from .pokemon import Pokemon
from .movimiento import Movimiento

# ═══════════════════════════════════════════════════════════════════════════
# CONSTANTES Y CONFIGURACIÓN
# ═══════════════════════════════════════════════════════════════════════════

K_DAMAGE = 0.5  # Factor de ajuste en fórmula de daño (puede modificarse)
STAB_MULTIPLIER = 1.5  # Multiplicador por mismo tipo del atacante
DAMAGE_RESIDUAL_FRACTION = 16  # Daño residual = 1/16 de HP máximo

# Estados alterados permitidos en el juego
ESTADOS_PERMITIDOS = ["quemado", "envenenado"]

# Movimientos de buffeo que modifican stats (mapeo id → efecto)
MOVIMIENTOS_BUFF = {
    4: {"tipo": "buff", "stat": "attack", "multiplicador": 1.5, "nombre": "Danza Espada"},
    5: {"tipo": "buff", "stat": "defense", "multiplicador": 1.5, "nombre": "Doble Equipo"},
    6: {"tipo": "buff", "stat": "speed", "multiplicador": 1.5, "nombre": "Agilidad"},
    7: {"tipo": "debuff", "stat": "defense", "multiplicador": 0.66, "nombre": "Defensa Baja"},
    8: {"tipo": "descanso", "stat": "hp", "multiplicador": 1.0, "nombre": "Descanso"},
}

# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 1: UTILIDADES Y NORMALIZACIÓN
# ═══════════════════════════════════════════════════════════════════════════

def normalizar_tipo(tipo: str) -> str:
    """
    Normaliza un tipo Pokémon removiendo acentos y convirtiendo a minúsculas.
    
    Usada para comparar tipos desde JSON (con acentos) con tabla interna.
    Ejemplo: "Eléctrico" → "electrico"
    
    Args:
        tipo (str): Nombre del tipo (ej: "Fuego", "Eléctrico")
        
    Returns:
        str: Tipo normalizado sin acentos en minúsculas
        
    Ejemplo:
        >>> normalizar_tipo("Eléctrico")
        'electrico'
        >>> normalizar_tipo("FUEGO")
        'fuego'
    """
    tipo = tipo.lower()
    # Usar unicodedata para remover diacríticos (acentos, tildes, etc.)
    tipo = ''.join(
        c for c in unicodedata.normalize('NFD', tipo)
        if unicodedata.category(c) != 'Mn'  # Mn = marca diacrítica
    )
    return tipo


def validar_pokemon_consciente(pokemon: Pokemon) -> bool:
    """
    Valida si un Pokémon está consciente y puede actuar.
    
    Un Pokémon está consciente si su HP actual > 0.
    
    Args:
        pokemon (Pokemon): Objeto Pokémon a validar
        
    Returns:
        bool: True si está consciente, False si está debilitado
        
    Ejemplo:
        >>> pokemon.current_hp = 10
        >>> validar_pokemon_consciente(pokemon)
        True
        >>> pokemon.current_hp = 0
        >>> validar_pokemon_consciente(pokemon)
        False
    """
    return pokemon.esta_consciente() if hasattr(pokemon, 'esta_consciente') else pokemon.current_hp > 0


def obtener_multiplicador_tipo(tipo_ataque: str, tipos_defensor: List[str]) -> float:
    """
    Calcula el multiplicador de daño por efectividad de tipo.
    
    Normaliza tipos y busca en tabla de efectividad. Si el defensor tiene
    tipos duales, se multiplican ambos efectos.
    
    Args:
        tipo_ataque (str): Tipo del movimiento (ej: "Fuego")
        tipos_defensor (List[str]): Tipos del defensor (pueden ser 1 o 2)
        
    Returns:
        float: Multiplicador (0.0 inmune, 0.5 poco eficaz, 1.0 normal, 2.0 supereficaz)
        
    Ejemplos:
        >>> obtener_multiplicador_tipo("Fuego", ["Agua"])
        0.5  # Fuego es poco eficaz contra Agua
        
        >>> obtener_multiplicador_tipo("Fuego", ["Hierba"])
        2.0  # Fuego es supereficaz contra Hierba
        
        >>> obtener_multiplicador_tipo("Electrico", ["Tierra"])
        0.0  # Electrico es inmune contra Tierra
        
        >>> obtener_multiplicador_tipo("Fuego", ["Agua", "Acero"])
        1.0  # 0.5 (agua) × 2.0 (acero) = 1.0
    """
    tipo_ataque_norm = normalizar_tipo(tipo_ataque)
    mult = 1.0
    
    # Multiplicar efectividad para cada tipo del defensor (duales)
    for td in tipos_defensor:
        td_norm = normalizar_tipo(td)
        if tipo_ataque_norm in TABLA_EFECTIVIDAD:
            mult *= TABLA_EFECTIVIDAD[tipo_ataque_norm].get(td_norm, 1.0)
    
    return mult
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


# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 2: PRECISIÓN Y EVASIÓN
# ═══════════════════════════════════════════════════════════════════════════

def calcular_acierto(movimiento: Movimiento, defensor: Pokemon) -> bool:
    """
    Calcula si un ataque acierta según precisión del movimiento y evasión del defensor.
    
    Fórmula: P(acierto) = (precisión/100) × (1 - evasión/100)
    
    Args:
        movimiento (Movimiento): Movimiento con precisión definida
        defensor (Pokemon): Pokémon que intenta evadir
        
    Returns:
        bool: True si acierta, False si falla
        
    Notas:
        • Precisión 0 o None = siempre acierta (movimiento que no falla)
        • Evasión es atributo opcional en Pokemon (default 0)
        
    Ejemplos:
        >>> movimiento.precision = 100  # Movimiento 100% preciso
        >>> defensor.evasion = 0        # Sin evasión
        >>> calcular_acierto(movimiento, defensor)
        True  # 100% acierta
        
        >>> movimiento.precision = 50   # 50% preciso
        >>> defensor.evasion = 30       # 30% evasión
        >>> calcular_acierto(movimiento, defensor)
        True/False  # ~35% probabilidad: (50/100) × (1 - 30/100) = 0.35
    """
    precision = movimiento.precision
    
    # Precisión 0 o None = siempre acierta (ej: Tóxico)
    if precision is None or precision == 0:
        return True
    
    # Obtener evasión del defensor (default 0 si no existe)
    evasion = getattr(defensor, 'evasion', 0)
    
    # Calcular probabilidad: (precisión) × (1 - evasión)
    prob_acierto = (precision / 100.0) * (1.0 - evasion / 100.0)
    
    # Retornar True si random < probabilidad
    return random.random() < prob_acierto


# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 3: GESTIÓN DE ESTADOS ALTERADOS
# ═══════════════════════════════════════════════════════════════════════════

def aplicar_estado(pokemon: Pokemon, estado: str) -> bool:
    """
    Aplica un estado alterado a un Pokémon (quemadura o envenenamiento).
    
    Solo permite un estado activo por Pokémon. Si ya tiene estado, falla.
    
    Args:
        pokemon (Pokemon): Pokémon que recibirá el estado
        estado (str): Tipo de estado ("quemado" o "envenenado")
        
    Returns:
        bool: True si se aplicó correctamente, False si ya tenía estado
        
    Notas:
        • Estados válidos: "quemado", "envenenado"
        • Un Pokémon solo puede tener 1 estado a la vez
        • Estados se asignan en minúsculas
        
    Ejemplos:
        >>> pokemon.state = None
        >>> aplicar_estado(pokemon, "quemado")
        True
        
        >>> pokemon.state = "quemado"  # Ya tiene estado
        >>> aplicar_estado(pokemon, "envenenado")
        False  # Falla porque ya está quemado
    """
    # Si ya tiene un estado, no puede recibir otro
    if pokemon.state is not None:
        return False
    
    # Solo permitir estados válidos
    estado_norm = estado.lower()
    if estado_norm not in ESTADOS_PERMITIDOS:
        return False
    
    # Asignar estado
    pokemon.state = estado_norm
    return True


def aplicar_daño_estado(pokemon: Pokemon, metadata: Optional[Dict[str, Any]] = None) -> Tuple[int, str]:
    """
    Aplica daño residual por estado alterado al final del turno.
    
    Estados que causan daño residual:
    • Quemadura: 1/16 del HP máximo + reduce ataque físico 50% (en calculos)
    • Envenenamiento: 1/16 del HP máximo
    
    Args:
        pokemon (Pokemon): Pokémon que recibe daño
        metadata (Optional[Dict]): Dict para registrar trazas (para debugging)
        
    Returns:
        Tuple[int, str]: (daño_residual_aplicado, mensaje_descriptivo)
        
    Notas:
        • Solo aplica si el Pokémon está consciente Y tiene estado
        • Daño mínimo: 1 HP (evita división por números muy pequeños)
        • No retorna nada (tupla vacía) si no hay daño
        
    Ejemplos:
        >>> pokemon.state = "quemado"
        >>> pokemon.stats["hp"] = 100
        >>> aplicar_daño_estado(pokemon)
        (6, "Pikachu sufre daño por la quemadura.")  # 100 // 16 = 6
        
        >>> pokemon.state = None
        >>> aplicar_daño_estado(pokemon)
        (0, "")  # Sin estado, sin daño
    """
    # No aplica si no está consciente o sin estado
    if not validar_pokemon_consciente(pokemon) or pokemon.state is None:
        return 0, ""
    
    # Calcular daño residual: 1/16 del HP máximo
    hp_max = pokemon.stats.get("hp", 1)
    dano_residual = max(1, hp_max // DAMAGE_RESIDUAL_FRACTION)
    
    # Mensaje según tipo de estado
    mensaje = ""
    if pokemon.state == "quemado":
        mensaje = f"{pokemon.name} sufre daño por la quemadura."
    elif pokemon.state == "envenenado":
        mensaje = f"{pokemon.name} sufre daño por el veneno."
    
    # Aplicar daño
    pokemon.recibir_dano(dano_residual)
    
    # Registrar en metadata si se proporciona
    if metadata is not None:
        metadata["dano_estado"] = {
            "tipo_estado": pokemon.state,
            "dano_aplicado": dano_residual,
            "mensaje": mensaje
        }
    
    return dano_residual, mensaje


def limpiar_estado(pokemon: Pokemon) -> bool:
    """
    Limpia el estado alterado de un Pokémon.
    
    Usado por movimientos como Descanso que curan y eliminan estado.
    
    Args:
        pokemon (Pokemon): Pokémon a limpiar
        
    Returns:
        bool: True si tenía estado y se limpió, False si no tenía
        
    Ejemplo:
        >>> pokemon.state = "quemado"
        >>> limpiar_estado(pokemon)
        True
        >>> pokemon.state
        None
    """
    if pokemon.state is None:
        return False
    pokemon.state = None
    return True


# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 4: MOVIMIENTOS DE BUFFEO (Modificación de Stats)
# ═══════════════════════════════════════════════════════════════════════════

def aplicar_buff(pokemon: Pokemon, buff_type: str, stat: str, multiplicador: float, 
                 metadata: Optional[Dict[str, Any]] = None) -> bool:
    """
    Aplica un buff o debuff a un Pokémon, modificando sus stats.
    
    Movimientos como Danza Espada, Doble Equipo, etc. modifican stats temp.
    
    Args:
        pokemon (Pokemon): Pokémon que recibe el buff
        buff_type (str): Tipo de buff ("buff" o "debuff")
        stat (str): Stat a modificar ("attack", "defense", "speed", etc.)
        multiplicador (float): Factor a aplicar (1.5 = +50%, 0.66 = -33%)
        metadata (Optional[Dict]): Dict para registrar trazas
        
    Returns:
        bool: True si se aplicó correctamente
        
    Ejemplos:
        >>> aplicar_buff(pokemon, "buff", "attack", 1.5)
        True  # Ataque +50%
        
        >>> aplicar_buff(pokemon, "debuff", "defense", 0.66)
        True  # Defensa -33%
    """
    # Validar que el stat existe
    if stat not in pokemon.stats:
        return False
    
    # Obtener valor original
    valor_original = pokemon.stats.get(stat, 0)
    
    # Calcular nuevo valor
    nuevo_valor = int(valor_original * multiplicador)
    nuevo_valor = max(1, nuevo_valor)  # Mínimo 1
    
    # Aplicar cambio
    pokemon.stats[stat] = nuevo_valor
    
    # Registrar en metadata
    if metadata is not None:
        metadata["buff_aplicado"] = {
            "tipo": buff_type,
            "stat": stat,
            "valor_original": valor_original,
            "valor_nuevo": nuevo_valor,
            "multiplicador": multiplicador
        }
    
    return True


def aplicar_movimiento_buff(pokemon_atacante: Pokemon, movimiento: Movimiento,
                            metadata: Optional[Dict[str, Any]] = None) -> str:
    """
    Ejecuta un movimiento de buffeo (Danza Espada, Doble Equipo, etc.).
    
    Estos movimientos no hacen daño, solo modifican stats del atacante.
    
    Args:
        pokemon_atacante (Pokemon): Pokémon que usa el buff
        movimiento (Movimiento): Movimiento de buffeo
        metadata (Optional[Dict]): Para trazabilidad
        
    Returns:
        str: Mensaje descriptivo del efecto
        
    Ejemplo:
        >>> mov = Movimiento(id=4, nombre="Danza Espada", categoria="buff")
        >>> msg = aplicar_movimiento_buff(infernape, mov)
        >>> msg
        "Infernape usó Danza Espada. ¡Su ataque aumentó!"
    """
    if movimiento.id not in MOVIMIENTOS_BUFF:
        return f"{pokemon_atacante.name} usó {movimiento.nombre}."
    
    buff_info = MOVIMIENTOS_BUFF[movimiento.id]
    buff_type = buff_info.get("tipo", "buff")
    stat = buff_info.get("stat", "attack")
    mult = buff_info.get("multiplicador", 1.5)
    
    # Aplicar buff
    if aplicar_buff(pokemon_atacante, buff_type, stat, mult, metadata):
        if buff_type == "buff":
            return f"{pokemon_atacante.name} usó {movimiento.nombre}. ¡Su {stat} aumentó!"
        else:
            return f"{pokemon_atacante.name} usó {movimiento.nombre}. ¡Su {stat} bajó!"
    else:
        return f"{pokemon_atacante.name} usó {movimiento.nombre}, pero falló."


# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 5: CÁLCULO DE DAÑO
# ═══════════════════════════════════════════════════════════════════════════

def calcular_daño(atacante: Pokemon, movimiento: Movimiento, defensor: Pokemon, 
                  k: float = K_DAMAGE, metadata: Optional[Dict[str, Any]] = None) -> int:
    """
    Calcula el daño de un ataque usando la fórmula del proyecto.
    
    Fórmula: Damage = (Atk / Def) × BasePower - Speed_Def × K
    
    Considera:
    • Categoría del movimiento (físico o especial)
    • Estado del atacante (quemadura reduce ataque físico 50%)
    • Efectividad de tipo (0.5, 1.0, 2.0, 0.0 inmune)
    • STAB (1.5x si tipo coincide con atacante)
    
    Args:
        atacante (Pokemon): Pokémon que ataca
        movimiento (Movimiento): Movimiento a usar
        defensor (Pokemon): Pokémon que defiende
        k (float): Factor de ajuste (default 0.5)
        metadata (Optional[Dict]): Para registrar pasos de cálculo
        
    Returns:
        int: Daño final a aplicar (mínimo 1, máximo ilimitado)
        
    Notas:
        • Retorna 0 si hay inmunidad de tipo
        • Quemadura reduce ataque físico a la mitad
        • STAB solo aplica si tipo movimiento ∈ tipos atacante
        
    Ejemplo:
        >>> atacante.stats = {"attack": 100, "speed": 90, ...}
        >>> defensor.stats = {"defense": 100, "speed": 60, ...}
        >>> movimiento = Movimiento(potencia=100, tipo="Fuego", categoria="fisico")
        >>> calcular_daño(atacante, movimiento, defensor)
        75  # Daño aproximado según fórmula
    """
    # Seleccionar stats según categoría
    if movimiento.categoria == "fisico":
        atk = atacante.stats.get("attack", 0)
        defense = defensor.stats.get("defense", 1)
        
        # Quemadura reduce ataque físico a 50%
        if atacante.state == "quemado":
            atk = max(1, atk // 2)
    else:  # categoría especial
        atk = atacante.stats.get("special_attack", 0)
        defense = defensor.stats.get("special_defense", 1)
    
    # Evitar división por cero
    defense = max(1, defense)
    speed_def = defensor.stats.get("speed", 0)
    
    # Aplicar fórmula
    daño_bruto = (atk / defense) * movimiento.potencia - (speed_def * k)
    daño_bruto = max(1, int(daño_bruto))
    
    # Obtener multiplicador de tipo (puede ser 0 = inmunidad)
    mult_tipo = obtener_multiplicador_tipo(movimiento.tipo, defensor.types)
    
    # Si es inmune, retorna 0
    if mult_tipo == 0.0:
        if metadata is not None:
            metadata["calculo_daño"] = {
                "daño_bruto": daño_bruto,
                "multiplicador_tipo": mult_tipo,
                "razon": "Inmunidad de tipo",
                "daño_final": 0
            }
        return 0
    
    # Calcular STAB (1.5x si tipo coincide)
    tipos_atacante_norm = [normalizar_tipo(t) for t in atacante.types]
    tipo_mov_norm = normalizar_tipo(movimiento.tipo)
    stab = STAB_MULTIPLIER if tipo_mov_norm in tipos_atacante_norm else 1.0
    
    # Daño final
    daño_final = int(daño_bruto * mult_tipo * stab)
    daño_final = max(1, daño_final)  # Mínimo 1 de daño
    
    # Registrar en metadata
    if metadata is not None:
        metadata["calculo_daño"] = {
            "ataque": atk,
            "defensa": defense,
            "potencia": movimiento.potencia,
            "velocidad_defensor": speed_def,
            "daño_bruto": daño_bruto,
            "multiplicador_tipo": mult_tipo,
            "stab": stab,
            "daño_final": daño_final
        }
    
    return daño_final


# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 6: FUNCIÓN PRINCIPAL - EJECUTAR ATAQUE
# ═══════════════════════════════════════════════════════════════════════════

def ejecutar_ataque(atacante: Pokemon, movimiento: Movimiento, defensor: Pokemon, 
                    k: float = K_DAMAGE, metadata: Optional[Dict[str, Any]] = None) -> Tuple[int, str]:
    """
    FUNCIÓN PRINCIPAL: Ejecuta un ataque completo en un turno de combate.
    
    Orquesta todo el proceso de ataque:
    1. Valida que ambos Pokémon puedan combatir
    2. Si es movimiento de buffeo, aplica el buff
    3. Si es movimiento de daño, calcula acierto
    4. Si acierta, calcula daño y lo aplica
    5. Aplica efectos secundarios (estado, etc.)
    6. Registra todo en metadata para debugging
    
    Args:
        atacante (Pokemon): Pokémon que realiza el ataque
        movimiento (Movimiento): Movimiento a ejecutar
        defensor (Pokemon): Pokémon que recibe el ataque
        k (float): Factor de ajuste en fórmula de daño (default 0.5)
        metadata (Optional[Dict[str, Any]]): Dict para registrar trazas de ejecución
        
    Returns:
        Tuple[int, str]: (daño_infligido, mensaje_descriptivo)
        
    Notas importantes:
        • Modifica automáticamente: atacante.stats (si buff), defensor.current_hp, defensor.state
        • metadata se llena con trazas para debugging (usa para Nicolás)
        • Retorna (0, mensaje) si no se puede atacar o falla
        
    Ejemplos de retorno:
        • Éxito normal: (45, "Infernape usó Lanzallamas. No es muy eficaz... Hizo 45 de daño.")
        • Falla precisión: (0, "¡El ataque de Infernape falló!")
        • Inmune: (0, "Infernape usó Rayo, pero no afectó a Empoleon.")
        • Debilitado: (0, "Infernape está debilitado y no puede atacar.")
    """
    
    if metadata is None:
        metadata = {}
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 1: VALIDACIONES INICIALES
    # ─────────────────────────────────────────────────────────────────────
    
    # Verificar que atacante está consciente
    if not validar_pokemon_consciente(atacante):
        mensaje = f"{atacante.name} está debilitado y no puede atacar."
        metadata["error"] = "Atacante debilitado"
        return 0, mensaje
    
    # Verificar que defensor está consciente
    if not validar_pokemon_consciente(defensor):
        mensaje = f"{defensor.name} ya está debilitado."
        metadata["error"] = "Defensor debilitado"
        return 0, mensaje
    
    metadata["paso_1"] = "Validaciones OK"
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 2: MANEJO DE MOVIMIENTOS DE BUFFEO
    # ─────────────────────────────────────────────────────────────────────
    
    if movimiento.categoria == "buff":
        # Movimientos que modifiquen stats (Danza Espada, etc.)
        mensaje = aplicar_movimiento_buff(atacante, movimiento, metadata)
        metadata["tipo_movimiento"] = "buffeo"
        metadata["paso_2"] = "Movimiento de buffeo ejecutado"
        return 0, mensaje
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 3: MANEJO DE MOVIMIENTOS DE ESTADO
    # ─────────────────────────────────────────────────────────────────────
    
    if movimiento.categoria == "estado":
        # Movimientos que aplican estado (Tóxico, etc.) sin hacer daño
        
        if movimiento.id == 1:  # Tóxico
            if aplicar_estado(defensor, "envenenado"):
                mensaje = f"{atacante.name} usó {movimiento.nombre}. ¡{defensor.name} fue gravemente envenenado!"
                metadata["tipo_movimiento"] = "estado"
                metadata["estado_aplicado"] = "envenenado"
            else:
                mensaje = f"{atacante.name} usó {movimiento.nombre}, pero falló."
                metadata["tipo_movimiento"] = "estado"
                metadata["estado_aplicado"] = None
        else:
            # Otros movimientos de estado
            mensaje = f"{atacante.name} usó {movimiento.nombre}."
            metadata["tipo_movimiento"] = "estado"
        
        metadata["paso_3"] = "Movimiento de estado ejecutado"
        return 0, mensaje
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 4: MOVIMIENTOS DE DAÑO - CALCULAR ACIERTO
    # ─────────────────────────────────────────────────────────────────────
    
    if not calcular_acierto(movimiento, defensor):
        mensaje = f"¡El ataque de {atacante.name} falló!"
        metadata["paso_4"] = "Acierto fallido"
        metadata["precision"] = movimiento.precision
        return 0, mensaje
    
    metadata["paso_4"] = "Acierto OK"
    metadata["precision"] = movimiento.precision
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 5: MOVIMIENTOS DE DAÑO - CALCULAR DAÑO
    # ─────────────────────────────────────────────────────────────────────
    
    daño = calcular_daño(atacante, movimiento, defensor, k, metadata)
    metadata["paso_5"] = f"Daño calculado: {daño}"
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 6: CONSTRUIR MENSAJE SEGÚN EFECTIVIDAD
    # ─────────────────────────────────────────────────────────────────────
    
    mult_tipo = obtener_multiplicador_tipo(movimiento.tipo, defensor.types)
    mensaje = f"{atacante.name} usó {movimiento.nombre}."
    
    # Agregar mensaje de efectividad
    if mult_tipo > 1.0:
        mensaje += " ¡Es muy eficaz!"
        metadata["efectividad"] = "super"
    elif 0 < mult_tipo < 1.0:
        mensaje += " No es muy eficaz..."
        metadata["efectividad"] = "poco"
    elif mult_tipo == 0.0:
        mensaje = f"{atacante.name} usó {movimiento.nombre}, pero no afectó a {defensor.name}."
        metadata["efectividad"] = "inmune"
    else:
        metadata["efectividad"] = "normal"
    
    metadata["paso_6"] = "Mensaje de efectividad construido"
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 7: APLICAR DAÑO
    # ─────────────────────────────────────────────────────────────────────
    
    if daño > 0:
        defensor.recibir_dano(daño)
        mensaje += f" Hizo {daño} de daño."
        metadata["paso_7"] = "Daño aplicado"
        metadata["daño_aplicado"] = daño
    else:
        metadata["paso_7"] = "Sin daño (inmunidad)"
        metadata["daño_aplicado"] = 0
    
    # ─────────────────────────────────────────────────────────────────────
    # PASO 8: EFECTOS SECUNDARIOS
    # ─────────────────────────────────────────────────────────────────────
    
    # Llamarada (id=13) puede quemar con 10% de probabilidad
    if movimiento.id == 13 and daño > 0:
        if random.random() < 0.1:
            if aplicar_estado(defensor, "quemado"):
                mensaje += f" Además, {defensor.name} quedó quemado."
                metadata["paso_8"] = "Efecto secundario aplicado: quemadura"
                metadata["efecto_secundario"] = "quemado"
            else:
                metadata["paso_8"] = "Efecto secundario falló (ya tiene estado)"
        else:
            metadata["paso_8"] = "Efecto secundario no activado (RNG)"
    else:
        metadata["paso_8"] = "Sin efectos secundarios"
    
    metadata["paso_final"] = "Ataque completado"
    
    return daño, mensaje


# ═══════════════════════════════════════════════════════════════════════════
# SECCIÓN 7: FUNCIONES AUXILIARES DE HABILIDADES (placeholder)
# ═══════════════════════════════════════════════════════════════════════════

def aplicar_efecto_habilidad(pokemon: Pokemon, efecto_habilidad: str) -> bool:
    """
    Aplica el efecto de la habilidad de un Pokémon en combate.
    
    Las habilidades pueden modificar stats, velocidad, etc.
    NOTA: Ignoramos climas (tormenta, lluvia, día soleado) como indicó Luis.
    
    Args:
        pokemon (Pokemon): Pokémon cuya habilidad se activa
        efecto_habilidad (str): Tipo de efecto de habilidad
        
    Returns:
        bool: True si se aplicó el efecto
        
    Ejemplo:
        Si la habilidad es "Aumentar velocidad en lluvia" → Se ignora
        Si la habilidad es "Velocidad +1 siempre" → Se aplica
    """
    # Por ahora, placeholder para futuras implementaciones
    # Las habilidades relacionadas con clima se ignoran
    return False