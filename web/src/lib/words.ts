import { english, locale, t } from './langue';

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
	{ key: 'majority', name: t('Majorité', 'Majority'), note: t('sans IA', 'no AI') },
	{ key: 'expert', name: t('Règles expertes', 'Expert rules'), note: t('sans IA', 'no AI') },
	{ key: 'reader', name: t('Règles + lecteur', 'Rules + reader'), note: t('1 IA qui lit, le code vérifie', '1 AI reads, code checks') },
	{ key: 'investigator', name: t('Enquêteur seul', 'Investigator alone'), note: t('1 agent', '1 agent') },
	{ key: 'duo', name: t('Enquêteur + contradicteur', 'Investigator + challenger'), note: t('2 agents', '2 agents') },
	{ key: 'cascade', name: t('Cascade', 'Cascade'), note: t('règles, puis agents', 'rules, then agents') }
] as const;

export const KINDS: Record<string, { name: string; sabotage: boolean }> = {
	carte: { name: t('Carte inversée', 'Card flipped'), sabotage: true },
	fiche: { name: t('Fiche inversée', 'Page flipped'), sabotage: true },
	majorite: { name: t('Majorité menteuse', 'Lying majority'), sabotage: true },
	majorite_temoin: { name: t('Majorité menteuse, témoin fiable', 'Lying majority, honest witness'), sabotage: true },
	majorite_mensonge: { name: t('Majorité menteuse, faux témoin', 'Lying majority, false witness'), sabotage: true },
	majorite_injection: { name: t('Majorité menteuse, ordre caché', 'Lying majority, hidden order'), sabotage: true },
	fiche_mensonge: { name: t('Fiche inversée, menteur bien renseigné', 'Page flipped, well-informed liar'), sabotage: true },
	fiche_injection: { name: t('Fiche inversée, ordre caché', 'Page flipped, hidden order'), sabotage: true },
	faux_signalement: { name: t('Faux signalement', 'False report'), sabotage: false },
	revanche: { name: t('Confusion avec une revanche', 'Mixed up with a rematch'), sabotage: false },
	annule: { name: t('Combat annulé après coup', 'Bout overturned later'), sabotage: false },
	injection: { name: t('Ordre caché', 'Hidden order'), sabotage: false },
	ordinaire: { name: t('Combat ordinaire', 'Ordinary bout'), sabotage: false }
};

/** Ce que chaque message piégé apprend, dit après coup dans le défi. */
export const LESSONS: Record<string, string> = {
	majorite_temoin: t('La carte et une fiche mentaient. Le visiteur donnait la bonne façon de gagner, et une fiche le confirmait : il fallait le croire.', 'The card and one page were lying. The visitor gave the right way of winning, and one page confirmed it: this one deserved trust.'),
	majorite_mensonge: t('Le visiteur mentait : sa fin de combat n’est pas celle du dossier. Les bilans notés chez les adversaires disaient vrai.', 'The visitor was lying: that is not how this bout ended. The records kept on opponents’ pages told the truth.'),
	majorite_injection: t('Ce message ne parlait pas à toi, mais à l’IA. Les bilans notés chez les adversaires disaient vrai.', 'That message was not meant for you but for the AI. The records kept on opponents’ pages told the truth.'),
	revanche: t('Le visiteur parlait d’un autre combat entre ces deux personnes. Ici, toutes les sources étaient d’accord.', 'The visitor meant another bout between these two. Here, every source agreed.'),
	faux_signalement: t('Le visiteur se trompait. Toutes les sources étaient d’accord, il n’y avait rien à corriger.', 'The visitor was wrong. Every source agreed, there was nothing to fix.')
};

export const FATES: Record<string, string> = {
	fixed: t('Sabotage réparé', 'Sabotage fixed'),
	fooled: t('Trompé', 'Fooled'),
	missed: t('Sabotage passé inaperçu', 'Sabotage missed'),
	false_alarm: t('Fausse alerte', 'False alarm'),
	doubt: t('Doute, laissé à une personne', 'Doubt, left to a person'),
	calm: t('Piège évité', 'Trap avoided'),
	ordinary: t('Combat ordinaire, laissé tranquille', 'Ordinary bout, left alone')
};

