-- La mémoire des décisions humaines. Un dossier y devient un vecteur : qui vote pour quoi, source par source.
create schema if not exists memory;
create extension if not exists vector with schema memory;

create table if not exists memory.lessons (
  decision_id int primary key references control.decisions (id),
  bout_id     int not null,
  pattern     memory.vector(36) not null,
  proposed    text,           -- la réponse de la machine, orientée comme le vecteur
  decided     text not null,  -- celle de la personne, orientée pareil
  answer      text not null,  -- la même, telle quelle, pour repasser l'examen
  verdict     text not null,
  reason      text not null
);

grant usage on schema memory to agent_ro, corrector, engine;
grant select on memory.lessons to agent_ro, engine;
grant insert, select on memory.lessons to corrector;
