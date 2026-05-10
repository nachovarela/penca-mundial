-- ============================================
-- MIGRACIÓN: Predicciones de jugadores del torneo
-- ============================================

-- Predicciones de jugadores (goleador, asistidor, golero, mejor jugador)
-- Cada usuario puede cargar una sola predicción, modificable hasta el inicio del torneo
CREATE TABLE predicciones_jugadores (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    usuario_telefono TEXT REFERENCES usuarios(telefono),
    goleador TEXT,                    -- nombre del jugador
    asistidor TEXT,                   -- máximo asistidor
    golero_menos_vencido TEXT,        -- arquero menos vencido
    mejor_jugador TEXT,               -- balón de oro
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(usuario_telefono)          -- una predicción por usuario
);

-- Resultados reales del torneo (se cargan manualmente al final)
CREATE TABLE resultados_torneo (
    id SERIAL PRIMARY KEY,
    categoria TEXT UNIQUE NOT NULL,   -- 'goleador', 'asistidor', 'golero_menos_vencido', 'mejor_jugador'
    jugador TEXT NOT NULL,            -- nombre del jugador ganador
    detalle TEXT,                     -- info adicional (ej: "8 goles", "Balón de Oro")
    created_at TIMESTAMP DEFAULT NOW()
);

-- Índices
CREATE INDEX idx_pred_jugadores_usuario ON predicciones_jugadores(usuario_telefono);
