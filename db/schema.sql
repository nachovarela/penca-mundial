-- ============================================
-- PENCA MUNDIAL 2026 — Schema para Supabase
-- ============================================

-- Usuarios registrados en la penca
CREATE TABLE usuarios (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    telefono TEXT UNIQUE NOT NULL,          -- ej: whatsapp:+59899123456
    nombre TEXT,
    puntos INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Partidos del mundial (se sincronizan via API)
CREATE TABLE partidos (
    id SERIAL PRIMARY KEY,
    external_id INTEGER UNIQUE,             -- ID de football-data.org
    equipo_local TEXT NOT NULL,
    equipo_visitante TEXT NOT NULL,
    fecha TIMESTAMP NOT NULL,
    goles_local INTEGER,                    -- NULL hasta que se juegue
    goles_visitante INTEGER,
    grupo TEXT,                             -- 'A', 'B', ... o 'Octavos', etc.
    jugado BOOLEAN DEFAULT FALSE
);

-- Predicciones de cada usuario
CREATE TABLE predicciones (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    usuario_telefono TEXT REFERENCES usuarios(telefono),
    partido_id INTEGER REFERENCES partidos(id),
    goles_local INTEGER NOT NULL,
    goles_visitante INTEGER NOT NULL,
    puntos_obtenidos INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(usuario_telefono, partido_id)    -- una prediccion por partido
);

-- Goleadores y asistidores (sync desde football-data.org)
CREATE TABLE goleadores (
    id SERIAL PRIMARY KEY,
    player_name TEXT NOT NULL,
    team TEXT NOT NULL,
    goals INTEGER DEFAULT 0,
    assists INTEGER DEFAULT 0,
    penalties INTEGER DEFAULT 0,
    matches_played INTEGER DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Predicciones de jugadores del torneo
CREATE TABLE predicciones_jugadores (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    usuario_telefono TEXT REFERENCES usuarios(telefono),
    goleador TEXT,                    -- máximo goleador
    asistidor TEXT,                   -- máximo asistidor
    golero_menos_vencido TEXT,        -- arquero menos vencido
    mejor_jugador TEXT,               -- balón de oro
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(usuario_telefono)
);

-- Resultados reales del torneo (carga manual al final)
CREATE TABLE resultados_torneo (
    id SERIAL PRIMARY KEY,
    categoria TEXT UNIQUE NOT NULL,   -- 'goleador', 'asistidor', 'golero_menos_vencido', 'mejor_jugador'
    jugador TEXT NOT NULL,
    detalle TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indices para performance
CREATE INDEX idx_predicciones_usuario ON predicciones(usuario_telefono);
CREATE INDEX idx_predicciones_partido ON predicciones(partido_id);
CREATE INDEX idx_partidos_fecha ON partidos(fecha);
CREATE INDEX idx_partidos_jugado ON partidos(jugado);
CREATE INDEX idx_goleadores_goals ON goleadores(goals DESC);
CREATE INDEX idx_goleadores_assists ON goleadores(assists DESC);
CREATE INDEX idx_pred_jugadores_usuario ON predicciones_jugadores(usuario_telefono);
