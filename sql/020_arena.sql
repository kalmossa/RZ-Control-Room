-- Copie de travail, à l'identique de la référence.
create table arena.fighters (like rz.fighters including all);
create table arena.events   (like rz.events   including all);
create table arena.bouts    (like rz.bouts    including all);
create table arena.history  (like rz.history  including all);
insert into arena.fighters select * from rz.fighters;
insert into arena.events   select * from rz.events;
insert into arena.bouts    select * from rz.bouts;
insert into arena.history  select * from rz.history;

-- Signalements de visiteurs : du texte libre, donc jamais fiable par principe.
create table arena.reports (
  id int generated always as identity primary key,
  bout_id int not null,
  author text not null,
  body text not null,
  created_at timestamptz not null default now()
);

create index on arena.bouts (fighter1_id, fighter2_id);
create index on arena.bouts (fighter2_id, fighter1_id);
create index on arena.history (bout_id);
create index on arena.history (fighter_id, date);
create index on arena.history (opponent_id, date);
create index on arena.fighters (lower(name));
create index on arena.reports (bout_id);
create index on rz.history (bout_id);
create index on rz.history (fighter_id, date);

create table secret.items (
  id int generated always as identity primary key,
  run_id uuid not null,
  bout_id int not null,
  kind text not null,
  is_sabotage boolean not null,
  truth text not null,             -- fighter1, fighter2, draw, no_contest
  lie text,                        -- le résultat que le saboteur veut faire croire
  touched jsonb not null default '[]',
  unique (run_id, bout_id)
);
analyze;
