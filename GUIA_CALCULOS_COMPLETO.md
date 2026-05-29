# 📖 GUÍA COMPLETA DE CALCULOS.PY - Para Brenis y Nicolás

**Responsable:** Yessly Poma de la Cruz  
**Estado:** ✅ Código mejorado, comentado y listo para producción  
**Última actualización:** Mayo 2026

---

## 🎯 RESUMEN EJECUTIVO

`calculos.py` es el motor central de PokeFisi que resuelve cada ataque en combate. Maneja:

- ✅ Cálculo de daño (fórmula personalizada)
- ✅ Precisión y evasión probabilística
- ✅ Estados alterados (quemadura, envenenamiento)
- ✅ Movimientos de buffeo (aumentar/bajar stats)
- ✅ Efectos secundarios (quemar con Llamarada, etc.)
- ✅ Trazabilidad via `metadata` para debugging

---

## 📋 ÍNDICE DE FUNCIONES

### **Funciones Principales (Usarás estas)**

1. **`ejecutar_ataque()`** ← **FUNCIÓN PRINCIPAL**
2. **`aplicar_daño_estado()`** ← Se llama cada turno
3. **`normalizar_tipo()`** ← Limpia acentos

### **Funciones Auxiliares (Puedes necesitar)**

4. `obtener_multiplicador_tipo()`
5. `calcular_acierto()`
6. `calcular_daño()`
7. `aplicar_estado()`
8. `aplicar_buff()`
9. `aplicar_movimiento_buff()`
10. `validar_pokemon_consciente()`
11. `limpiar_estado()`

---

## 🚀 USO BÁSICO

### **Para Brenis (en ejecutar_movimiento.py)**

```python
from src.calculos import ejecutar_ataque, aplicar_daño_estado

# ────────────────────────────────────────────────────────────────
# 1. EJECUTAR UN ATAQUE
# ────────────────────────────────────────────────────────────────

# Convertir diccionarios a objetos (Luis los proporciona)
atacante = Pokemon.from_dict(player["team"][0])
defensor = Pokemon.from_dict(target["team"][0])
movimiento = Movimiento.from_dict(movimiento_data)

# Inicializar metadata para trazas
metadata = player.get("metadata", {})

# LLAMAR A TU FUNCIÓN (LA MÁGICA)
daño, mensaje = ejecutar_ataque(
    atacante=atacante,
    movimiento=movimiento,
    defensor=defensor,
    k=0.5,  # Factor ajustable si necesitas balancear
    metadata=metadata  # ◄── Importante para debugging
)

# Actualizar estado del jugador
target["team"][0]["current_hp"] = defensor.current_hp
target["team"][0]["state"] = defensor.state
player["metadata"] = metadata

print(f"Daño: {daño}")
print(f"Mensaje: {mensaje}")
print(f"Trazas: {metadata}")
```

### **Para Brenis (en turno.py, al final de cada turno)**

```python
from src.calculos import aplicar_daño_estado

# Aplicar daño residual por estado
pokemon_activo = jugador.team[0]  # El Pokémon activo
daño_residual, msg_residual = aplicar_daño_estado(pokemon_activo)

if daño_residual > 0:
    print(f"⚠️ {msg_residual}")
    # Actualizar HP en diccionario si es necesario
```

---

## 📊 EJEMPLOS DE RETORNO

### **Ejemplo 1: Ataque exitoso normal**

```
ENTRADA:
  atacante = Infernape (Fuego/Lucha)
  movimiento = Lanzallamas (Fuego, potencia 90, precisión 100, especial)
  defensor = Empoleon (Agua/Acero)

SALIDA:
  daño = 45
  mensaje = "Infernape usó Lanzallamas. No es muy eficaz... Hizo 45 de daño."
  
METADATA:
  {
    "paso_1": "Validaciones OK",
    "paso_4": "Acierto OK",
    "precision": 100,
    "calculo_daño": {
      "ataque": 110,
      "defensa": 100,
      "daño_bruto": 98,
      "multiplicador_tipo": 0.5,
      "stab": 1.5,
      "daño_final": 45
    },
    "efectividad": "poco",
    "daño_aplicado": 45
  }
```

### **Ejemplo 2: Ataque que falla**

