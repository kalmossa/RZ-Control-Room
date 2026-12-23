-- Droits sur le suivi. Les tables viennent de Prisma (web/prisma), à lancer avant ce fichier.
do $$ begin
  if not exists (select from pg_roles where rolname = 'engine') then create role engine login; end if;
end $$;

grant usage on schema control to engine, corrector, web_ro;
grant select on all tables in schema control to engine, corrector, web_ro;

-- L'orchestrateur tient les dossiers à jour et lit le corrigé pour noter, mais ne touche pas aux données sportives.
grant insert, update on control.games, control.runs, control.cases, control.turns, control.permits to engine;
grant usage on all sequences in schema control to engine, corrector;
grant usage on schema secret, arena to engine;
grant select on secret.items to engine;
grant select on all tables in schema arena to engine;

-- Le correcteur n'agit qu'avec une décision humaine.
grant insert on control.decisions, control.corrections to corrector;
grant update (status, updated_at) on control.cases to corrector;

-- Les pauses de LangGraph.
create schema if not exists graph authorization engine;
