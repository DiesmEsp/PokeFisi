from pathlib import Path
import sys

sys.path.insert(0, str(Path('.').resolve()))
from api import app
from backend.src.pokemon import Pokemon
from backend.src.movimiento import Movimiento

pokemons = Pokemon.load_all_from_json('data/pokemon.json')
print('pokemons', len(pokemons))
print('first', pokemons[0].name)