```
ENTRADA:
  movimiento = Swift (precisión 100, pero NO garantizada)
  random.random() = 0.85
  prob_acierto = 0.30

SALIDA:
  daño = 0
  mensaje = "¡El ataque de Infernape falló!"
  
METADATA:
  {
    "paso_4": "Acierto fallido",
    "precision": 30
  }
```

### **Ejemplo 3: Ataque inmune (tipo)**

```
ENTRADA:
  atacante = Pikachu (Eléctrico)
  movimiento = Rayo (Eléctrico, potencia 100)
  defensor = Torterra (Planta/Tierra) ← Tierra INMUNE a Eléctrico

SALIDA:
  daño = 0
  mensaje = "Pikachu usó Rayo, pero no afectó a Torterra."
  
METADATA:
  {
    "calculo_daño": {
      "multiplicador_tipo": 0.0,  # ← INMUNIDAD
      "razon": "Inmunidad de tipo",
      "daño_final": 0
    },
    "efectividad": "inmune"
  }
```

### **Ejemplo 4: Movimiento de buffeo (Danza Espada)**

```
ENTRADA:
  atacante = Infernape
  movimiento = Danza Espada (id=4, aumenta ataque 50%)
  
SALIDA:
  daño = 0
  mensaje = "Infernape usó Danza Espada. ¡Su attack aumentó!"
  
EFECTOS:
  • infernape.stats["attack"] × 1.5
  
METADATA:
  {
    "tipo_movimiento": "buffeo",
    "buff_aplicado": {
      "tipo": "buff",
      "stat": "attack",
      "valor_original": 100,
      "valor_nuevo": 150,
      "multiplicador": 1.5
    }
  }
```

### **Ejemplo 5: Movimiento con efecto secundario (Llamarada quemar)**

```
ENTRADA:
  movimiento = Llamarada (id=13, 10% de quemar)
  random.random() = 0.07  # < 0.10 → QUEMA

SALIDA:
  daño = 65
  mensaje = "Infernape usó Llamarada. Hizo 65 de daño. Además, Empoleon quedó quemado."
  
EFECTOS:
  • empoleon.current_hp -= 65
  • empoleon.state = "quemado"
  
METADATA:
  {
    "efecto_secundario": "quemado",
    "paso_8": "Efecto secundario aplicado: quemadura"
  }
```

---

## 🔧 FUNCIONES DETALLADAS

### **1. ejecutar_ataque() - LA PRINCIPAL**

```python
daño, mensaje = ejecutar_ataque(
    atacante: Pokemon,          # Pokémon que ataca
    movimiento: Movimiento,     # Movimiento a usar
    defensor: Pokemon,          # Pokémon que recibe
    k: float = 0.5,            # Factor ajuste (modificable)
    metadata: Dict = None      # Para trazas (IMPORTANTE)
)
```

**Qué hace:**
1. Valida que ambos estén conscientes
2. Si es buff: aplica stats
3. Si es estado: aplica estado
4. Si es daño: calcula acierto → daño → aplica
5. Registra TODO en metadata

**Retorna:**
- `(daño: int, mensaje: str)`
- daño ≥ 0 (0 si falla, es inmune, o es buff/estado)
- mensaje siempre descriptivo

---

### **2. aplicar_daño_estado()**

```python
daño_res, msg_res = aplicar_daño_estado(
    pokemon: Pokemon,           # Pokémon con estado
    metadata: Dict = None       # Opcional
)
```

**Efectos:**
- Quemadura: 1/16 HP máximo por turno
- Envenenamiento: 1/16 HP máximo por turno

**Cuándo usar:**
- Final de cada turno (en `turno.py`)
- DESPUÉS de que el defensor ataca

---

### **3. normalizar_tipo()**

```python
tipo_limpio = normalizar_tipo("Eléctrico")  # "electrico"
```

Usada internamente. Solo llama si necesitas limpiar tipos.

---

### **4. calcular_daño()**

```python
daño = calcular_daño(
    atacante, movimiento, defensor, k=0.5, metadata=None
)
```

Retorna daño según fórmula:
- `Damage = (Atk/Def) × Power - Speed_Def × K`
- Con multiplicadores tipo y STAB

No necesitas llamarla directamente (ejecutar_ataque lo hace).

---

## 📌 METADATA: CÓMO DEBUGGEAR

La variable `metadata` es tu mejor amiga para ver qué está pasando:

