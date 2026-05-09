-- ============================================
-- MIGRACION: Agregar campos de autenticacion
-- Correr en Supabase SQL Editor
-- ============================================

-- Agregar campos de auth a la tabla usuarios
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS password_hash TEXT;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS verificado BOOLEAN DEFAULT FALSE;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS codigo_verificacion TEXT;
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS codigo_expira TIMESTAMP;

-- Los usuarios existentes (creados desde WhatsApp) quedan sin password
-- y con verificado = false. Cuando se registren en la web, se les
-- asigna password y se verifican por WhatsApp.

-- Indice para busqueda por nombre (login)
CREATE INDEX IF NOT EXISTS idx_usuarios_nombre ON usuarios(nombre);
