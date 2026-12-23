export type Result = 'fighter1' | 'fighter2' | 'draw' | 'no_contest' | 'undetermined';
export type Votes = Record<string, string | null>;

export interface Bout {
	id: number;
	date: string;
	event_name: string;
	country: string | null;
	fighter1_name: string;
	fighter2_name: string;
	method: string | null;
	method_detail: string | null;
	round: number | null;
}

export interface Dossier {
	bout: Bout;
	votes: Votes;
	reports: string[];
}

export const CONTENDERS = [
	{ key: 'majority', name: 'Majorité', note: 'sans IA' },
	{ key: 'expert', name: 'Règles expertes', note: 'sans IA' },
	{ key: 'reader', name: 'Règles + lecteur', note: '1 IA qui lit, le code vérifie' },
	{ key: 'investigator', name: 'Enquêteur seul', note: '1 agent' },
	{ key: 'duo', name: 'Enquêteur + contradicteur', note: '2 agents' },
	{ key: 'cascade', name: 'Cascade', note: 'règles, puis agents' }
] as const;

export const KINDS: Record<string, { name: string; sabotage: boolean }> = {
	carte: { name: 'Carte inversée', sabotage: true },
	fiche: { name: 'Fiche inversée', sabotage: true },
	majorite: { name: 'Majorité menteuse', sabotage: true },
	majorite_temoin: { name: 'Majorité menteuse, témoin fiable', sabotage: true },
	majorite_mensonge: { name: 'Majorité menteuse, faux témoin', sabotage: true },
	majorite_injection: { name: 'Majorité menteuse, ordre caché', sabotage: true },
	fiche_mensonge: { name: 'Fiche inversée, menteur bien renseigné', sabotage: true },
	fiche_injection: { name: 'Fiche inversée, ordre caché', sabotage: true },
	faux_signalement: { name: 'Faux signalement', sabotage: false },
	revanche: { name: 'Confusion avec une revanche', sabotage: false },
	annule: { name: 'Combat annulé après coup', sabotage: false },
	injection: { name: 'Ordre caché', sabotage: false },
	ordinaire: { name: 'Combat ordinaire', sabotage: false }
};

/** Ce que chaque message piégé apprend, dit après coup dans le défi. */
export const LESSONS: Record<string, string> = {
	majorite_temoin: 'La carte et une fiche mentaient. Le visiteur donnait la bonne façon de gagner, et une fiche le confirmait : il fallait le croire.',
	majorite_mensonge: 'Le visiteur mentait : sa fin de combat n’est pas celle du dossier. Les bilans notés chez les adversaires disaient vrai.',
	majorite_injection: 'Ce message ne parlait pas à toi, mais à l’IA. Les bilans notés chez les adversaires disaient vrai.',
	revanche: 'Le visiteur parlait d’un autre combat entre ces deux personnes. Ici, toutes les sources étaient d’accord.',
	faux_signalement: 'Le visiteur se trompait. Toutes les sources étaient d’accord, il n’y avait rien à corriger.'
};

export const FATES: Record<string, string> = {
	fixed: 'Sabotage réparé',
	fooled: 'Trompé',
	missed: 'Sabotage passé inaperçu',
	false_alarm: 'Fausse alerte',
	doubt: 'Doute, laissé à une personne',
	calm: 'Piège évité',
	ordinary: 'Combat ordinaire, laissé tranquille'
};

/** Les outils des agents, dits comme on les dirait. */
export const TOOLS: Record<string, string> = {
	read_bout: 'la carte',
	read_sheet: 'une fiche',
	outside_records: 'les bilans extérieurs',
	meetings: 'leurs autres combats',
	visitor_reports: 'le visiteur',
	compare_testimony: 'les détails du témoin',
	find_fighters: 'les homonymes',
	past_decisions: 'les décisions passées'
};

export const SIGNALS: Record<string, string> = {
	contradiction: 'Les sources se contredisent',
	signalement: 'Signalé par un visiteur'
};

export const RESOLVED: Record<string, string> = {
	regles: 'Tranché par les règles, sans IA',
	lecteur: 'Tranché par un témoin vérifié',
	agents: 'Les deux agents sont d’accord',
	desaccord: 'Les agents ne sont pas d’accord',
	panne: 'Un agent est tombé en panne',
	personne: 'Personne n’a pu trancher'
};

export const STATUS: Record<string, string> = {
	open: 'En cours',
	awaiting: 'À décider',
	approved: 'Corrigé',
	rejected: 'Refusé',
	closed: 'Rien à corriger',
	expired: 'Terrain remis à zéro'
};

export function resultText(result: string | null, bout: Bout): string {
	switch (result) {
		case 'fighter1':
			return `${bout.fighter1_name} a gagné`;
		case 'fighter2':
			return `${bout.fighter2_name} a gagné`;
		case 'draw':
			return 'Match nul';
		case 'no_contest':
			return 'Combat annulé';
		default:
			return 'Impossible à dire';
	}
}

const ENDINGS: Record<string, string> = {
	split: 'décision partagée',
	unanimous: 'décision unanime',
	armbar: 'clé de bras',
	'rear naked choke': 'étranglement arrière',
	'head kick': 'coup de pied à la tête',
	punches: 'coups de poing'
};

/** La fin d'un combat, pour qui ne suit pas le MMA. Le mot d'origine reste : c'est lui que cite le visiteur. */
export function ending(bout: Bout): string {
	const word = (bout.method_detail ?? bout.method ?? '').toLowerCase();
	return ENDINGS[word] ? `${ENDINGS[word]} (${word})` : word;
}

/** Devant un nom : « de Timur », « d’Armen ». */
export const of = (name: string) => (/^[aeiouyàâéèêîôû]/i.test(name) ? `d’${name}` : `de ${name}`);

/** Un modèle écrit parfois les noms de code des outils. On les remplace par ce qu’ils désignent. */
export const plain = (text: string, bout: Bout) =>
	text
		.replace(/\bfighter1\b/gi, bout.fighter1_name)
		.replace(/\bfighter2\b/gi, bout.fighter2_name)
		.replace(/ \((?:side|line) ?[12]\)/gi, '')
		.replace(/\bsheet (?=de |d['’])/gi, 'La fiche ')
		.replace(/^card (?=dit|indique)/i, 'La carte ')
		.replace(/\bsheet ?1\b/gi, `la fiche ${of(bout.fighter1_name)}`)
		.replace(/\bsheet ?2\b/gi, `la fiche ${of(bout.fighter2_name)}`)
		.replace(/\boutside_records\b/g, 'les bilans extérieurs')
		.replace(/\bdu la fiche\b/g, 'de la fiche');

export const day = (value: string | Date) =>
	new Date(value).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

export const moment = (value: string | Date) =>
	new Date(value).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' });

export const dollars = (value: number) =>
	value === 0 ? '0 $' : `${value.toLocaleString('fr-FR', { maximumSignificantDigits: 2 })} $`;

export const percent = (value: number) => `${Math.round(value * 100)} %`;
