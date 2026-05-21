from pathlib import Path
import sys

sys.path.insert(0, str(Path('.').resolve()))
from api import app
from src.pokemon import Pokemon
from src.movimiento import Movimiento

pokemons = Pokemon.load_all_from_json('data/pokemon.json')
print('pokemons', len(pokemons))
print('first', pokemons[0].name)
