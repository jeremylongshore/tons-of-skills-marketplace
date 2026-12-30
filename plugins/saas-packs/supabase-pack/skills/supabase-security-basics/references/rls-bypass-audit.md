# Views and Functions That Skip RLS

A policy on a table does not protect every route to its rows. A view runs with its owner's rights unless it is created with `security_invoker` (Postgres 15+), and a `SECURITY DEFINER` function runs as its owner. If either is exposed and granted to `anon` or `authenticated`, it can return rows the table's policies would hide.

Run both queries as a privileged role in the SQL editor. They only read the catalog.

```sql
-- Audit: public views that do not apply the caller's RLS
SELECT n.nspname AS schema, c.relname AS view
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE c.relkind = 'v'
AND n.nspname = 'public'
AND NOT COALESCE((
  SELECT option_value::boolean
  FROM pg_options_to_table(c.reloptions)
  WHERE option_name = 'security_invoker'
), false);

-- Audit: SECURITY DEFINER functions that API roles can call
SELECT p.oid::regprocedure AS function
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE p.prosecdef
AND n.nspname = 'public'
AND (
  has_function_privilege('anon', p.oid, 'EXECUTE')
  OR has_function_privilege('authenticated', p.oid, 'EXECUTE')
);
```

Review each result before changing it; some are public on purpose. To fix a view, run `ALTER VIEW public.my_view SET (security_invoker = true);`. To close a function, revoke `EXECUTE` from `PUBLIC` as well as `anon` and `authenticated`, because Postgres grants it to `PUBLIC` by default.
