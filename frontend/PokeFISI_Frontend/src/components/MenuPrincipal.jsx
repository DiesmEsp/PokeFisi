import { useState } from 'react';
import './MenuPrincipal.css';

function MenuPrincipal({ onSelectMode, setNombreJugador, setProfundidadIA, setPesosIA }) {
  // Empezamos mostrando los 'modos'. Cuando elijan humano, cambiaremos a 'dificultades'
  const [vistaActual, setVistaActual] = useState('modos');
  const [pesos, setPesos] = useState({ p1: 0.25, p2: 0.25, p3: 0.25, p4: 0.25 });
  const hacerClic = (accion) => {
    const audio = new Audio('/PokemonAButton.mp3');
    audio.volume = 0.4; // Ajusta el volumen a tu gusto
    audio.play().catch(e => console.log("Audio bloqueado:", e));
    if (accion) accion(); // Ejecuta la acción original del botón
  };

  return (
    <div className="menu-container">
      <div className="menu-content">
        <img src="/logo-pokefisi.png" alt="Logo PokeFISI" className="logo-juego" />
        <p className="subtitulo">Elige tu modo de batalla</p>
        
        <div className="botones-container">
          
          {/* VISTA 1: MODOS DE JUEGO */}
          {vistaActual === 'modos' && (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
              
              {/* EL CAMPO DE NOMBRE (Se queda arriba) */}
              <div className="input-nombre-container" style={{ marginBottom: '40px', textAlign: 'center', marginTop: '-40px' }}>
                <label style={{ color: 'white', fontFamily: "'Press Start 2P', cursive", fontSize: '0.8rem', display: 'block', marginBottom: '15px' }}>
                  Nombre del Entrenador:
                </label>
                
                <input 
                  type="text" 
                  placeholder="Ej: Punch" 
                  maxLength={15}
                  onChange={(e) => {
                    const valor = e.target.value.trim();
                    if (setNombreJugador) setNombreJugador(valor !== "" ? valor : "Player");
                  }}
                  style={{ 
                    padding: '12px 20px', 
                    fontFamily: "'Press Start 2P', cursive", 
                    textAlign: 'center', 
                    borderRadius: '8px',
                    border: '3px solid #38bdf8',
                    backgroundColor: '#1e293b',
                    color: 'white',
                    outline: 'none',
                    width: '250px'
                  }}
                />
              </div>

              {/* LOS BOTONES DE MODO (Uno al lado del otro) */}
              <div className="contenedor-modos" style={{ display: 'flex', flexDirection: 'row', gap: '30px', justifyContent: 'center' }}>
                <button className="btn-modo humano" onClick={() => hacerClic(() => setVistaActual('dificultades'))}>
                  <img src="/red-sprite.png" alt="Icono Red" className="icono-red" />
                  <span>Humano vs IA</span>
                </button>
                
                <button className="btn-modo ia" onClick={() => hacerClic(() => onSelectMode('ia_vs_ia'))}>
                  <img src="/pokebola-sprite.png" alt="Icono Pokebola" className="icono-pokebola" />
                  <span>IA vs IA</span>
                </button>
              </div>

            </div>
          )}

          {/* VISTA 2: DIFICULTADES (Aparecen girando) */}
          {vistaActual === 'dificultades' && (
            <>
              <button 
                className="btn-modo facil flip-animacion" 
                onClick={() => hacerClic(() => onSelectMode('humano_vs_ia_facil'))}
              >
                <span>Fácil</span>
              </button>

              {/* ¡AQUÍ ESTÁ EL CAMBIO! Ahora no avanza de frente, sino que cambia a la vista de profundidad */}
              <button 
                className="btn-modo medio flip-animacion retraso-1" 
                onClick={() => hacerClic(() => setVistaActual('profundidad'))}
              >
                <span>Medio</span>
              </button>

              <button 
                className="btn-modo dificil flip-animacion retraso-2" 
                onClick={() => hacerClic(() => setVistaActual('pesos'))}
              >
                <span>Difícil</span>
              </button>

              <button 
                className="btn-texto flip-animacion retraso-3" 
                onClick={() => hacerClic(() => setVistaActual('modos'))}
              >
                Volver atrás
              </button>
            </>
          )}

          {/* VISTA 3: SELECTOR DE PROFUNDIDAD (Solo aparece si eligen Medio) */}
          {vistaActual === 'profundidad' && (
            <div style={{ textAlign: 'center' }}>
              <h3 style={{ color: '#fbbf24', fontFamily: "'Press Start 2P', cursive", fontSize: '1rem', marginBottom: '20px' }}>
                Profundidad IA 
              </h3>
              
              <div style={{ display: 'flex', gap: '15px', justifyContent: 'center', marginBottom: '20px' }}>
                {[1, 2, 3, 4].map((num) => (
                  <button 
                    key={num}
                    className="btn-modo facil flip-animacion" 
                    style={{ width: '60px', height: '60px', fontSize: '1.2rem', minWidth: 'auto', padding: 0 }}
                    onClick={() => hacerClic(() => {
                      if (setProfundidadIA) setProfundidadIA(num); // Guardamos el número en la memoria
                      onSelectMode('humano_vs_ia_medio'); // Y AHORA SÍ, avanzamos a elegir personajes
                    })}
                  >
                    <span>{num}</span>
                  </button>
                ))}
              </div>

              <button 
                className="btn-texto flip-animacion" 
                onClick={() => hacerClic(() => setVistaActual('dificultades'))}
              >
                Volver a Dificultad
              </button>
            </div>
          )}
          {/* VISTA 4: SELECTOR DE PESOS (Solo aparece si eligen Difícil) */}
          {vistaActual === 'pesos' && (
            <div style={{ textAlign: 'center' }}>
              <h3 style={{ color: '#ef4444', fontFamily: "'Press Start 2P', cursive", fontSize: '1rem', marginBottom: '20px' }}>
                Ajuste Heurístico (Pesos IA)
              </h3>
              
              <div style={{ display: 'flex', gap: '15px', justifyContent: 'center', marginBottom: '30px' }}>
                {[1, 2, 3, 4].map((num) => (
                  <div key={num} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                    <label style={{ color: 'white', fontSize: '0.6rem', marginBottom: '5px' }}>W{num}</label>
                    <input 
                      type="number" step="0.05" min="0" max="1" defaultValue={0.25}
                      onChange={(e) => {
                        const val = parseFloat(e.target.value) || 0;
                        const nuevosPesos = { ...pesos, [`p${num}`]: val };
                        setPesos(nuevosPesos);
                        if (setPesosIA) setPesosIA({ peso1: nuevosPesos.p1, peso2: nuevosPesos.p2, peso3: nuevosPesos.p3, peso4: nuevosPesos.p4 });
                      }}
                      style={{ 
                        width: '95px', padding: '10px', textAlign: 'center', 
                        fontFamily: "'Press Start 2P', cursive", fontSize: '0.8rem',
                        backgroundColor: '#1e293b', color: '#38bdf8', border: '2px solid #ef4444', borderRadius: '5px'
                      }}
                    />
                  </div>
                ))}
              </div>

              <button 
                className="btn-modo dificil flip-animacion" 
                style={{ width: 'auto', padding: '15px 30px' }}
                onClick={() => hacerClic(() => onSelectMode('humano_vs_ia_dificil'))}
              >
                Confirmar y Avanzar
              </button>
              <br/>
              <button className="btn-texto flip-animacion" style={{ marginTop: '20px' }} onClick={() => hacerClic(() => setVistaActual('dificultades'))}>
                Volver a Dificultad
              </button>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}



export default MenuPrincipal;