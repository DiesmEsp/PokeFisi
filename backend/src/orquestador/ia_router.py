"""Enrutador de Inteligencia Artificial para el Orquestador.

Se encarga de leer la configuración global de la IA y derivar la toma de
decisiones al bot correspondiente.
"""

from typing import Any, Dict
import copy
from src.orquestador.ia_level import get_ia_config

def decidir_accion_ia(player_ia_dict: Dict[str, Any], player_humano_dict: Dict[str, Any]) -> Dict[str, str]:
    """Consulta el nivel de IA y pide al bot correspondiente que decida su jugada."""
    
    config = get_ia_config()
    nivel = config.get("level", "FACIL")
    
    decision_bruta = None
    
    # Trabajamos con copias profundas para evitar que los bots muten el estado real
    ia_copy = copy.deepcopy(player_ia_dict)
    humano_copy = copy.deepcopy(player_humano_dict)

    try:
        if nivel == "FACIL":
            # Llamada al Bot 1 (Aleatorio)
            from src.bots.bot1 import ejecutar_IA_Aleatoria
            # El bot1 devuelve: {"move": {"nombre": "Placaje"}, "move_index": ...}
            resultado = ejecutar_IA_Aleatoria(ia_copy, humano_copy)
            move_obj = resultado.get("move", {})
            nombre_ataque = move_obj.get("nombre") or move_obj.get("name") or "Placaje"
            decision_bruta = {"tipo": "ataque", "valor": nombre_ataque}
            
        elif nivel == "MEDIO":
            # Llamada al Bot 2 (Minimax con Heurística)
            from src.bots.bot2 import ejecutar_IA_heuristica
            profundidad = config.get("profundidad", 1)
            # El bot2 devuelve la mejor acción (asumimos formato dict completo)
            resultado = ejecutar_IA_heuristica(ia_copy, humano_copy, profundidad)
            decision_bruta = resultado # Debe venir con "tipo" y "valor" (o "move"/"to_pokemon")
            
        elif nivel == "DIFICIL":
            # Cuando Diego pase el bot3, se importa y se ejecuta aquí.
            # from src.bots.bot3 import ejecutar_IA_dificil
            # pesos = [config.get(f"peso{i}", 0.25) for i in range(1, 5)]
            # decision_bruta = ejecutar_IA_dificil(ia_copy, humano_copy, pesos)
            decision_bruta = {"tipo": "ataque", "valor": "Terremoto"}
            
    except Exception as e:
        print(f"[IA Router] Error en la ejecución del bot: {e}")
        decision_bruta = {"tipo": "ataque", "valor": "Placaje"}

    # --- Normalizador de Salida ---
    # Garantiza que el retorno sea siempre {"tipo": ..., "valor": ...}
    if isinstance(decision_bruta, dict):
        tipo = decision_bruta.get("tipo", "ataque")
        
        # Si el bot devuelve "move" en lugar de "valor" (como se ve en bot2)
        if "move" in decision_bruta:
            return {"tipo": tipo, "valor": str(decision_bruta["move"])}
            
        # Si el bot devuelve "to_pokemon" en lugar de "valor"
        elif "to_pokemon" in decision_bruta:
            return {"tipo": tipo, "valor": str(decision_bruta["to_pokemon"])}
            
        # Si ya viene perfecto
        elif "valor" in decision_bruta:
            return {"tipo": tipo, "valor": str(decision_bruta["valor"])}
            
    elif isinstance(decision_bruta, str):
        return {"tipo": "ataque", "valor": decision_bruta}
    
    # Fallback si todo falla
    return {"tipo": "ataque", "valor": "Placaje"}