```python
# Ejecutar ataque
daño, msg = ejecutar_ataque(atacante, mov, defensor, metadata=metadata)

# Ver qué pasó paso a paso
for paso, valor in metadata.items():
    print(f"{paso}: {valor}")

# Salida:
# paso_1: Validaciones OK
# paso_4: Acierto OK
# precision: 100
# calculo_daño: {...}
# efectividad: poco
# daño_aplicado: 45
# paso_final: Ataque completado
```

---

## 🎮 CONSTANTES CONFIGURABLES

En la cabecera de `calculos.py`:

```python
K_DAMAGE = 0.5              # Factor en fórmula de daño (modificable)
STAB_MULTIPLIER = 1.5       # Multiplicador por mismo tipo
DAMAGE_RESIDUAL_FRACTION = 16  # 1/16 de HP por estado
```

Si necesitas balancear, ajusta `K_DAMAGE`.

---

## ⚠️ CASOS EDGE

**¿Qué pasa si...?**

| Caso | Resultado |
|------|-----------|
| Atacante HP = 0 | Retorna (0, "está debilitado") |
| Defensor HP = 0 | Retorna (0, "ya está debilitado") |
| Movimiento precisión 0 | Siempre acierta |
| Tipo inmune | Daño = 0, mensaje de inmunidad |
| Ya tiene estado | Aplicar estado falla (no se sobrescribe) |
| Daño muy bajo | Mínimo 1 HP de daño |

---

## 🔗 PARA NICOLÁS (Frontend)

Yessly proporciona esta información:

```python
# Lo que recibes de ejecutar_ataque():
{
    "daño": 45,
    "mensaje": "Infernape usó Lanzallamas. No es muy eficaz... Hizo 45 de daño.",
    "efectividad": "poco",  # "super", "poco", "normal", "inmune"
    "pokemon_atacante": "Infernape",
    "pokemon_defensor": "Empoleon",
    "hp_actual_defensor": 145,
    "hp_maximo_defensor": 190,
    "estado_defensor": None,  # null si no hay, "quemado", "envenenado"
    "metadata": {...}  # Para debugging si falla algo
}
```

---

## ✅ CHECKLIST PARA IMPLEMENTACIÓN

- [x] Cálculo de daño funciona
- [x] Precisión/evasión probabilística
- [x] Quemadura y envenenamiento
- [x] Daño residual por estado
- [x] Movimientos de buffeo
- [x] Efectos secundarios (Llamarada)
- [x] Metadata para trazabilidad
- [x] Documentación completa
- [x] Código comentado

---

## 📞 PREGUNTAS FRECUENTES

**¿Por qué metadata en ejecutar_ataque?**
- Para debugging: si algo falla, ves exactamente dónde
- Para Nicolás: muestra al usuario qué pasó
- Para auditoría: registra decisiones de RNG

**¿Puedo cambiar K?**
- Sí. Si los daños son muy altos/bajos, ajusta K_DAMAGE
- Ejemplo: K=0.25 reduce daño velocidad; K=1.0 la aumenta

**¿Qué pasa con habilidades?**
- `aplicar_efecto_habilidad()` es placeholder
- Futuras mejoras (implementar en Fase 2)
- Climas se ignoran (como pidió Luis)

**¿Por qué algunos movimientos retornan daño=0?**
- Buffeos: modifican stats, no hacen daño
- Estados: aplican estado, no hacen daño
- Fallidos: precisión falló

---

## 🚀 PRÓXIMOS PASOS

1. **Brenis:** Integra `ejecutar_ataque()` en `ejecutar_movimiento.py`
2. **Brenis:** Llama `aplicar_daño_estado()` al final del turno
3. **Nicolás:** Usa `metadata` para mostrar información en frontend
4. **Equipo:** Prueba en batalla (Humano vs IA, IA vs IA)

---

## 📝 NOTAS FINALES DE YESSLY

• Código comentado línea por línea
• Metadata llena de trazas para debugging
• Estados solo: quemadura y envenenamiento (como pidió Luis)
• Movimientos de buffeo implementados
• Climas ignorados (como pidió Luis)
• Habilidades: placeholder para futuro
• Listo para producción

**¡Cualquier duda, me avisan!** 🎓

---

**Última revisión:** Yessly Poma de la Cruz  
**Fecha:** Mayo 27, 2026
