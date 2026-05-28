"""Enrutador de Inteligencia Artificial para el Orquestador.

Se encarga de leer la configuración global de la IA y derivar la toma de
decisiones al bot correspondiente.
"""

from typing import Any, Dict
import copy


def _get_ia_config_safe() -> Dict[str, Any]:
    """Intenta obtener la config global de IA desde ambas rutas de módulo.

    api.py importa via 'backend.src.orquestador.ia_level' mientras que
    este archivo vive en 'src.orquestador'. Python los trata como módulos
    distintos con globals separados. Intentamos ambas rutas.
    """
    config: Dict[str, Any] = {}
    # Ruta 1: como lo importa ia_router (src.xxx)
    try:
        from src.orquestador.ia_level import get_ia_config
        config = get_ia_config()
        if config.get("level") is not None:
            return config
    except Exception:
        pass
    # Ruta 2: como lo importa api.py (backend.src.xxx)
    try:
        from backend.src.orquestador.ia_level import get_ia_config as get_cfg2
        config2 = get_cfg2()
        if config2.get("level") is not None:
            return config2
    except Exception:
        pass
    return config


def decidir_accion_ia(player_ia_dict: Dict[str, Any], player_humano_dict: Dict[str, Any]) -> Dict[str, str]:
    """Consulta el nivel de IA y pide al bot correspondiente que decida su jugada."""
    
    # --- Resolver nivel de IA ---
    # FUENTE PRIMARIA: el dict del jugador IA siempre trae 'nivel' correcto
    # (viene de Player.to_dict() que lo serializa directamente del objeto).
    # Esto evita el bug de módulos duplicados (backend.src vs src).
    nivel_from_dict = player_ia_dict.get("nivel")
    
    # FUENTE SECUNDARIA: config global (puede fallar por dual-module)
    config = _get_ia_config_safe()
    nivel_from_config = config.get("level")
    
    nivel = nivel_from_dict or nivel_from_config or "FACIL"
    nivel = str(nivel).upper()
    
    profundidad = player_ia_dict.get("profundidad") or config.get("profundidad") or 1
    
    print(f"[IA Router] nivel_from_dict={nivel_from_dict}, nivel_from_config={nivel_from_config} → nivel={nivel}")
    print(f"[IA Router] profundidad={profundidad}")
    
    decision_bruta = None
    
    # Trabajamos con copias profundas para evitar que los bots muten el estado real
    ia_copy = copy.deepcopy(player_ia_dict)
    humano_copy = copy.deepcopy(player_humano_dict)

    try:
        if nivel == "FACIL":
            # Llamada al Bot 1 (Aleatorio)
            from src.bots.bot1 import ejecutar_IA_Aleatoria
            # Bot1 ya devuelve {"tipo": "ataque", "valor": "NombreMovimiento"}
            resultado = ejecutar_IA_Aleatoria(ia_copy, humano_copy)
            print(f"[IA Router] Bot1 devolvió: {resultado}")
            decision_bruta = resultado
            
        elif nivel == "MEDIO":
            # Llamada al Bot 2 (Minimax con Heurística)
            from src.bots.bot2 import ejecutar_IA_heuristica
            profundidad_bot = int(profundidad)
            # Bot2 devuelve {"tipo": ..., "valor": ...}
            resultado = ejecutar_IA_heuristica(ia_copy, humano_copy, profundidad_bot)
            print(f"[IA Router] Bot2 devolvió: {resultado}")
            decision_bruta = resultado
            
        elif nivel == "DIFICIL":
            # Cuando Diego pase el bot3, se importa y se ejecuta aquí.
            # from src.bots.bot3 import ejecutar_IA_dificil
            # pesos = [config.get(f"peso{i}", 0.25) for i in range(1, 5)]
            # decision_bruta = ejecutar_IA_dificil(ia_copy, humano_copy, pesos)
            decision_bruta = {"tipo": "ataque", "valor": "Terremoto"}
            
    except Exception as e:
        import traceback
        print(f"[IA Router] ❌ Error en la ejecución del bot (nivel={nivel}): {e}")
        traceback.print_exc()
        decision_bruta = {"tipo": "ataque", "valor": "Terremoto"}

    # --- Normalizador de Salida ---
    # Garantiza que el retorno sea siempre {"tipo": ..., "valor": ...}
    if isinstance(decision_bruta, dict):
        tipo = decision_bruta.get("tipo", "ataque")
        
        # Si el bot devuelve "move" en lugar de "valor" (compatibilidad)
        if "move" in decision_bruta:
            valor = str(decision_bruta["move"])
            print(f"[IA Router] Normalizado (move): tipo={tipo}, valor={valor}")
            return {"tipo": tipo, "valor": valor}
            
        # Si el bot devuelve "to_pokemon" en lugar de "valor"
        elif "to_pokemon" in decision_bruta:
            valor = str(decision_bruta["to_pokemon"])
            print(f"[IA Router] Normalizado (to_pokemon): tipo={tipo}, valor={valor}")
            return {"tipo": tipo, "valor": valor}
            
        # Si ya viene perfecto
        elif "valor" in decision_bruta:
            valor = str(decision_bruta["valor"])
            print(f"[IA Router] Normalizado (valor): tipo={tipo}, valor={valor}")
            return {"tipo": tipo, "valor": valor}
        
        else:
            print(f"[IA Router] ⚠️ decision_bruta es dict pero sin clave 'valor'/'move'/'to_pokemon': {decision_bruta}")
            
    elif isinstance(decision_bruta, str):
        print(f"[IA Router] Normalizado (str): tipo=ataque, valor={decision_bruta}")
        return {"tipo": "ataque", "valor": decision_bruta}
    
    # Fallback si todo falla
    print(f"[IA Router] ⚠️ FALLBACK ACTIVADO. decision_bruta={decision_bruta}")
    return {"tipo": "ataque", "valor": "Terremoto"}