-- Un rôle par métier. Les droits, pas les consignes, empêchent un agent de tricher ou d'écrire.
do $$
declare r text;
begin
  foreach r in array array['agent_ro', 'saboteur', 'corrector', 'web_ro'] loop
    if not exists (select from pg_roles where rolname = r) then
      execute format('create role %I login', r);
    end if;
  end loop;
end $$;

revoke all on schema public from public;

grant usage on schema arena to agent_ro, saboteur, corrector;
grant select on all tables in schema arena to agent_ro, saboteur, corrector;
alter role agent_ro set default_transaction_read_only = on;
alter role agent_ro set statement_timeout = '5s';

grant usage on schema rz, secret to saboteur;
grant select on all tables in schema rz to saboteur;
grant select, insert, delete on secret.items to saboteur;
grant update on arena.fighters, arena.bouts, arena.history to saboteur;
grant insert, delete on arena.reports to saboteur;

grant update (winner_id) on arena.bouts to corrector;
grant update (result) on arena.history to corrector;
grant update (wins, losses, draws, no_contests, last_5, streak) on arena.fighters to corrector;
