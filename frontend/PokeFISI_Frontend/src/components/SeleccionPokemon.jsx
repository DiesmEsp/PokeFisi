import { useState } from 'react';
import { pokemonData, getSpriteUrl } from '../data/DataPokemon'; 
import './SeleccionPokemon.css';

function SeleccionPokemon({ onVolver, onBatallaLista }) {
  const [equipo, setEquipo] = useState([]);
  const [hoveredPoke, setHoveredPoke] = useState(null); // Para mostrar el Pokémon en grande

  const manejarSeleccion = (poke) => {
    // Si ya está en el equipo, lo quitamos
    const sonido = new Audio('/clic.mp3');
    sonido.volume = 0.5; // Al 50% de volumen para que no aturda
    sonido.play().catch(error => console.log("Sonido bloqueado", error));
    
    if (equipo.some(p => p.id === poke.id)) {
      setEquipo(equipo.filter(p => p.id !== poke.id));
      return;
    }
    // Si no está y hay espacio, lo agregamos
    if (equipo.length < 4) {
      setEquipo([...equipo, poke]);
    }
  };

  // Pokémon que se mostrará en el centro (el que tiene el mouse encima, o el último seleccionado)
  const pokemonDestacado = hoveredPoke || equipo[equipo.length - 1] || pokemonData[0];

  return (
    <div className="seleccion-container">
      
      {/* PANEL SUPERIOR IZQUIERDO: Tu equipo */}
      <div className="panel-equipo">
        <h3>Tu Equipo ({equipo.length}/4)</h3>
        <div className="slots-equipo">
          {[0, 1, 2, 3].map((index) => {
            const poke = equipo[index];
            return (
              <div key={index} className="slot">
                {poke ? (
                  <>
                    <img src={getSpriteUrl(poke.id, 'front')} alt={poke.name} />
                    <span>{poke.name}</span>
                  </>
                ) : (
                  <span className="vacio">Vacío</span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* CENTRO: El Pokémon destacado en grande */}
      <div className="panel-destacado">
        <img 
          src={getSpriteUrl(pokemonDestacado.id, 'front')} 
          alt={pokemonDestacado.name} 
          className="sprite-gigante"
        />
        <div className="info-destacado">
          <h2>{pokemonDestacado.name}</h2>
          <p>Tipos: {pokemonDestacado.types.join(' / ')}</p>
        </div>
      </div>

      {/* PANEL INFERIOR: La grilla para elegir */}
      <div className="panel-grilla">
        <div className="grilla-pokemon">
          {pokemonData.map((poke) => {
            const estaSeleccionado = equipo.some(p => p.id === poke.id);
            return (
              <button 
                key={poke.id} 
                className={`tarjeta-poke ${estaSeleccionado ? 'elegido' : ''}`}
                onClick={() => manejarSeleccion(poke)}
                onMouseEnter={() => setHoveredPoke(poke)}
                onMouseLeave={() => setHoveredPoke(null)}
              >
                <img src={getSpriteUrl(poke.id, 'front')} alt={poke.name} />
              </button>
            );
          })}
        </div>
      </div>

      {/* NAVEGACIÓN */}
      <div className="navegacion-seleccion">
        <button className="btn-volver" onClick={onVolver}>&lt; Volver</button>
        {equipo.length === 4 && (
          <button className="btn-pelear flip-animacion" onClick={() => onBatallaLista(equipo)}>
            ¡A la Batalla! &gt;
          </button>
        )}
      </div>

    </div>
  );
}

export default SeleccionPokemon;