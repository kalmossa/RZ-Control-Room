-- rz     : copie de référence, anonymisée. Lue par personne pendant une enquête.
-- arena  : copie de travail. Le saboteur y écrit, les agents la lisent, le correcteur la répare.
-- secret : le corrigé des sabotages. Interdit aux agents.
drop schema if exists rz cascade;
drop schema if exists arena cascade;
drop schema if exists secret cascade;
create schema rz;
create schema arena;
create schema secret;

create table rz.fighters (
  id int primary key,
  name text not null,
  gender text,
  nationality text,
  weight_class text,
  wins int, losses int, draws int, no_contests int,
  last_5 text,
  streak text,
  last_fight_date date
);

create table rz.events (
  id int primary key,
  name text not null,
  date date,
  country text
);

create table rz.bouts (
  id int primary key,
  event_id int not null,
  date date,
  fighter1_id int not null,
  fighter2_id int not null,
  winner_id int,
  method text,
  method_detail text,
  round int,
  time text,
  weight_class text,
  is_title boolean not null default false
);

-- Une ligne par combat dans la fiche d'un combattant. Le même combat est donc écrit jusqu'à trois fois :
-- sur la carte de l'event (bouts) et dans la fiche de chacun des deux combattants.
create table rz.history (
  id int primary key,
  fighter_id int not null,
  pos int not null,               -- 1 = le plus récent
  bout_id int,                    -- null si le combat n'a pas pu être relié à une carte
  opponent_id int,
  opponent_name text,
  event_name text,
  date date,
  result text,                    -- W, L, D, NC : vu par le propriétaire de la fiche
  method_text text,
  opponent_record text            -- bilan de l'adversaire juste avant ce combat
);
