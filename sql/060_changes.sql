-- La boîte d'envoi : chaque changement de résultat y est noté dans la même transaction que le changement lui-même.
-- Un relais la vide ensuite vers Kafka. Si Kafka est éteint, rien n'est perdu : les lignes attendent.
create table if not exists arena.changes (
  id bigint generated always as identity primary key,
  bout_id int not null,
  source text not null,              -- card, sheet, report
  author text not null,              -- le rôle PostgreSQL qui a écrit
  at timestamptz not null default clock_timestamp(),
  sent_at timestamptz
);
create index if not exists changes_waiting on arena.changes (id) where sent_at is null;

-- « security definer » : celui qui écrit un résultat n'a aucun droit sur la boîte, et ne peut donc pas l'effacer.
create or replace function arena.note_change() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into arena.changes (bout_id, source, author)
  select n, tg_argv[1], session_user from (select (to_jsonb(new) ->> tg_argv[0])::int as n) x where n is not null;
  return null;
end $$;
revoke all on function arena.note_change() from public;

create or replace trigger card_changed after update on arena.bouts
  for each row when (old.winner_id is distinct from new.winner_id)
  execute function arena.note_change('id', 'card');
create or replace trigger sheet_changed after update on arena.history
  for each row when (old.result is distinct from new.result)
  execute function arena.note_change('bout_id', 'sheet');
create or replace trigger report_arrived after insert on arena.reports
  for each row execute function arena.note_change('bout_id', 'report');

revoke all on arena.changes from agent_ro, saboteur, corrector;
grant select, update (sent_at) on arena.changes to engine;
