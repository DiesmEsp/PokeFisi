import { useState, useEffect } from 'react';
// IMPORTAMOS POKEMONDATA PARA BUSCAR LOS IDs DE LOS GRITOS
import { pokemonData, getCryUrl, getSpriteUrl } from '../data/DataPokemon';
import './ArenaBatalla.css';

function ArenaBatalla({ equipo, modoJuego, nombreJugador }) {
  const [mostrandoIntro, setMostrandoIntro] = useState(true);
  const [mensaje, setMensaje] = useState("");
  const [keyMensaje, setKeyMensaje] = useState(0); 
  const [menuActivo, setMenuActivo] = useState('principal'); 
  const [estadoServidor, setEstadoServidor] = useState(null);
  const [animandoRetirada, setAnimandoRetirada] = useState(false);
  
  // NUEVO: Seguro para no spamear botones mientras el servidor piensa
  const [bloqueado, setBloqueado] = useState(false);

  const entrenador = nombreJugador ? nombreJugador : "Player";

  // --- 1. CONEXIÓN AL BACKEND ---
  useEffect(() => {
    fetch("http://127.0.0.1:8000/state/teams")
      .then(res => res.json())
      .then(data => {
        if (data.teams && data.teams.equipo_1) {
          setEstadoServidor({ type: "team_update", teams: data.teams });
        }
      })
      .catch(e => console.error("Error obteniendo estado inicial:", e));

    const ws = new WebSocket("ws://127.0.0.1:8000/ws/teams");
    ws.onopen = () => console.log("¡Arena conectada al servidor de batalla en vivo!");
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === "team_update") {
        setEstadoServidor(data); 
      }
    };

    return () => ws.close();
  }, []);

  // --- VARIABLES SEGURAS ---
  const equipoJugador = estadoServidor?.teams?.equipo_1 || [];
  const equipoEnemigo = estadoServidor?.teams?.equipo_2 || [];
  const miPokemon = equipoJugador[0];
  const enemigo = equipoEnemigo[0];

  const nombreAtacanteAPI = modoJuego === 'ia_vs_ia' ? 'Maestro Cansaya' : entrenador;
  const nombreRivalAPI = modoJuego === 'ia_vs_ia' ? 'Entrenador Segovia' : 'IA_Oponente';
  const nombreRivalMostrar = modoJuego === 'ia_vs_ia' ? 'Entrenador Segovia' : 'Maestro Yanfri';

  // --- BUSCADOR DE IDs PARA LOS GRITOS ---
  const getIdByName = (nombre) => {
    const pk = pokemonData.find(p => p.name.toLowerCase() === nombre.toLowerCase());
    return pk ? pk.id : 1; // Si no lo encuentra, usa Bulbasaur por defecto
  };

  const reproducirGritoUrl = (idUrl) => {
    const audio = new Audio(getCryUrl(idUrl));
    audio.volume = 0.15; 
    audio.play().catch(e => console.log("Audio bloqueado:", e));
  };

  // --- 2. INTRODUCCIÓN CON GRITOS ARREGLADOS ---
  useEffect(() => {
    if (miPokemon && enemigo && mostrandoIntro) {
      const timer = setTimeout(() => {
        setMostrandoIntro(false);
        mostrarMensaje(`¡${nombreRivalMostrar} envía a ${enemigo.name}! ¿Qué hará ${miPokemon.name}?`);
        
        reproducirGritoUrl(getIdByName(enemigo.name));
        setTimeout(() => {
          reproducirGritoUrl(getIdByName(miPokemon.name));
        }, 800);
      }, 2500);
      return () => clearTimeout(timer);
    }
  }, [miPokemon, enemigo, mostrandoIntro, modoJuego]);

  // --- FUNCIONES AUXILIARES ---
  const hacerClic = (accion) => {
    if (bloqueado) return; // Si está bloqueado, el botón no hace nada
    const audio = new Audio('/PokemonAButton.mp3');
    audio.volume = 0.2;
    audio.play().catch(e => console.log(e));
    if (accion) accion();
  };

  const mostrarMensaje = (texto) => {
    setMensaje(texto);
    setKeyMensaje(prev => prev + 1); 
  };

  const cancelarAtaque = () => setMenuActivo('principal');

  // --- ATAQUE REAL CON CONEXIÓN AL BACKEND ---
  const simularAtaque = async (nombreAtaque) => {
    setBloqueado(true); // Bloqueamos la interfaz
    setMenuActivo('principal');

    try {
      const res = await fetch("http://127.0.0.1:8000/set/moves", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          move: nombreAtaque,
          player: nombreAtacanteAPI,
          target: nombreRivalAPI
        })
      });
      
      const data = await res.json();

      // Si el orquestador nos manda un mensaje de daño ("Daño: 68", "Es súper efectivo", etc), lo mostramos
      if (data.resultado_turno && data.resultado_turno.mensaje) {
        mostrarMensaje(data.resultado_turno.mensaje);
      } else {
        mostrarMensaje(`¡${miPokemon.name} usó ${nombreAtaque}!`);
      }

      // Desbloqueamos después de 2.5 segundos para dar tiempo a leer el mensaje y ver bajar la vida
      setTimeout(() => setBloqueado(false), 2500);

    } catch (e) {
      console.error("Error enviando ataque:", e);
      mostrarMensaje("Hubo un error de conexión con el árbitro.");
      setBloqueado(false);
    }
  };

  // --- CAMBIO DE POKÉMON REAL ---
  const manejarCambioPokemon = async (index) => {
    if (index === 0) {
      mostrarMensaje(`¡${miPokemon.name} ya está en combate!`);
      return;
    } else if (equipoJugador[index].current_hp === 0) {
      mostrarMensaje(`¡${equipoJugador[index].name} no tiene energías para luchar!`);
      return;
    } 

    setBloqueado(true);
    setMenuActivo('principal'); 
    mostrarMensaje(`¡${entrenador}: Regresa ${miPokemon.name}! ¡Ve, ${equipoJugador[index].name}!`);
    setAnimandoRetirada(true);

    try {
      // AHORA SÍ LE AVISAMOS AL SERVIDOR DEL CAMBIO
      await fetch("http://127.0.0.1:8000/set/changes", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          player: nombreAtacanteAPI,
          to_pokemon: equipoJugador[index].name
        })
      });

      setTimeout(() => {
        setAnimandoRetirada(false);
        setBloqueado(false);
        reproducirGritoUrl(getIdByName(equipoJugador[index].name));
      }, 1200);

    } catch (e) {
      console.error("Error al cambiar:", e);
      setAnimandoRetirada(false);
      setBloqueado(false);
    }
  };

  const getSpriteSeguro = (poke, vista) => {
    if (poke.sprite_urls && poke.sprite_urls[vista]) return poke.sprite_urls[vista];
    const nombreLimpio = poke.name.toLowerCase();
    if (vista === 'back') return `https://img.pokemondb.net/sprites/black-white/anim/back-normal/${nombreLimpio}.gif`;
    return `https://img.pokemondb.net/sprites/black-white/anim/normal/${nombreLimpio}.gif`;
  };

  if (!estadoServidor || equipoJugador.length === 0 || equipoEnemigo.length === 0) {
    return <div style={{ color: 'white', textAlign: 'center', marginTop: '20vh', fontFamily: "'Press Start 2P', cursive" }}>Sincronizando con el estadio...</div>;
  }

  // --- MATEMÁTICAS DE VIDA ---
  const hpJugadorPct = Math.max(0, (miPokemon.current_hp / miPokemon.stats.hp) * 100);
  const hpEnemigoPct = Math.max(0, (enemigo.current_hp / enemigo.stats.hp) * 100);
  const getColorHp = (pct) => pct > 50 ? '#4ade80' : pct > 20 ? '#facc15' : '#ef4444';

  return (
    <div className="arena-container">
      {mostrandoIntro && (
        <div className="intro-batalla">
          <img src="/Pokeball-batalla.png" alt="Pokebola" className="pokebola-giratoria" />
        </div>
      )}

      {!mostrandoIntro && (
        <div className="interfaz-batalla">
          
          <div className="hud-enemigo">
            <div className="info-basica">
              <span className="nombre">{enemigo.name}</span>
              <span className="nivel">Lv. {enemigo.level || 50}</span>
            </div>
            <div className="barra-hp-contenedor">
              <div className="etiqueta-hp">HP</div>
              <div className="barra-fondo">
                {/* LA BARRA AHORA TIENE HEIGHT: 100% PARA QUE NO SE VUELVA INVISIBLE */}
                <div className="barra-salud" style={{ width: `${hpEnemigoPct}%`, height: '100%', backgroundColor: getColorHp(hpEnemigoPct), transition: 'width 0.5s, background-color 0.5s' }}></div>
              </div>
            </div>
          </div>

          <div className="hud-jugador">
            <div className="info-basica">
              <span className="nombre">{miPokemon.name}</span>
              <span className="nivel">Lv. {miPokemon.level || 50}</span>
            </div>
            <div className="barra-hp-contenedor">
              <div className="etiqueta-hp">HP</div>
              <div className="barra-fondo">
                <div className="barra-salud" style={{ width: `${hpJugadorPct}%`, height: '100%', backgroundColor: getColorHp(hpJugadorPct), transition: 'width 0.5s, background-color 0.5s' }}></div>
              </div>
            </div>
            <div className="hp-numerico">
              {miPokemon.current_hp} / {miPokemon.stats.hp}
            </div>
          </div>

          <img src={getSpriteSeguro(enemigo, 'front')} alt={enemigo.name} className="sprite-batalla enemigo" />
          <img 
            src={getSpriteSeguro(miPokemon, 'back')} 
            alt={miPokemon.name} 
            className={`sprite-batalla jugador ${animandoRetirada ? 'animacion-retirada' : 'animacion-entrada'}`} 
          />

          <div className="panel-inferior">
            <div className="indicador-equipo">
              {equipoJugador.map((poke, index) => (
                <img key={index} src="/Pokeball-batalla.png" alt="poke" className="icono-pokebola-mini" style={{ opacity: poke.current_hp > 0 ? 1 : 0.3 }} />
              ))}
            </div>

            {mensaje && (
              <div key={keyMensaje} className="caja-texto animacion-desvanecer">
                <p>{mensaje}</p>
              </div>
            )}

            <div className="seccion-derecha">
              {menuActivo !== 'equipo' && (
                <div className="menu-acciones">
                  {menuActivo === 'principal' && (
                    <>
                      <button className="btn-hex btn-luchar" style={{ opacity: bloqueado ? 0.5 : 1 }} onClick={() => hacerClic(() => setMenuActivo('ataques'))}>
                        <img src={getSpriteSeguro(miPokemon, 'front')} className="mini-sprite-btn" />
                        Luchar
                      </button>
                      <button className="btn-hex btn-mochila" style={{ opacity: bloqueado ? 0.5 : 1 }} onClick={() => hacerClic(() => mostrarMensaje("No es el momento de usar la mochila."))}>Mochila</button>
                      <button className="btn-hex btn-pokemon" style={{ opacity: bloqueado ? 0.5 : 1 }} onClick={() => hacerClic(() => setMenuActivo('equipo'))}>Pokémon</button>
                      <button className="btn-hex btn-huir" style={{ opacity: bloqueado ? 0.5 : 1 }} onClick={() => hacerClic(() => mostrarMensaje("¡No puedes huir de un combate de entrenador!"))}>Huir</button>
                    </>
                  )}

                  {menuActivo === 'ataques' && (
                    <>
                      {miPokemon.moves && miPokemon.moves.map((ataque, i) => {
                        const estilos = [
                          { top: '0', left: '0' },
                          { top: '0', right: '0' },
                          { top: '65px', left: '0' },
                          { top: '65px', right: '0' }
                        ];
                        return (
                          <button 
                            key={i} 
                            className="btn-hex btn-ataque" 
                            onClick={() => hacerClic(() => simularAtaque(ataque.nombre))} 
                            style={{...estilos[i], display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center'}}
                          >
                            <span style={{fontSize: '0.8rem', marginBottom: '2px'}}>{ataque.nombre}</span>
                            <span style={{fontSize: '0.5rem', color: '#fbbf24'}}>{ataque.tipo} {ataque.potencia ? `| Pwr: ${ataque.potencia}` : ''}</span>
                          </button>
                        );
                      })}
                      <button className="btn-hex btn-cancelar" style={{ top: '130px', left: '125px' }} onClick={() => hacerClic(cancelarAtaque)}>Volver</button>
                    </>
                  )}
                </div>
              )}

              {menuActivo === 'equipo' && (
                <div className="menu-equipo">
                  <h3 className="titulo-equipo-mini">Elige un Pokémon</h3>
                  <div className="grilla-equipo-mini">
                    {equipoJugador.map((poke, index) => (
                      <button 
                        key={index} 
                        className={`tarjeta-poke-mini ${index === 0 ? 'activo' : ''}`}
                        onClick={() => hacerClic(() => manejarCambioPokemon(index))}
                        disabled={poke.current_hp === 0 || bloqueado}
                        style={{ opacity: poke.current_hp === 0 ? 0.5 : 1 }}
                      >
                        <img src={getSpriteSeguro(poke, 'front')} alt={poke.name} />
                        <div className="datos-poke-mini">
                          <span className="nom">{poke.name}</span>
                          <span className="hp">HP: {poke.current_hp}/{poke.stats.hp}</span>
                        </div>
                      </button>
                    ))}
                  </div>
                  <button className="btn-cancelar-equipo" onClick={() => hacerClic(cancelarAtaque)}>
                    Cancelar
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ArenaBatalla;