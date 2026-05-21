# PokeFisi

Proyecto base para un fangame Pokémon. Este repositorio contiene:

- `main.py`: demo interactivo en consola
- `api.py`: servidor REST para consultar pokémones y movimientos
- `tests/`: lógica principal de pokémon, movimientos y sprites
- `data/`: base de datos JSON (`pokemon.json` y `moves.json`)
- `requirements.txt`: dependencias para ejecutar la API

## Endpoints disponibles

Arranca el servidor con:

```bash
pip install -r requirements.txt
uvicorn api:app --reload
```

Luego abre la documentación en:

```text
http://127.0.0.1:8000/docs
```

Endpoints principales:

- `GET /pokemons`
- `GET /pokemons/{nombre}`
- `GET /pokemons/{nombre}/stats`
- `GET /pokemons/{nombre}/moves`
- `GET /pokemons/{nombre}/sprites`
- `GET /pokemons/{nombre}/abilities`
- `GET /moves`
- `GET /moves/{move_id}`
- `GET /abilities`

## Notas

- `api.py` carga los datos de `data/pokemon.json` y `data/moves.json`.
- El equipo puede usar estos endpoints para construir cliente, frontend o pruebas.
