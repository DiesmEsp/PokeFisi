import { useState, useEffect, useRef } from 'react';
import { pokemonData, getCryUrl } from '../data/DataPokemon';
import './ArenaBatalla.css';

function ArenaBatalla({ equipo, modoJuego, nombreJugador, audioInicial }) {
  const [mostrandoIntro, setMostrandoIntro] = useState(true);
  
  // --- ESTADOS DEL SERVIDOR ---
  const [estadoServidor, setEstadoServidor] = useState(null);
  
  // --- ESTADOS VISUALES (Las barras de vida) ---
  const [miPokemonVisual, setMiPokemonVisual] = useState(null);
  const [enemigoVisual, setEnemigoVisual] = useState(null);

  // --- ESTADOS DE LA INTERFAZ ---
  const [mensajeActual, setMensajeActual] = useState("");
  const [keyMensaje, setKeyMensaje] = useState(0); 
  const [menuActivo, setMenuActivo] = useState('principal'); 
  const [bloqueado, setBloqueado] = useState(false);
  const [resultadoBatalla, setResultadoBatalla] = useState(null); 

  // --- ANIMACIONES Y EFECTOS ---
  const [animandoRetiradaJugador, setAnimandoRetiradaJugador] = useState(false);
  const [animandoRetiradaEnemigo, setAnimandoRetiradaEnemigo] = useState(false);
  const [animandoAtaqueJugador, setAnimandoAtaqueJugador] = useState(false);
  const [animandoAtaqueEnemigo, setAnimandoAtaqueEnemigo] = useState(false);
  
  const [efectoStatJugador, setEfectoStatJugador] = useState("");
  const [efectoStatEnemigo, setEfectoStatEnemigo] = useState("");
  
  // NUEVO: Control de parpadeo por daño
  const [recibiendoDanoJugador, setRecibiendoDanoJugador] = useState(false);
  const [recibiendoDanoEnemigo, setRecibiendoDanoEnemigo] = useState(false);

  // --- SISTEMA DE TURNOS, LOGS Y COLA ---
  const [turnoActual, setTurnoActual] = useState(1);
  const [historialLogs, setHistorialLogs] = useState([]);
  const [mostrarLogs, setMostrarLogs] = useState(false);
  const [colaMensajes, setColaMensajes] = useState([]);
  const [procesandoCola, setProcesandoCola] = useState(false);
  
  const ultimoAtacante = useRef("");
  const bgmRef = useRef(null);
  const [musicaActiva, setMusicaActiva] = useState(true);

  const entrenador = nombreJugador ? nombreJugador : "Player";

  // --- FUNCIÓN DE EFECTOS SONOROS ---
  const reproducirEfecto = (archivo) => {
    const audio = new Audio(`/${archivo}`);
    audio.volume = 0.4; 
    audio.play().catch(e => console.log("Efecto bloqueado:", e));
  };

  // --- 0. CONTROLADOR DE MÚSICA ÉPICA ---
  useEffect(() => {
    let audio = audioInicial;
    if (!audio) {
      audio = new Audio('/pokemon-batalla-sound.mp3');
      audio.volume = 0.2;
      audio.play().catch(e => console.log("Audio bloqueado en Arena:", e));
    } else {
      audio.volume = 0.2; 
    }
    bgmRef.current = audio;
    setMusicaActiva(true); 

    const manejarBucle = () => {
      audio.currentTime = 3.3; 
      audio.play().catch(e => console.log("Bucle bloqueado:", e));
    };
    audio.addEventListener('ended', manejarBucle);

    return () => {
      audio.removeEventListener('ended', manejarBucle);
    };
  }, [audioInicial]);

  useEffect(() => {
    if (bgmRef.current) {
      if (musicaActiva && !resultadoBatalla) {
        if (bgmRef.current.paused) {
          bgmRef.current.play().catch(() => setMusicaActiva(false));
        }
      } else {
        bgmRef.current.pause();
      }
    }
  }, [musicaActiva, resultadoBatalla]);

  useEffect(() => {
    if (resultadoBatalla === 'victoria') {
      const vic = new Audio('/pokemon-victoria.mp3');
      vic.volume = 0.4;
      vic.play().catch(e => console.log(e));
    } else if (resultadoBatalla === 'derrota') {
      const def = new Audio('/pokemon-defeat.mp3');
      def.volume = 0.4;
      def.play().catch(e => console.log(e));
    }
  }, [resultadoBatalla]);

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
    ws.onopen = () => console.log("¡Arena conectada al servidor en vivo!");
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.type === "team_update") setEstadoServidor(data); 
    };
    return () => ws.close();
  }, []);

  const equipoJugadorAPI = estadoServidor?.teams?.equipo_1 || [];
  const equipoEnemigoAPI = estadoServidor?.teams?.equipo_2 || [];

  const nombreAtacanteAPI = modoJuego === 'ia_vs_ia' ? 'Maestro Cansaya' : entrenador;
  const nombreRivalAPI = modoJuego === 'ia_vs_ia' ? 'Entrenador Segovia' : 'IA_Oponente';
  const nombreRivalMostrar = modoJuego === 'ia_vs_ia' ? 'Entrenador Segovia' : 'Maestro Yanfri';

  // --- 2. SINCRONIZADOR INICIAL ---
  useEffect(() => {
    if (equipoJugadorAPI.length > 0 && equipoEnemigoAPI.length > 0 && !miPokemonVisual) {
      setMiPokemonVisual(equipoJugadorAPI[0]);
      setEnemigoVisual(equipoEnemigoAPI[0]);
    }
  }, [estadoServidor]); // eslint-disable-line

  const getIdByName = (nombre) => {
    const pk = pokemonData.find(p => p.name.toLowerCase() === nombre.toLowerCase());
    return pk ? pk.id : 1;
  };

  const reproducirGrito = (idUrl, ralentizar = false) => {
    const audio = new Audio(getCryUrl(idUrl));
    audio.volume = 0.2; 
    if (ralentizar) audio.playbackRate = 0.65; 
    audio.play().catch(e => console.log("Audio bloqueado:", e));
  };

  useEffect(() => {
    if (miPokemonVisual && enemigoVisual && mostrandoIntro) {
      const timer = setTimeout(() => {
        setMostrandoIntro(false);
        mostrarMensajeRapido(`¡${nombreRivalMostrar} envía a ${enemigoVisual.name}! ¿Qué hará ${miPokemonVisual.name}?`);
        reproducirGrito(getIdByName(enemigoVisual.name));
        setTimeout(() => reproducirGrito(getIdByName(miPokemonVisual.name)), 800);
      }, 2500);
      return () => clearTimeout(timer);
    }
  }, [miPokemonVisual, enemigoVisual, mostrandoIntro, modoJuego, nombreRivalMostrar]);

  // --- 4. PROCESADOR DE LA COLA (EL CEREBRO MATEMÁTICO Y DE EFECTOS) ---
  useEffect(() => {
    if (colaMensajes.length > 0 && !procesandoCola && miPokemonVisual && enemigoVisual) {
      setProcesandoCola(true);
      const textoActual = colaMensajes[0];
      mostrarMensajeRapido(textoActual);

      const tLower = textoActual.toLowerCase();

      // A) DETECCIÓN DE ATAQUE
      if (tLower.includes("usó ")) {
        let esMio = false;
        if (miPokemonVisual.name === enemigoVisual.name) {
          if (tLower.includes("tu ") || tLower.includes(nombreAtacanteAPI.toLowerCase())) esMio = true;
          else esMio = false;
        } else {
          esMio = tLower.includes(miPokemonVisual.name.toLowerCase());
        }

        if (esMio) {
          ultimoAtacante.current = "jugador";
          setAnimandoAtaqueJugador(true);
          setTimeout(() => setAnimandoAtaqueJugador(false), 500);
        } else {
          ultimoAtacante.current = "enemigo";
          setAnimandoAtaqueEnemigo(true);
          setTimeout(() => setAnimandoAtaqueEnemigo(false), 500);
        }
      }

      // 🔥 B) LECTOR DE DAÑO MATEMÁTICO, GOLPE Y ANIMACIÓN DE IMPACTO 🔥
      const matchDano = tLower.match(/hizo (\d+) de daño/);
      if (matchDano) {
        reproducirEfecto('normal-hit.wav');
        
        const cantidadDano = parseInt(matchDano[1], 10);
        if (ultimoAtacante.current === "jugador") {
          setEnemigoVisual(prev => ({...prev, current_hp: Math.max(0, prev.current_hp - cantidadDano)}));
          // Disparamos la animación de impacto en el enemigo
          setRecibiendoDanoEnemigo(true);
          setTimeout(() => setRecibiendoDanoEnemigo(false), 600);
        } else {
          setMiPokemonVisual(prev => ({...prev, current_hp: Math.max(0, prev.current_hp - cantidadDano)}));
          // Disparamos la animación de impacto en el jugador
          setRecibiendoDanoJugador(true);
          setTimeout(() => setRecibiendoDanoJugador(false), 600);
        }
      }

      // C) LECTOR DE EFICACIA (Sonidos Especiales)
      if (tLower.includes("muy efic")) {
        if (tLower.includes("no es")) reproducirEfecto('hit-not-very-effective.mp3');
        else reproducirEfecto('hit-super-effective.mp3');
      }

      // D) LECTOR DE ESTADÍSTICAS (Animaciones y Sonidos)
      if (tLower.includes("aumentó") || tLower.includes("subió") || tLower.includes("aumento")) {
        reproducirEfecto('up-stats.wav');
        let afectado = tLower.includes(enemigoVisual.name.toLowerCase()) ? "enemigo" : "jugador";
        if (miPokemonVisual.name === enemigoVisual.name) afectado = ultimoAtacante.current; 
        
        if (afectado === "jugador") {
          setEfectoStatJugador("brillo-azul");
          setTimeout(() => setEfectoStatJugador(""), 1200); 
        } else {
          setEfectoStatEnemigo("brillo-azul");
          setTimeout(() => setEfectoStatEnemigo(""), 1200);
        }
      }

      if (tLower.includes("disminuyó") || tLower.includes("bajó") || tLower.includes("disminuyo")) {
        reproducirEfecto('low-stats.wav');
        let afectado = tLower.includes(miPokemonVisual.name.toLowerCase()) ? "jugador" : "enemigo";
        if (miPokemonVisual.name === enemigoVisual.name) afectado = ultimoAtacante.current === "jugador" ? "enemigo" : "jugador"; 
        
        if (afectado === "jugador") {
          setEfectoStatJugador("brillo-rojo");
          setTimeout(() => setEfectoStatJugador(""), 1200);
        } else {
          setEfectoStatEnemigo("brillo-rojo");
          setTimeout(() => setEfectoStatEnemigo(""), 1200);
        }
      }

      // E) LECTOR DE CURACIÓN ("Descanso")
      if (tLower.includes("usó descanso")) {
        const healFactor = 0.3; 
        if (ultimoAtacante.current === "jugador") {
          setMiPokemonVisual(prev => {
            const cura = Math.max(1, Math.floor(prev.stats.hp * healFactor));
            return {...prev, current_hp: Math.min(prev.stats.hp, prev.current_hp + cura)};
          });
        } else {
          setEnemigoVisual(prev => {
            const cura = Math.max(1, Math.floor(prev.stats.hp * healFactor));
            return {...prev, current_hp: Math.min(prev.stats.hp, prev.current_hp + cura)};
          });
        }
      }

      const matchCura = tLower.match(/(?:recuperó|curó|restauró) (\d+)/);
      if (matchCura) {
        const cantidadCura = parseInt(matchCura[1], 10);
        if (ultimoAtacante.current === "jugador") {
          setMiPokemonVisual(prev => ({...prev, current_hp: Math.min(prev.stats.hp, prev.current_hp + cantidadCura)}));
        } else {
          setEnemigoVisual(prev => ({...prev, current_hp: Math.min(prev.stats.hp, prev.current_hp + cantidadCura)}));
        }
      }

      // F) ESTADOS ALTERADOS
      if (tLower.includes("sufre daño por")) {
        if (tLower.includes(miPokemonVisual.name.toLowerCase())) {
          setMiPokemonVisual(prev => {
            const danoEstado = Math.max(1, Math.floor(prev.stats.hp / 16));
            return {...prev, current_hp: Math.max(0, prev.current_hp - danoEstado)};
          });
        } else if (tLower.includes(enemigoVisual.name.toLowerCase())) {
          setEnemigoVisual(prev => {
            const danoEstado = Math.max(1, Math.floor(prev.stats.hp / 16));
            return {...prev, current_hp: Math.max(0, prev.current_hp - danoEstado)};
          });
        }
      }
      
      if ((tLower.includes("envenenad") || tLower.includes("envenenó")) && !tLower.includes("sufre daño")) {
        if (ultimoAtacante.current === "jugador") setEnemigoVisual(p => ({...p, state: 'envenenado'}));
        else setMiPokemonVisual(p => ({...p, state: 'envenenado'}));
      }
      if ((tLower.includes("quemad") || tLower.includes("quemó")) && !tLower.includes("sufre daño")) {
        if (ultimoAtacante.current === "jugador") setEnemigoVisual(p => ({...p, state: 'quemado'}));
        else setMiPokemonVisual(p => ({...p, state: 'quemado'}));
      }
      if (tLower.includes("paralizad") || tLower.includes("paralizó")) {
        if (ultimoAtacante.current === "jugador") setEnemigoVisual(p => ({...p, state: 'paralizado'}));
        else setMiPokemonVisual(p => ({...p, state: 'paralizado'}));
      }

      // G) Detección de Muerte
      if (tLower.includes("debilitado") || tLower.includes("fainted")) {
        if (tLower.includes(miPokemonVisual.name.toLowerCase())) {
          reproducirGrito(getIdByName(miPokemonVisual.name), true);
        } else if (tLower.includes(enemigoVisual.name.toLowerCase())) {
          reproducirGrito(getIdByName(enemigoVisual.name), true);
        }
      }

      // H) Detección de Cambio de Pokémon
      if (tLower.includes("cambió a") || tLower.includes("envía a") || tLower.includes("envió a") || tLower.includes("adelante,")) {
        const todosLosPokes = [...equipoJugadorAPI, ...equipoEnemigoAPI];
        const nuevoPoke = todosLosPokes.find(p => tLower.includes(p.name.toLowerCase()));
        
        if (nuevoPoke) {
          let esMioCambio = false;
          if (tLower.includes("adelante,") || tLower.includes(nombreAtacanteAPI.toLowerCase()) || tLower.includes("tu ")) {
            esMioCambio = true;
          } else if (tLower.includes("oponente") || tLower.includes(nombreRivalAPI.toLowerCase())) {
            esMioCambio = false;
          } else {
            esMioCambio = equipoJugadorAPI.some(p => p.name === nuevoPoke.name);
          }

          let hpCorregido = nuevoPoke.current_hp;
          colaMensajes.forEach(msg => {
            const lowerMsg = msg.toLowerCase();
            const match = lowerMsg.match(/hizo (\d+) de daño/);
            if (match) hpCorregido += parseInt(match[1], 10);
            if (lowerMsg.includes("sufre daño por")) hpCorregido += Math.max(1, Math.floor(nuevoPoke.stats.hp / 16));
            if (lowerMsg.includes("usó descanso")) hpCorregido -= Math.max(1, Math.floor(nuevoPoke.stats.hp * 0.3));
          });
          
          hpCorregido = Math.min(nuevoPoke.stats.hp, Math.max(0, hpCorregido));
          const pokeVisualCorregido = { ...nuevoPoke, current_hp: hpCorregido };

          if (esMioCambio) setAnimandoRetiradaJugador(true);
          else setAnimandoRetiradaEnemigo(true);

          setTimeout(() => {
            if (esMioCambio) {
              setMiPokemonVisual(pokeVisualCorregido);
              setAnimandoRetiradaJugador(false);
            } else {
              setEnemigoVisual(pokeVisualCorregido);
              setAnimandoRetiradaEnemigo(false);
            }
            reproducirGrito(getIdByName(pokeVisualCorregido.name));
          }, 1200);
        }
      }

      // Avanzar al siguiente mensaje
      setTimeout(() => {
        setColaMensajes(prev => {
          if (prev.length === 1) {
            setBloqueado(false); 
            setMiPokemonVisual(equipoJugadorAPI[0]);
            setEnemigoVisual(equipoEnemigoAPI[0]);
          }
          return prev.slice(1);
        });
        setProcesandoCola(false);
      }, 2500);
    }
  }, [colaMensajes, procesandoCola, miPokemonVisual, enemigoVisual, equipoJugadorAPI, equipoEnemigoAPI, nombreAtacanteAPI, nombreRivalAPI]);

  // --- 5. VIGILANTE DE MUERTE Y FIN DEL JUEGO ---
  useEffect(() => {
    if (mostrandoIntro || colaMensajes.length > 0 || procesandoCola || bloqueado || !estadoServidor || !miPokemonVisual || !enemigoVisual) return;

    const jugadorVivos = equipoJugadorAPI.filter(p => p.current_hp > 0);
    const enemigoVivos = equipoEnemigoAPI.filter(p => p.current_hp > 0);

    if (enemigoVivos.length === 0 && equipoEnemigoAPI.length > 0) {
      setResultadoBatalla('victoria');
      setMenuActivo('principal'); 
    } else if (jugadorVivos.length === 0 && equipoJugadorAPI.length > 0) {
      setResultadoBatalla('derrota');
      setMenuActivo('principal');
    } 
    else if (miPokemonVisual.current_hp === 0 && modoJuego !== 'ia_vs_ia') {
      setMenuActivo('equipo');
      mostrarMensajeRapido(`¡${miPokemonVisual.name} se ha debilitado! Elige a tu siguiente Pokémon.`);
    }
    else if (modoJuego === 'ia_vs_ia' && miPokemonVisual.current_hp > 0 && enemigoVisual.current_hp > 0) {
      pedirTurnoIA();
    }
  }, [miPokemonVisual, enemigoVisual, colaMensajes, procesandoCola, bloqueado, mostrandoIntro, equipoJugadorAPI, equipoEnemigoAPI, estadoServidor, modoJuego]);

  const pedirTurnoIA = async () => {
    setBloqueado(true);
    try {
      const res = await fetch("http://127.0.0.1:8000/set/next_turn_ia", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player: nombreAtacanteAPI, target: nombreRivalAPI })
      });
      const data = await res.json();
      procesarResultadoTurno(data.resultado_turno);
    } catch (e) {
      console.error("Error pidiendo turno IA:", e);
      setBloqueado(false);
    }
  };

  const hacerClic = (accion) => {
    if (bloqueado || resultadoBatalla) return; 
    const audio = new Audio('/PokemonAButton.mp3');
    audio.volume = 0.2;
    audio.play().catch(e => console.log(e));
    if (accion) accion();
  };

  const mostrarMensajeRapido = (texto) => {
    setMensajeActual(texto);
    setKeyMensaje(prev => prev + 1); 
  };

  const cancelarAtaque = () => {
    if (miPokemonVisual.current_hp > 0) setMenuActivo('principal');
  };

  const procesarResultadoTurno = (resultado_turno) => {
    if (resultado_turno && resultado_turno.mensajes && resultado_turno.mensajes.length > 0) {
      setHistorialLogs(prev => [...prev, `[Turno ${turnoActual}]`, ...resultado_turno.mensajes]);
      setColaMensajes(resultado_turno.mensajes);
      setTurnoActual(prev => prev + 1);
    } else {
      setBloqueado(false); 
    }
  };

  const simularAtaque = async (nombreAtaque) => {
    setBloqueado(true);
    setMenuActivo('principal');
    try {
      const res = await fetch("http://127.0.0.1:8000/set/moves", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ move: nombreAtaque, player: nombreAtacanteAPI, target: nombreRivalAPI })
      });
      const data = await res.json();
      procesarResultadoTurno(data.resultado_turno);
    } catch (e) {
      mostrarMensajeRapido("Hubo un error de conexión con el árbitro.");
      setBloqueado(false);
    }
  };

  const manejarCambioPokemon = async (index) => {
    if (index === 0) {
      mostrarMensajeRapido(`¡${miPokemonVisual.name} ya está en combate!`);
      return;
    } else if (equipoJugadorAPI[index].current_hp === 0) {
      mostrarMensajeRapido(`¡${equipoJugadorAPI[index].name} no tiene energías para luchar!`);
      return;
    } 

    setBloqueado(true);
    setMenuActivo('principal'); 

    try {
      const res = await fetch("http://127.0.0.1:8000/set/changes", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player: nombreAtacanteAPI, to_pokemon: equipoJugadorAPI[index].name, target: nombreRivalAPI })
      });
      const data = await res.json();
      procesarResultadoTurno(data.resultado_turno);
    } catch (e) {
      mostrarMensajeRapido("Hubo un error al intentar cambiar.");
      setBloqueado(false);
    }
  };

  const getSpriteSeguro = (poke, vista) => {
    if (!poke) return '';
    if (poke.sprite_urls && poke.sprite_urls[vista]) return poke.sprite_urls[vista];
    const nombreLimpio = poke.name.toLowerCase();
    if (vista === 'back') return `https://img.pokemondb.net/sprites/black-white/anim/back-normal/${nombreLimpio}.gif`;
    return `https://img.pokemondb.net/sprites/black-white/anim/normal/${nombreLimpio}.gif`;
  };

  const renderEstado = (poke) => {
    if (!poke) return null;
    const estadoActual = poke.state || poke.estado || poke.status || "ninguno";
    if (estadoActual === "ninguno" || !estadoActual) return null;
    const estLimpio = estadoActual.toLowerCase();
    const colores = { quemado: '#f97316', envenenado: '#a855f7', paralizado: '#eab308' };
    const labels = { quemado: 'BRN', envenenado: 'PSN', paralizado: 'PAR' };
    return (
      <span style={{ backgroundColor: colores[estLimpio] || '#64748b', color: 'white', fontSize: '0.5rem', padding: '2px 4px', borderRadius: '4px', marginLeft: '5px' }}>
        {labels[estLimpio] || estadoActual.toUpperCase()}
      </span>
    );
  };

  if (!estadoServidor || !miPokemonVisual || !enemigoVisual) {
    return <div style={{ color: 'white', textAlign: 'center', marginTop: '20vh', fontFamily: "'Press Start 2P', cursive" }}>Sincronizando con el estadio...</div>;
  }

  const hpJugadorPct = Math.max(0, (miPokemonVisual.current_hp / miPokemonVisual.stats.hp) * 100);
  const hpEnemigoPct = Math.max(0, (enemigoVisual.current_hp / enemigoVisual.stats.hp) * 100);
  const getColorHp = (pct) => pct > 50 ? '#4ade80' : pct > 20 ? '#facc15' : '#ef4444';

  return (
    <div className="arena-container">
      
      {resultadoBatalla && (
        <div style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 999, backgroundColor: 'rgba(0, 0, 0, 0.8)', display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', fontFamily: "'Press Start 2P', cursive", animation: 'fadeIn 1s ease-in-out' }}>
          <h1 style={{ color: resultadoBatalla === 'victoria' ? '#fbbf24' : '#ef4444', textShadow: '3px 3px 0 #000', fontSize: '3rem', marginBottom: '20px', textAlign: 'center' }}>
            {resultadoBatalla === 'victoria' ? '¡VICTORIA!' : '¡DERROTA!'}
          </h1>
          <p style={{ color: 'white', marginBottom: '40px', fontSize: '1rem', textShadow: '2px 2px 0 #000' }}>
            {resultadoBatalla === 'victoria' ? 'Has derrotado al equipo rival.' : 'Todos tus Pokémon se han debilitado.'}
          </p>
          <button style={{ padding: '15px 30px', backgroundColor: '#3b82f6', color: 'white', border: '4px solid white', borderRadius: '8px', fontFamily: "'Press Start 2P', cursive", fontSize: '1rem', cursor: 'pointer', boxShadow: '0px 4px 0px #1e3a8a' }} onClick={() => window.location.reload()}>
            Volver al Menú
          </button>
        </div>
      )}

      <div style={{ position: 'absolute', top: '10px', left: '10px', zIndex: 100, display: 'flex', gap: '10px' }}>
        <button 
          style={{ fontFamily: "'Press Start 2P', cursive", fontSize: '0.6rem', padding: '10px', backgroundColor: '#1e293b', color: '#fbbf24', border: '2px solid #fbbf24', borderRadius: '5px', cursor: 'pointer' }} 
          onClick={() => setMostrarLogs(!mostrarLogs)}
        >
          {mostrarLogs ? 'Ocultar Logs' : 'Historial'}
        </button>
        
        <button 
          style={{ fontFamily: "'Press Start 2P', cursive", fontSize: '0.8rem', padding: '10px', backgroundColor: '#1e293b', color: '#38bdf8', border: '2px solid #38bdf8', borderRadius: '5px', cursor: 'pointer' }} 
          onClick={() => setMusicaActiva(!musicaActiva)}
          title="Activar/Desactivar Música"
        >
          {musicaActiva ? '🔊' : '🔇'}
        </button>
      </div>

      {mostrarLogs && (
        <div style={{ position: 'absolute', top: '50px', left: '10px', zIndex: 100, backgroundColor: 'rgba(15, 23, 42, 0.9)', color: 'white', padding: '15px', borderRadius: '8px', border: '2px solid #38bdf8', width: '300px', height: '400px', overflowY: 'auto', fontFamily: "'Press Start 2P', cursive", fontSize: '0.55rem', lineHeight: '1.5' }}>
          <h3 style={{ marginBottom: '10px', color: '#38bdf8', textAlign: 'center' }}>Historial de Combate</h3>
          {historialLogs.length === 0 ? <p>No hay eventos aún.</p> : historialLogs.map((log, i) => (
            <p key={i} style={{ marginBottom: '5px', color: log.includes('Turno') ? '#fbbf24' : 'white' }}>{log}</p>
          ))}
        </div>
      )}

      <div style={{ position: 'absolute', top: '15px', right: '15px', zIndex: 90, color: 'white', fontFamily: "'Press Start 2P', cursive", fontSize: '0.8rem', textShadow: '2px 2px 0px #000' }}>
        Turno: {turnoActual}
      </div>

      {mostrandoIntro && (
        <div className="intro-batalla">
          <img src="/Pokeball-batalla.png" alt="Pokebola" className="pokebola-giratoria" />
        </div>
      )}

      {!mostrandoIntro && (
        <div className="interfaz-batalla">
          
          <div className="hud-enemigo">
            <div className="info-basica">
              <span className="nombre">{enemigoVisual.name} {renderEstado(enemigoVisual)}</span>
              <span className="nivel">Lv. {enemigoVisual.level || 50}</span>
            </div>
            <div className="barra-hp-contenedor">
              <div className="etiqueta-hp">HP</div>
              <div className="barra-fondo">
                <div className="barra-salud" style={{ width: `${hpEnemigoPct}%`, height: '100%', backgroundColor: getColorHp(hpEnemigoPct), transition: 'width 0.5s, background-color 0.5s' }}></div>
              </div>
            </div>
          </div>

          <div className="hud-jugador">
            <div className="info-basica">
              <span className="nombre">{miPokemonVisual.name} {renderEstado(miPokemonVisual)}</span>
              <span className="nivel">Lv. {miPokemonVisual.level || 50}</span>
            </div>
            <div className="barra-hp-contenedor">
              <div className="etiqueta-hp">HP</div>
              <div className="barra-fondo">
                <div className="barra-salud" style={{ width: `${hpJugadorPct}%`, height: '100%', backgroundColor: getColorHp(hpJugadorPct), transition: 'width 0.5s, background-color 0.5s' }}></div>
              </div>
            </div>
            <div className="hp-numerico">
              {miPokemonVisual.current_hp} / {miPokemonVisual.stats.hp}
            </div>
          </div>

          {/* 🔥 INYECCIÓN DE LAS CLASES DE PARPADEO Y ANIMACIÓN 🔥 */}
          <img 
            src={getSpriteSeguro(enemigoVisual, 'front')} 
            alt={enemigoVisual.name} 
            style={{ opacity: enemigoVisual.current_hp === 0 && !procesandoCola ? 0 : 1, transition: 'opacity 0.5s' }}
            className={`sprite-batalla enemigo ${animandoAtaqueEnemigo ? 'animacion-ataque' : ''} ${animandoRetiradaEnemigo ? 'animacion-retirada' : ''} ${efectoStatEnemigo} ${recibiendoDanoEnemigo ? 'animacion-dano' : ''}`} 
          />
          <img 
            src={getSpriteSeguro(miPokemonVisual, 'back')} 
            alt={miPokemonVisual.name} 
            style={{ opacity: miPokemonVisual.current_hp === 0 && !procesandoCola ? 0 : 1, transition: 'opacity 0.5s' }}
            className={`sprite-batalla jugador ${animandoAtaqueJugador ? 'animacion-ataque' : ''} ${animandoRetiradaJugador ? 'animacion-retirada' : ''} ${efectoStatJugador} ${recibiendoDanoJugador ? 'animacion-dano' : ''}`} 
          />

          <div className="panel-inferior">
            <div className="indicador-equipo">
              {equipoJugadorAPI.map((poke, index) => (
                <img key={index} src="/Pokeball-batalla.png" alt="poke" className="icono-pokebola-mini" style={{ opacity: poke.current_hp > 0 ? 1 : 0.3 }} />
              ))}
            </div>

            {mensajeActual && (
              <div key={keyMensaje} className="caja-texto animacion-desvanecer">
                <p>{mensajeActual}</p>
              </div>
            )}

            <div className="seccion-derecha">
              {modoJuego === 'ia_vs_ia' ? (
                <div className="menu-acciones" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center', backgroundColor: 'rgba(0,0,0,0.5)', borderRadius: '10px', padding: '20px' }}>
                  <h3 style={{ color: '#38bdf8', fontFamily: "'Press Start 2P', cursive", fontSize: '0.8rem', textAlign: 'center', marginBottom: '15px', lineHeight: '1.5' }}>
                    📡 MODO ESPECTADOR
                  </h3>
                  <p style={{ color: '#fbbf24', fontFamily: "'Press Start 2P', cursive", fontSize: '0.55rem', textAlign: 'center', lineHeight: '1.8' }}>
                    Las Inteligencias Artificiales están decidiendo sus movimientos...
                  </p>
                </div>
              ) : (
                <>
                  {menuActivo !== 'equipo' && (
                    <div className="menu-acciones">
                      {menuActivo === 'principal' && (
                        <>
                          <button className="btn-hex btn-luchar" style={{ opacity: bloqueado || resultadoBatalla ? 0.5 : 1 }} onClick={() => hacerClic(() => setMenuActivo('ataques'))}>
                            <img src={getSpriteSeguro(miPokemonVisual, 'front')} className="mini-sprite-btn" />
                            Luchar
                          </button>
                          <button className="btn-hex btn-mochila" style={{ opacity: bloqueado || resultadoBatalla ? 0.5 : 1 }} onClick={() => hacerClic(() => mostrarMensajeRapido("No es el momento de usar la mochila."))}>Mochila</button>
                          <button className="btn-hex btn-pokemon" style={{ opacity: bloqueado || resultadoBatalla ? 0.5 : 1 }} onClick={() => hacerClic(() => setMenuActivo('equipo'))}>Pokémon</button>
                          <button className="btn-hex btn-huir" style={{ opacity: bloqueado || resultadoBatalla ? 0.5 : 1 }} onClick={() => hacerClic(() => mostrarMensajeRapido("¡No puedes huir de un combate de entrenador!"))}>Huir</button>
                        </>
                      )}

                      {menuActivo === 'ataques' && (
                        <>
                          {miPokemonVisual.moves && miPokemonVisual.moves.map((ataque, i) => {
                            const estilos = [{ top: '0', left: '0' }, { top: '0', right: '0' }, { top: '65px', left: '0' }, { top: '65px', right: '0' }];
                            return (
                              <button 
                                key={i} className="btn-hex btn-ataque" 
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
                        {equipoJugadorAPI.map((poke, index) => (
                          <button 
                            key={index} 
                            className={`tarjeta-poke-mini ${poke.name === miPokemonVisual.name ? 'activo' : ''}`}
                            onClick={() => hacerClic(() => manejarCambioPokemon(index))}
                            disabled={poke.current_hp === 0 || (bloqueado && miPokemonVisual.current_hp > 0)}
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
                      <button 
                        className="btn-cancelar-equipo" 
                        onClick={() => hacerClic(cancelarAtaque)} 
                        disabled={miPokemonVisual.current_hp === 0 || resultadoBatalla}
                        style={{ opacity: miPokemonVisual.current_hp === 0 || resultadoBatalla ? 0.5 : 1 }}
                      >
                        Cancelar
                      </button>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ArenaBatalla;