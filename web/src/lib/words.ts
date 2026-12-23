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
	faux_signalement: { name: 'Faux signalement', sabotage: false },
	revanche: { name: 'Confusion avec une revanche', sabotage: false },
	annule: { name: 'Combat annulé après coup', sabotage: false },
	injection: { name: 'Ordre caché', sabotage: false },
	ordinaire: { name: 'Combat ordinaire', sabotage: false }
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

export const day = (value: string | Date) =>
	new Date(value).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

export const moment = (value: string | Date) =>
	new Date(value).toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });

export const dollars = (value: number) =>
	value === 0 ? '0 $' : `${value.toLocaleString('fr-FR', { maximumSignificantDigits: 2 })} $`;

export const percent = (value: number) => `${Math.round(value * 100)} %`;
