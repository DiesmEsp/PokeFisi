"""API REST para PokeFisi.

Este archivo expone endpoints HTTP que los desarrolladores pueden usar para
listar pokémones, consultar sus stats, movimientos, sprites y obtener datos de
movimientos.

Uso:
    pip install -r requirements.txt
    uvicorn api:app --reload

Después, visita http://127.0.0.1:8000/docs para la documentación automática.
"""

from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException

from backend.src.movimiento import Movimiento
from backend.src.pokemon import Pokemon

app = FastAPI(
    title="PokeFisi API",
    description="API simple para el proyecto PokeFisi. Entrega datos de pokémones, movimientos y sprites.",
    version="1.0.0",
)

# Carga inicial de datos desde la carpeta `data/`.
POKEMONS: List[Pokemon] = Pokemon.load_all_from_json("data/pokemon.json")
MOVES: List[Movimiento] = Movimiento.load_all_from_json("data/moves.json")


def _find_pokemon_by_name(nombre: str) -> Optional[Pokemon]:
    lower_name = nombre.strip().lower()
    for pokemon in POKEMONS:
        if pokemon.name.lower() == lower_name:
            return pokemon
    return None


def _find_move_by_id(move_id: int) -> Optional[Movimiento]:
    for move in MOVES:
        if move.id == move_id:
            return move
    return None


def _serialize_pokemon(pokemon: Pokemon, include_moves: bool = False) -> Dict:
    """Convierte un objeto Pokemon en un diccionario JSON serializable."""
    result = pokemon.to_dict()
    if include_moves:
        pokemon.resolve_moves(MOVES)
        result["moves"] = [move.to_dict() for move in pokemon.moves]
    return result


@app.get("/pokemons", summary="Listar pokémones")
async def list_pokemons() -> List[Dict]:
    """Devuelve una lista de pokémones con datos básicos."""
    return [
        {
            "name": pokemon.name,
            "level": pokemon.level,
            "types": pokemon.types,
            "gender": pokemon.gender,
            "genderless": pokemon.genderless,
            "state": pokemon.state,
            "move_ids": pokemon.move_ids,
        }
        for pokemon in POKEMONS
    ]


@app.get("/pokemons/{nombre}", summary="Obtener pokémon por nombre")
async def get_pokemon(nombre: str) -> Dict:
    """Devuelve todos los datos del pokémon especificado."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokémon no encontrado")
    return _serialize_pokemon(pokemon, include_moves=True)


@app.get("/pokemons/{nombre}/stats", summary="Obtener stats del pokémon")
async def get_pokemon_stats(nombre: str) -> Dict:
    """Devuelve solo los stats del pokémon."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokémon no encontrado")
    return {
        "name": pokemon.name,
        "stats": pokemon.stats,
        "current_hp": pokemon.current_hp,
    }


@app.get("/pokemons/{nombre}/moves", summary="Obtener movimientos del pokémon")
async def get_pokemon_moves(nombre: str) -> Dict:
    """Devuelve los movimientos asignados al pokémon."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokémon no encontrado")
    pokemon.resolve_moves(MOVES)
    return {
        "name": pokemon.name,
        "moves": [move.to_dict() for move in pokemon.moves],
    }


@app.get("/pokemons/{nombre}/sprites", summary="Obtener sprites del pokémon")
async def get_pokemon_sprites(nombre: str) -> Dict:
    """Devuelve las URLs de sprites de Generación 5 para el pokémon."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokémon no encontrado")
    pokemon.load_sprite_urls()
    return {
        "name": pokemon.name,
        "sprites": pokemon.sprite_urls,
    }


@app.get("/pokemons/{nombre}/abilities", summary="Obtener habilidades del pokémon")
async def get_pokemon_abilities(nombre: str) -> Dict:
    """Devuelve la lista de habilidades del pokémon."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokémon no encontrado")
    return {
        "name": pokemon.name,
        "abilities": pokemon.abilities,
    }


@app.get("/moves", summary="Listar movimientos")
async def list_moves() -> List[Dict]:
    """Devuelve todos los movimientos disponibles."""
    return [move.to_dict() for move in MOVES]


@app.get("/moves/{move_id}", summary="Obtener movimiento por ID")
async def get_move(move_id: int) -> Dict:
    """Devuelve un movimiento por su ID."""
    move = _find_move_by_id(move_id)
    if move is None:
        raise HTTPException(status_code=404, detail="Movimiento no encontrado")
    return move.to_dict()


@app.get("/abilities", summary="Listar habilidades únicas")
async def list_abilities() -> Dict:
    """Devuelve todas las habilidades únicas encontradas en el JSON de pokémones."""
    unique = sorted({ability for pokemon in POKEMONS for ability in pokemon.abilities})
    return {"abilities": unique}
