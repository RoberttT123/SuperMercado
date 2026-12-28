-- =====================================================================================
--  clonar_esquema.sql  ·  Copia la ESTRUCTURA (no los datos) de un proyecto de Supabase
-- =====================================================================================
--  Para qué sirve
--    BoloMarket usa la misma aplicación que el supermercado, pero con SU PROPIA base de
--    datos (otro proyecto de Supabase). Esa base nueva necesita las mismas tablas,
--    las mismas funciones (las de ventas, compras y créditos) y las mismas reglas,
--    pero VACÍA. Esta consulta LEE la estructura del proyecto donde la ejecutas y te
--    devuelve el script que la crea en el otro.
--
--    · No modifica nada en el proyecto donde la ejecutas (solo consulta el catálogo).
--    · No copia datos: ni productos, ni clientes, ni ventas, ni usuarios, ni contraseñas.
--
--  Paso a paso
--    1. Crea el proyecto nuevo en Supabase (New project) y anota su URL (botón "Connect") y
--       su llave "Secret" (Project Settings → API Keys → "Secret keys"; empieza con sb_secret_).
--       Las pondrás en el .env.
--    2. Abre el proyecto del SUPERMERCADO → SQL Editor → New query. Pega TODO este
--       archivo y pulsa Run. Devuelve UNA fila con DOS columnas:
--         · pegar_en_proyecto_nuevo → el script en una sola línea (se pega siempre bien).
--         · script                  → el mismo script legible, para revisarlo o guardarlo.
--    3. Haz clic en la celda de "pegar_en_proyecto_nuevo" y cópiala completa (clic
--       derecho → "Copy cell content", o Cmd/Ctrl + C con la celda seleccionada). Es larga: no la recortes.
--    4. Abre el proyecto de BOLOMARKET → SQL Editor → New query → pega → Run.
--       Todo se ejecuta como UNA sola operación: si algo falla no queda nada a medias.
--       El mensaje importante es la PRIMERA línea del error ("ERROR: …"); el resto solo
--       repite el script. Si te sale uno, guárdalo tal cual: con él se corrige y se repite.
--    5. Revisa que quedó igual: en Table Editor deben verse las mismas tablas, vacías. La
--       2.ª línea de la columna "script" dice cuántas debe haber ("-- Contiene: N tablas,
--       M funciones/procedimientos"). Para contarlas en BoloMarket ejecuta esto allí:
--           select
--             (select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace
--               where n.nspname = 'public' and c.relkind = 'r') as tablas,
--             (select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
--               where n.nspname = 'public' and p.prokind in ('f', 'p')
--                 and not exists (select 1 from pg_depend d where d.classid = 'pg_proc'::regclass
--                                  and d.objid = p.oid and d.deptype = 'e')) as funciones;
--    6. Crea el primer usuario administrador:  python crear_usuario.py bolomarket admin
--    7. (Opcional) Carga las categorías de la licorería con sql/bolomarket_categorias.sql
--
--  (Sirve igual para clonar la estructura hacia cualquier otro negocio que agregues luego.)
--
--  Lo que SÍ copia
--    extensiones adicionales · tipos enum · secuencias · tablas (columnas, valores por
--    defecto, columnas generadas, identidades) · claves primarias, únicas, de chequeo y
--    foráneas · índices · funciones y procedimientos (las RPC) · vistas · triggers ·
--    políticas de RLS. Lo que no sabe copiar (dominios, tipos compuestos, vistas
--    materializadas, tablas particionadas) lo avisa con una línea "-- AVISO".
--
--  Dos ajustes (cámbialos aquí abajo, en la parte "ajustes", antes de ejecutar)
--    rls_en_todas    true  → activa la seguridad por filas (RLS) en todas las tablas del
--                            proyecto NUEVO. La app entra con la llave secret (service_role), que
--                            la ignora, así que no afecta su funcionamiento.  (recomendado)
--                    false → deja RLS como está en este proyecto.
--    cerrar_publico  true  → a las llaves públicas (anon / authenticated) les quita todo
--                            acceso a tablas, secuencias y funciones, y hace que lo que
--                            crees después tampoco se lo dé. (recomendado)
--                    false → deja los permisos que Supabase da por defecto.
--
--  IMPORTANTE: en el .env de BoloMarket (y en Render) usa la llave SECRET (sb_secret_…; o la
--  "service_role" si el proyecto es antiguo), NUNCA la publishable / anon: con los ajustes
--  recomendados la pública no puede leer nada.
-- =====================================================================================

WITH
ajustes AS (
  SELECT
    true AS rls_en_todas,
    true AS cerrar_publico
),
tablas AS (
  SELECT c.oid, c.relname, c.relrowsecurity, c.relforcerowsecurity, c.relpersistence
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind = 'r' AND NOT c.relispartition
),
funciones AS (   -- las propias del proyecto (no las que instalan las extensiones)
  SELECT p.oid, p.proname
  FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace
  WHERE n.nspname = 'public'
    AND p.prokind IN ('f', 'p')
    AND NOT EXISTS (SELECT 1 FROM pg_depend d
                    WHERE d.classid = 'pg_proc'::regclass AND d.objid = p.oid AND d.deptype = 'e')
),
piezas AS (

  -- 0 · Encabezado (se ejecuta todo junto; los cuerpos de las funciones se validan al final)
  SELECT 0 AS sec, ''::text AS ord,
         E'-- Estructura copiada de un proyecto de Supabase el ' || to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || E' UTC\n'
      || E'-- Contiene: ' || (SELECT count(*) FROM tablas) || ' tablas, ' || (SELECT count(*) FROM funciones) || E' funciones/procedimientos.\n'
      || E'-- Solo estructura: no incluye datos, usuarios ni contraseñas.\n'
      || E'SET LOCAL search_path = public, extensions;\n'
      || E'SET LOCAL check_function_bodies = off;\n'
      || E'SET LOCAL client_min_messages = warning;\n' AS txt

  UNION ALL
  -- 10 · Extensiones que no vienen por defecto en un proyecto nuevo de Supabase
  SELECT 10, e.extname,
         CASE WHEN n.nspname IN ('public', 'extensions')
              THEN format('CREATE EXTENSION IF NOT EXISTS %I WITH SCHEMA %I;', e.extname, n.nspname)
              ELSE format('CREATE EXTENSION IF NOT EXISTS %I;', e.extname) END
  FROM pg_extension e
  JOIN pg_namespace n ON n.oid = e.extnamespace
  WHERE e.extname NOT IN ('plpgsql', 'pg_stat_statements', 'pgcrypto', 'pgjwt', 'uuid-ossp',
                          'supabase_vault', 'pg_graphql', 'pgsodium')

  UNION ALL
  -- 20 · Tipos enumerados
  SELECT 20, t.typname,
         format('CREATE TYPE public.%I AS ENUM (%s);', t.typname,
                (SELECT string_agg(quote_literal(en.enumlabel), ', ' ORDER BY en.enumsortorder)
                 FROM pg_enum en WHERE en.enumtypid = t.oid))
  FROM pg_type t
  JOIN pg_namespace n ON n.oid = t.typnamespace
  WHERE n.nspname = 'public' AND t.typtype = 'e'

  UNION ALL
  -- 21 · Avisos de lo que este script NO copia
  SELECT 21, x.nombre,
         format('-- AVISO: %s "%s" NO se copia con este script; créalo a mano en el proyecto nuevo.', x.clase, x.nombre)
  FROM (
    SELECT 'el dominio' AS clase, t.typname::text AS nombre
      FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
      WHERE n.nspname = 'public' AND t.typtype = 'd'
    UNION ALL
    SELECT 'el tipo compuesto', t.typname::text
      FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
      JOIN pg_class c ON c.oid = t.typrelid AND c.relkind = 'c'
      WHERE n.nspname = 'public' AND t.typtype = 'c'
    UNION ALL
    SELECT 'la vista materializada', c.relname::text
      FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = 'public' AND c.relkind = 'm'
    UNION ALL
    SELECT 'la tabla particionada', c.relname::text
      FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = 'public' AND (c.relkind = 'p' OR c.relispartition)
  ) x

  UNION ALL
  -- 30 · Secuencias (las de columnas "serial" y las sueltas; las de IDENTITY se crean solas con su tabla)
  SELECT 30, c.relname,
         format('CREATE SEQUENCE IF NOT EXISTS public.%I AS %s INCREMENT BY %s MINVALUE %s MAXVALUE %s START WITH %s CACHE %s %sCYCLE;',
                c.relname, format_type(s.seqtypid, NULL), s.seqincrement, s.seqmin, s.seqmax,
                s.seqstart, s.seqcache, CASE WHEN s.seqcycle THEN '' ELSE 'NO ' END)
  FROM pg_sequence s
  JOIN pg_class c ON c.oid = s.seqrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public'
    AND NOT EXISTS (SELECT 1 FROM pg_depend d
                    WHERE d.classid = 'pg_class'::regclass AND d.objid = s.seqrelid AND d.deptype = 'i')

  UNION ALL
  -- 40 · Tablas (sin claves foráneas todavía)
  SELECT 40, t.relname,
         format(E'CREATE %sTABLE public.%I (\n%s\n);',
           CASE WHEN t.relpersistence = 'u' THEN 'UNLOGGED ' ELSE '' END,
           t.relname,
           (SELECT string_agg(
                     format('    %I %s%s%s%s',
                            a.attname,
                            format_type(a.atttypid, a.atttypmod),
                            CASE a.attidentity
                              WHEN 'a' THEN ' GENERATED ALWAYS AS IDENTITY'
                              WHEN 'd' THEN ' GENERATED BY DEFAULT AS IDENTITY'
                              ELSE '' END,
                            CASE
                              WHEN a.attgenerated = 's' THEN ' GENERATED ALWAYS AS (' || pg_get_expr(d.adbin, d.adrelid) || ') STORED'
                              WHEN d.adbin IS NOT NULL AND a.attidentity = '' THEN ' DEFAULT ' || pg_get_expr(d.adbin, d.adrelid)
                              ELSE '' END,
                            CASE WHEN a.attnotnull AND a.attidentity = '' THEN ' NOT NULL' ELSE '' END),
                     E',\n' ORDER BY a.attnum)
            FROM pg_attribute a
            LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
            WHERE a.attrelid = t.oid AND a.attnum > 0 AND NOT a.attisdropped))
  FROM tablas t

  UNION ALL
  -- 45 · Cada secuencia "serial" pertenece a su columna (así se borra junto con ella)
  SELECT 45, t.relname || '.' || a.attname,
         format('ALTER SEQUENCE public.%I OWNED BY public.%I.%I;', sq.relname, t.relname, a.attname)
  FROM pg_depend d
  JOIN pg_class sq ON sq.oid = d.objid AND sq.relkind = 'S'
  JOIN pg_namespace sn ON sn.oid = sq.relnamespace AND sn.nspname = 'public'
  JOIN tablas t ON t.oid = d.refobjid
  JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = d.refobjsubid
  WHERE d.classid = 'pg_class'::regclass AND d.refclassid = 'pg_class'::regclass AND d.deptype = 'a'

  UNION ALL
  -- 50 · Claves primarias, únicas, de chequeo (CHECK) y de exclusión
  SELECT 50, t.relname || '.' || co.conname,
         format('ALTER TABLE ONLY public.%I ADD CONSTRAINT %I %s;', t.relname, co.conname, pg_get_constraintdef(co.oid, true))
  FROM pg_constraint co
  JOIN tablas t ON t.oid = co.conrelid
  WHERE co.contype IN ('p', 'u', 'c', 'x') AND co.conislocal

  UNION ALL
  -- 60 · Claves foráneas (al final, cuando ya existen todas las tablas)
  SELECT 60, t.relname || '.' || co.conname,
         format('ALTER TABLE ONLY public.%I ADD CONSTRAINT %I %s;', t.relname, co.conname, pg_get_constraintdef(co.oid, true))
  FROM pg_constraint co
  JOIN tablas t ON t.oid = co.conrelid
  WHERE co.contype = 'f' AND co.conislocal

  UNION ALL
  -- 70 · Índices (los de claves primarias y únicas ya se crearon con sus restricciones)
  SELECT 70, t.relname || '.' || ic.relname, pg_get_indexdef(i.indexrelid) || ';'
  FROM pg_index i
  JOIN pg_class ic ON ic.oid = i.indexrelid
  JOIN tablas t ON t.oid = i.indrelid
  WHERE NOT i.indisprimary
    AND NOT EXISTS (SELECT 1 FROM pg_constraint co
                    WHERE co.conindid = i.indexrelid AND co.contype IN ('u', 'x'))

  UNION ALL
  -- 80 · Funciones y procedimientos (las RPC que llama el backend)
  SELECT 80, f.proname || '(' || pg_get_function_identity_arguments(f.oid) || ')',
         rtrim(pg_get_functiondef(f.oid), E'\n') || E';\n'
  FROM funciones f

  UNION ALL
  -- 90 · Vistas (en el orden en que se crearon, así una vista que usa a otra queda después)
  SELECT 90, lpad(c.oid::text, 12, '0'),
         format('CREATE VIEW public.%I%s AS%s%s', c.relname,
                CASE WHEN c.reloptions IS NOT NULL THEN ' WITH (' || array_to_string(c.reloptions, ', ') || ')' ELSE '' END,
                E'\n', rtrim(pg_get_viewdef(c.oid, true), E'\n;') || ';')
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind = 'v'

  UNION ALL
  -- 100 · Triggers (después de las funciones que ejecutan)
  SELECT 100, t.relname || '.' || tg.tgname, pg_get_triggerdef(tg.oid, true) || ';'
  FROM pg_trigger tg
  JOIN tablas t ON t.oid = tg.tgrelid
  WHERE NOT tg.tgisinternal

  UNION ALL
  -- 110 · Seguridad por filas (RLS)
  SELECT 110, t.relname,
         format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', t.relname)
         || CASE WHEN t.relforcerowsecurity THEN format(E'\nALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', t.relname) ELSE '' END
  FROM tablas t, ajustes a
  WHERE a.rls_en_todas OR t.relrowsecurity

  UNION ALL
  -- 120 · Políticas de RLS
  SELECT 120, t.relname || '.' || pol.polname,
         format('CREATE POLICY %I ON public.%I AS %s FOR %s TO %s%s%s;',
                pol.polname, t.relname,
                CASE WHEN pol.polpermissive THEN 'PERMISSIVE' ELSE 'RESTRICTIVE' END,
                CASE pol.polcmd WHEN 'r' THEN 'SELECT' WHEN 'a' THEN 'INSERT' WHEN 'w' THEN 'UPDATE' WHEN 'd' THEN 'DELETE' ELSE 'ALL' END,
                CASE WHEN pol.polroles = '{0}'::oid[] THEN 'public'
                     ELSE (SELECT string_agg(quote_ident(r.rolname), ', ') FROM pg_roles r WHERE r.oid = ANY (pol.polroles)) END,
                CASE WHEN pol.polqual IS NOT NULL THEN E'\n  USING (' || pg_get_expr(pol.polqual, pol.polrelid) || ')' ELSE '' END,
                CASE WHEN pol.polwithcheck IS NOT NULL THEN E'\n  WITH CHECK (' || pg_get_expr(pol.polwithcheck, pol.polrelid) || ')' ELSE '' END)
  FROM pg_policy pol
  JOIN tablas t ON t.oid = pol.polrelid

  UNION ALL
  -- 130 · Permisos: las llaves públicas no tocan nada; solo la llave service_role (la que usa la app)
  SELECT 130, '',
         $seg$-- Seguridad: la app entra con la llave service_role. Las llaves públicas (anon / authenticated)
-- no necesitan nada de esto, así que se les quita el acceso, también a lo que se cree más adelante.
DO $cerrar$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', r);
      EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', r);
      EXECUTE format('REVOKE ALL ON ALL ROUTINES IN SCHEMA public FROM %I', r);
      EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM %I', r);
      EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM %I', r);
      EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM %I', r);
    END IF;
  END LOOP;
  REVOKE ALL ON ALL ROUTINES IN SCHEMA public FROM PUBLIC;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
    GRANT ALL ON ALL TABLES IN SCHEMA public TO service_role;
    GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO service_role;
    GRANT ALL ON ALL ROUTINES IN SCHEMA public TO service_role;
  END IF;
END
$cerrar$;$seg$
  FROM ajustes a
  WHERE a.cerrar_publico

  UNION ALL
  -- 140 · Avisar a la API de Supabase que hay tablas y funciones nuevas
  SELECT 140, '', E'NOTIFY pgrst, ''reload schema'';'
),
cuerpo AS (
  SELECT string_agg(txt, E'\n' ORDER BY sec, ord) AS txt FROM piezas
)
SELECT
  -- Una sola línea (solo letras, números y + / =): no se rompe al copiar y pegar.
  format($envoltura$DO $ejecutar$ BEGIN EXECUTE convert_from(decode('%s', 'base64'), 'UTF8'); END $ejecutar$;$envoltura$,
         translate(encode(convert_to(cuerpo.txt, 'UTF8'), 'base64'), E'\n', '')) AS pegar_en_proyecto_nuevo,
  -- El mismo script, legible, para revisarlo o guardarlo (ya trae su BEGIN y su COMMIT).
  E'BEGIN;\n' || cuerpo.txt || E'\nCOMMIT;' AS script
FROM cuerpo;
