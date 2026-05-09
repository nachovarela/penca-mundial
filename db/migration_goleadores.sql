-- ============================================
-- MIGRACION: Agregar tabla goleadores
-- Correr en Supabase SQL Editor
-- ============================================

CREATE TABLE IF NOT EXISTS goleadores (
    id SERIAL PRIMARY KEY,
    player_name TEXT NOT NULL,
    team TEXT NOT NULL,
    goals INTEGER DEFAULT 0,
    assists INTEGER DEFAULT 0,
    penalties INTEGER DEFAULT 0,
    matches_played INTEGER DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_goleadores_goals ON goleadores(goals DESC);
CREATE INDEX IF NOT EXISTS idx_goleadores_assists ON goleadores(assists DESC);

-- Permitir acceso publico de lectura (para la web app con anon key)
-- Si RLS esta habilitado en las tablas, necesitas estas policies:

-- ALTER TABLE usuarios ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE partidos ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE predicciones ENABLE ROW LEVEL SECURITY;
-- ALTER TABLE goleadores ENABLE ROW LEVEL SECURITY;

-- CREATE POLICY "Lectura publica usuarios" ON usuarios FOR SELECT USING (true);
-- CREATE POLICY "Lectura publica partidos" ON partidos FOR SELECT USING (true);
-- CREATE POLICY "Lectura publica predicciones" ON predicciones FOR SELECT USING (true);
-- CREATE POLICY "Lectura publica goleadores" ON goleadores FOR SELECT USING (true);
-- CREATE POLICY "Insertar predicciones" ON predicciones FOR INSERT WITH CHECK (true);
-- CREATE POLICY "Actualizar predicciones" ON predicciones FOR UPDATE USING (true);
-- CREATE POLICY "Insertar usuarios" ON usuarios FOR INSERT WITH CHECK (true);
