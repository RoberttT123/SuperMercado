-- ═══════════════════════════════════════════════════════════════════════════
--  DESHACER «COMPRAS POR FECHA»  (lotes_compra.sql)
--
--  Solo si quieres volver a como estaba antes. Ejecútalo en el SQL Editor de la
--  base donde corriste lotes_compra.sql. Es seguro repetirlo.
--
--  · Borra la tabla compra_lotes, la columna detalle_ventas.lote_id y la
--    función lotes_con_saldo.
--  · NO borra tus compras (compras y detalle_compras), tus ventas ni el
--    precio de compra que cada venta ya guardó en su línea: eso queda igual.
--    Lo único que se pierde es el aviso de «de qué compra salió» cada venta.
--  · Después de ejecutarlo, reinicia el servidor (o espera un minuto): la app
--    vuelve a usar el precio de compra del producto, como antes.
-- ═══════════════════════════════════════════════════════════════════════════

BEGIN;

DROP FUNCTION IF EXISTS public.lotes_con_saldo(jsonb);
ALTER TABLE public.detalle_ventas DROP COLUMN IF EXISTS lote_id;
DROP TABLE IF EXISTS public.compra_lotes;

COMMIT;

NOTIFY pgrst, 'reload schema';

SELECT
  (SELECT count(*) FROM information_schema.tables
    WHERE table_schema = 'public' AND table_name = 'compra_lotes')                              AS tabla_restante,
  (SELECT count(*) FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name = 'detalle_ventas' AND column_name = 'lote_id') AS columna_restante,
  (SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'public' AND p.proname = 'lotes_con_saldo')                                AS funcion_restante,
  CASE WHEN
    (SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'compra_lotes') = 0
    AND (SELECT count(*) FROM information_schema.columns
           WHERE table_schema = 'public' AND table_name = 'detalle_ventas' AND column_name = 'lote_id') = 0
    AND (SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
           WHERE n.nspname = 'public' AND p.proname = 'lotes_con_saldo') = 0
  THEN 'Deshecho' ELSE 'Revisa: queda algo' END                                                  AS resultado;
