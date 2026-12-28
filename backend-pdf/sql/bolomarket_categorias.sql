-- =====================================================================================
--  bolomarket_categorias.sql  ·  Categorías iniciales de BoloMarket Licorería
-- =====================================================================================
--  Ejecútalo en el SQL Editor del proyecto de BOLOMARKET (no en el del supermercado),
--  después de haber copiado la estructura con sql/clonar_esquema.sql.
--
--  Se puede ejecutar más de una vez: no repite las que ya existen (ignora mayúsculas).
--  Después puedes agregarlas, cambiarlas o borrarlas desde la propia aplicación.
-- =====================================================================================

INSERT INTO public.categorias (nombre)
SELECT v.nombre
FROM (VALUES
  ('Cervezas'),
  ('Vinos'),
  ('Licores'),
  ('Tragos'),
  ('Snacks'),
  ('Hielo'),
  ('Bebidas')
) AS v(nombre)
WHERE NOT EXISTS (
  SELECT 1 FROM public.categorias c WHERE lower(c.nombre) = lower(v.nombre)
);

-- Para revisar cómo quedaron:
-- SELECT * FROM public.categorias ORDER BY id;
