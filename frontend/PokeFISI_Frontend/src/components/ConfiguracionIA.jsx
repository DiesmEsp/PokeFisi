import { useState } from 'react';
import './ConfiguracionIA.css';

function ConfiguracionIA({ onVolver, onContinuar }) {
  const [difCansaya, setDifCansaya] = useState(null);
  const [difSegovia, setDifSegovia] = useState(null);

  const [profCansaya, setProfCansaya] = useState(1);
  const [pesosCansaya, setPesosCansaya] = useState({ p1: 0.25, p2: 0.25, p3: 0.25, p4: 0.25 });

  const [profSegovia, setProfSegovia] = useState(1);
  const [pesosSegovia, setPesosSegovia] = useState({ p1: 0.25, p2: 0.25, p3: 0.25, p4: 0.25 });

  const hacerClic = (accion) => {
    const audio = new Audio('/PokemonAButton.mp3');
    audio.volume = 0.4;
    audio.play().catch(e => console.log(e));
    if (accion) accion();
  };

  const manejarContinuar = () => {
    onContinuar({
      cansaya: { dificultad: difCansaya, profundidad: profCansaya, pesos: pesosCansaya },
      segovia: { dificultad: difSegovia, profundidad: profSegovia, pesos: pesosSegovia }
    });
  };

  const ambosSeleccionados = difCansaya !== null && difSegovia !== null;

  return (
    <div className="config-ia-container">
      <h1 className="titulo-ia">Configuración de Batalla</h1>
      
      <div className="paneles-container">
        
        {/* PANEL MAESTRO CANSAYA */}
        <div className="panel-entrenador">
          <h2 className="nombre-entrenador cansaya">Maestro Cansaya</h2>
          <div className="botones-dificultad">
            
            <button className={`btn-modo facil ${difCansaya === 'facil' ? 'activo' : ''}`} onClick={() => hacerClic(() => setDifCansaya('facil'))}>Fácil</button>

            {/* SECCIÓN MEDIO */}
            <div style={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
              <button className={`btn-modo medio ${difCansaya === 'medio' ? 'activo' : ''}`} onClick={() => hacerClic(()=> setDifCansaya('medio'))}>Medio</button>
              {difCansaya === 'medio' && (
                <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', margin: '15px 0' }}>
                  {[1, 2, 3, 4].map(num => (
                    <button
                      key={`can-prof-${num}`}
                      style={{
                        width: '40px', height: '40px', fontSize: '1rem',
                        backgroundColor: profCansaya === num ? '#fbbf24' : '#1e293b',
                        color: profCansaya === num ? '#0f172a' : 'white',
                        border: '2px solid #fbbf24', borderRadius: '8px',
                        cursor: 'pointer', fontFamily: "'Press Start 2P', cursive"
                      }}
                      onClick={() => hacerClic(() => setProfCansaya(num))}
                    >
                      {num}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* SECCIÓN DIFÍCIL */}
            <div style={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
              <button className={`btn-modo dificil ${difCansaya === 'dificil' ? 'activo' : ''}`} onClick={() => hacerClic(()=> setDifCansaya('dificil'))}>Difícil</button>
              {difCansaya === 'dificil' && (
                <div style={{ display: 'flex', gap: '8px', justifyContent: 'center', margin: '15px 0' }}>
                  {[1, 2, 3, 4].map(num => (
                    <div key={`can-w-${num}`} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                      <label style={{ color: 'white', fontSize: '0.6rem', marginBottom: '6px' }}>W{num}</label>
                      <input
                        type="number" step="0.05" min="0" max="1" defaultValue={0.25}
                        onChange={(e) => {
                          const val = parseFloat(e.target.value) || 0;
                          setPesosCansaya({ ...pesosCansaya, [`p${num}`]: val });
                        }}
                        style={{
                          width: '75px', padding: '6px', textAlign: 'center',
                          fontFamily: "'Press Start 2P', cursive", fontSize: '0.65rem',
                          backgroundColor: '#1e293b', color: '#38bdf8', border: '2px solid #ef4444', borderRadius: '4px'
                        }}
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>

          </div>
        </div>

        <div className="vs-texto">VS</div>

        {/* PANEL ENTRENADOR SEGOVIA */}
        <div className="panel-entrenador">
          <h2 className="nombre-entrenador segovia">Entrenador Segovia</h2>
          <div className="botones-dificultad">
            
            <button className={`btn-modo facil ${difSegovia === 'facil' ? 'activo' : ''}`} onClick={() => hacerClic(() => setDifSegovia('facil'))}>Fácil</button>

            {/* SECCIÓN MEDIO */}
            <div style={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
              <button className={`btn-modo medio ${difSegovia === 'medio' ? 'activo' : ''}`} onClick={() => hacerClic(() => setDifSegovia('medio'))}>Medio</button>
              {difSegovia === 'medio' && (
                <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', margin: '15px 0' }}>
                  {[1, 2, 3, 4].map(num => (
                    <button
                      key={`seg-prof-${num}`}
                      style={{
                        width: '40px', height: '40px', fontSize: '1rem',
                        backgroundColor: profSegovia === num ? '#fbbf24' : '#1e293b',
                        color: profSegovia === num ? '#0f172a' : 'white',
                        border: '2px solid #fbbf24', borderRadius: '8px',
                        cursor: 'pointer', fontFamily: "'Press Start 2P', cursive"
                      }}
                      onClick={() => hacerClic(() => setProfSegovia(num))}
                    >
                      {num}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* SECCIÓN DIFÍCIL */}
            <div style={{ display: 'flex', flexDirection: 'column', width: '100%' }}>
              <button className={`btn-modo dificil ${difSegovia === 'dificil' ? 'activo' : ''}`} onClick={() => hacerClic(() => setDifSegovia('dificil'))}>Difícil</button>
              {difSegovia === 'dificil' && (
                <div style={{ display: 'flex', gap: '8px', justifyContent: 'center', margin: '15px 0' }}>
                  {[1, 2, 3, 4].map(num => (
                    <div key={`seg-w-${num}`} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                      <label style={{ color: 'white', fontSize: '0.6rem', marginBottom: '6px' }}>W{num}</label>
                      <input
                        type="number" step="0.05" min="0" max="1" defaultValue={0.25}
                        onChange={(e) => {
                          const val = parseFloat(e.target.value) || 0;
                          setPesosSegovia({ ...pesosSegovia, [`p${num}`]: val });
                        }}
                        style={{
                          width: '75px', padding: '6px', textAlign: 'center',
                          fontFamily: "'Press Start 2P', cursive", fontSize: '0.65rem',
                          backgroundColor: '#1e293b', color: '#38bdf8', border: '2px solid #ef4444', borderRadius: '4px'
                        }}
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>

          </div>
        </div>

      </div>

      {/* BOTONES DE NAVEGACIÓN */}
      <div className="navegacion-inferior">
        <button className="btn-texto" onClick={() => hacerClic(onVolver)}>
          &lt; Volver al Menú
        </button>

        {ambosSeleccionados && (
          <button className="btn-continuar flip-animacion" onClick={() => hacerClic(manejarContinuar)}>
            Empezar la batalla &gt;
          </button>
        )}
      </div>
    </div>
  );
}

export default ConfiguracionIA;