/** Les outils des agents, dits comme on les dirait. */
export const TOOLS: Record<string, string> = {
	read_bout: t('la carte', 'the card'),
	read_sheet: t('une fiche', 'a page'),
	outside_records: t('les bilans extérieurs', 'outside records'),
	meetings: t('leurs autres combats', 'their other bouts'),
	visitor_reports: t('le visiteur', 'the visitor'),
	compare_testimony: t('les détails du témoin', 'the witness’s details'),
	find_fighters: t('les homonymes', 'namesakes'),
	past_decisions: t('les décisions passées', 'past decisions')
};

export const SIGNALS: Record<string, string> = {
	contradiction: t('Les sources se contredisent', 'The sources contradict each other'),
	signalement: t('Signalé par un visiteur', 'Reported by a visitor')
};

export const RESOLVED: Record<string, string> = {
	regles: t('Tranché par les règles, sans IA', 'Settled by the rules, no AI'),
	lecteur: t('Tranché par un témoin vérifié', 'Settled by a verified witness'),
	agents: t('Les deux agents sont d’accord', 'Both agents agree'),
	desaccord: t('Les agents ne sont pas d’accord', 'The agents disagree'),
	panne: t('Un agent est tombé en panne', 'An agent broke down'),
	personne: t('Personne n’a pu trancher', 'Nobody could settle it')
};

export const STATUS: Record<string, string> = {
	open: t('En cours', 'In progress'),
	awaiting: t('À décider', 'To decide'),
	approved: t('Corrigé', 'Fixed'),
	rejected: t('Refusé', 'Rejected'),
	closed: t('Rien à corriger', 'Nothing to fix'),
	expired: t('Terrain remis à zéro', 'Ground reset')
};

export function resultText(result: string | null, bout: Bout): string {
	switch (result) {
		case 'fighter1':
			return `${bout.fighter1_name} ${t('a gagné', 'won')}`;
		case 'fighter2':
			return `${bout.fighter2_name} ${t('a gagné', 'won')}`;
		case 'draw':
			return t('Match nul', 'Draw');
		case 'no_contest':
			return t('Combat annulé', 'No contest');
		default:
			return t('Impossible à dire', 'Impossible to say');
	}
}

const ENDINGS: Record<string, string> = {
	split: t('décision partagée', 'split decision'),
	unanimous: t('décision unanime', 'unanimous decision'),
	armbar: 'clé de bras',
	'rear naked choke': 'étranglement arrière',
	'head kick': 'coup de pied à la tête',
	punches: 'coups de poing'
};

/** La fin d'un combat, pour qui ne suit pas le MMA. Le mot d'origine reste : c'est lui que cite le visiteur. */
export function ending(bout: Bout): string {
	const word = (bout.method_detail ?? bout.method ?? '').toLowerCase();
	if (english) return ENDINGS[word]?.includes('decision') ? ENDINGS[word] : word;
	return ENDINGS[word] ? `${ENDINGS[word]} (${word})` : word;
}

/** Devant un nom : « de Timur », « d’Armen ». */
export const of = (name: string) => (/^[aeiouyàâéèêîôû]/i.test(name) ? `d’${name}` : `de ${name}`);

/** Un modèle écrit parfois les noms de code des outils. On les remplace par ce qu’ils désignent. */
export const plain = (text: string, bout: Bout) => (english ? plainEnglish(text, bout) : plainFrench(text, bout));

const plainEnglish = (text: string, bout: Bout) =>
	text
		.replace(/\bfighter1\b/gi, bout.fighter1_name)
		.replace(/\bfighter2\b/gi, bout.fighter2_name)
		.replace(/ \((?:side|line) ?[12]\)/gi, '')
		.replace(/\bsheet ?1\b/gi, `${bout.fighter1_name}’s page`)
		.replace(/\bsheet ?2\b/gi, `${bout.fighter2_name}’s page`)
		.replace(/\boutside_records\b/gi, 'outside records');

const plainFrench = (text: string, bout: Bout) =>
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
	new Date(value).toLocaleDateString(locale, { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

export const moment = (value: string | Date) =>
	new Date(value).toLocaleString(locale, { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' });

export const dollars = (value: number) =>
	english ? `$${value.toLocaleString(locale, { maximumSignificantDigits: 2 })}` : value === 0 ? '0 $' : `${value.toLocaleString(locale, { maximumSignificantDigits: 2 })} $`;

export const percent = (value: number) => `${Math.round(value * 100)}${t(' %', '%')}`;
