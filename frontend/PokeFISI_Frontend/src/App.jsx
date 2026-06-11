import { useState } from 'react';
import MenuPrincipal from './components/MenuPrincipal';
import ConfiguracionIA from './components/ConfiguracionIA';
import SeleccionPokemon from './components/SeleccionPokemon';
import './App.css';
import ArenaBatalla from './components/ArenaBatalla';

function App() {
  const [pantallaActual, setPantallaActual] = useState('menu');
  const [modoJuego, setModoJuego] = useState(null);
  const [equipoElegido, setEquipoElegido] = useState([]);
  
  const [nombreJugador, setNombreJugador] = useState("Player");
  const [profundidadIA, setProfundidadIA] = useState(1);
  const [pesosIA, setPesosIA] = useState({ peso1: 0.25, peso2: 0.25, peso3: 0.25, peso4: 0.25 });
  
  // Nuevo estado para mostrar que el backend está pensando
  const [cargandoBatalla, setCargandoBatalla] = useState(false);
  const [audioBatalla, setAudioBatalla] = useState(null);
  const manejarSeleccionModo = (modoSeleccionado) => {
    setModoJuego(modoSeleccionado);
    if (modoSeleccionado === 'ia_vs_ia') {
      setPantallaActual('config_ia');
    } else {
      setPantallaActual('seleccion'); 
    }
  };

  // --- ¡AQUÍ ESTÁ LA MAGIA DE LA FASE 2! ---
  const iniciarBatallaBackend = async (equipoJugador = [], configIAvsIA = null) => {
    const audio = new Audio('/pokemon-batalla-sound.mp3');
    audio.volume = 0.2;
    audio.play().catch(e => console.log("Autoplay retenido temporalmente:", e));
    setAudioBatalla(audio);
    setCargandoBatalla(true); // Mostramos pantalla de carga
    try {
      const urlVector = 'http://127.0.0.1:8000/set/vector_pokemon';
      const urlTipo = 'http://127.0.0.1:8000/set/combat_tipe';

      if (modoJuego !== 'ia_vs_ia') {
        // ==========================================
        // MODO 1: HUMANO VS IA
        // ==========================================

        // 1. Enviar el equipo del jugador Humano
        const equipoNombres = equipoJugador.map(p => p.name || p); // Extraemos solo los nombres
        await fetch(urlVector, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            team_label: 'equipo_1',
            player: nombreJugador,
            tipo: 'Humano',
            team: equipoNombres
          })
        });

        // 2. Enviar el Oponente (IA)
        let nivelIA = "FACIL";
        if (modoJuego.includes('medio')) nivelIA = "MEDIO";
        if (modoJuego.includes('dificil')) nivelIA = "DIFICIL";

        let payloadIA = { team_label: 'equipo_2', player: 'IA_Oponente', tipo: 'IA', nivel: nivelIA };
        
        if (nivelIA === 'MEDIO') payloadIA.profundidad = profundidadIA;
        if (nivelIA === 'DIFICIL') {
          payloadIA.peso1 = pesosIA.peso1;
          payloadIA.peso2 = pesosIA.peso2;
          payloadIA.peso3 = pesosIA.peso3;
          payloadIA.peso4 = pesosIA.peso4;
        }

        await fetch(urlVector, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payloadIA)
        });

        // 3. Avisar al orquestador el tipo de combate
        await fetch(urlTipo, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ combat_type: 'Jugador vs IA' })
        });

      } else {
        // ==========================================
        // MODO 2: IA VS IA
        // ==========================================
        
        // 1. Enviar Maestro Cansaya
        let nivelCansaya = configIAvsIA.cansaya.dificultad.toUpperCase();
        let payloadCansaya = { team_label: 'equipo_1', player: 'Maestro Cansaya', tipo: 'IA', nivel: nivelCansaya };
        
        if (nivelCansaya === 'MEDIO') payloadCansaya.profundidad = configIAvsIA.cansaya.profundidad;
        if (nivelCansaya === 'DIFICIL') {
          payloadCansaya.peso1 = configIAvsIA.cansaya.pesos.p1;
          payloadCansaya.peso2 = configIAvsIA.cansaya.pesos.p2;
          payloadCansaya.peso3 = configIAvsIA.cansaya.pesos.p3;
          payloadCansaya.peso4 = configIAvsIA.cansaya.pesos.p4;
        }

        await fetch(urlVector, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payloadCansaya)
        });

        // 2. Enviar Entrenador Segovia
        let nivelSegovia = configIAvsIA.segovia.dificultad.toUpperCase();
        let payloadSegovia = { team_label: 'equipo_2', player: 'Entrenador Segovia', tipo: 'IA', nivel: nivelSegovia };
        
        if (nivelSegovia === 'MEDIO') payloadSegovia.profundidad = configIAvsIA.segovia.profundidad;
        if (nivelSegovia === 'DIFICIL') {
          payloadSegovia.peso1 = configIAvsIA.segovia.pesos.p1;
          payloadSegovia.peso2 = configIAvsIA.segovia.pesos.p2;
          payloadSegovia.peso3 = configIAvsIA.segovia.pesos.p3;
          payloadSegovia.peso4 = configIAvsIA.segovia.pesos.p4;
        }

        await fetch(urlVector, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payloadSegovia)
        });

        // 3. Avisar al orquestador el tipo de combate
        await fetch(urlTipo, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ combat_type: 'IA vs IA' })
        });
      }

      // Si todos los fetch terminaron bien, pasamos a la batalla
      setPantallaActual('batalla');
      
    } catch (error) {
      console.error("Error conectando con el backend:", error);
      alert("No se pudo conectar al servidor. ¿Está FastAPI encendido?");
    } finally {
      setCargandoBatalla(false);
    }
  };

  // --- RENDERIZADO ---
  if (cargandoBatalla) {
    return (
      <div style={{ height: '100vh', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', backgroundColor: '#0f172a', color: '#fbbf24', fontFamily: "'Press Start 2P', cursive" }}>
        <h2 className="latido">CONECTANDO CON EL SERVIDOR...</h2>
        <p style={{ marginTop: '20px', fontSize: '0.8rem', color: '#38bdf8' }}>Preparando a los Pokémon</p>
      </div>
    );
  }

  return (
    <div>
      {pantallaActual === 'menu' && (
        <MenuPrincipal 
          onSelectMode={manejarSeleccionModo} 
          setNombreJugador={setNombreJugador} 
          setProfundidadIA={setProfundidadIA} 
          setPesosIA={setPesosIA}
        />
      )}

      {pantallaActual === 'config_ia' && (
        <ConfiguracionIA 
          onVolver={() => setPantallaActual('menu')}
          onContinuar={(dificultades) => {
            console.log("Config IA seleccionada:", dificultades);
            iniciarBatallaBackend([], dificultades); // <-- Llamamos a FastAPI
          }}
        />
      )}

      {pantallaActual === 'seleccion' && (
        <SeleccionPokemon 
          onVolver={() => setPantallaActual('menu')}
          onBatallaLista={(equipo) => {
            console.log("Equipo listo:", equipo);
            setEquipoElegido(equipo); 
            iniciarBatallaBackend(equipo, null); // <-- Llamamos a FastAPI
          }}
        />
      )}

      {pantallaActual === 'batalla' && (
        <ArenaBatalla 
          equipo={equipoElegido} 
          modoJuego={modoJuego} 
          nombreJugador={nombreJugador} 
          audioInicial={audioBatalla}
        />
      )}
    </div>
  );
}

export default App;