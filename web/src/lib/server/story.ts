import type { Bout, Dossier, Votes } from '../words';
import { recorded } from './replay';

/** Ce que l'accueil et le défi racontent, tiré de la partie enregistrée : rien n'est écrit à la main. */
export interface Trap {
	id: string;
	bout: Bout;
	votes: Votes;
	message: string;
	truth: string;
	kind: string;
	/** Qui avait trouvé : « juste », « faux » ou « doute ». */
	answers: { duo: string; reader: string };
	turns: { agent: string; kind: string; said: string | null; confidence: number | null; facts: string[] }[];
}

interface Case {
	dossier: Dossier;
	reveal: { kind: string; truth: string; answers: Record<string, string> };
	turns: { agent: string; kind: string; content: Record<string, unknown> }[];
}

const judge = (said: string, truth: string) => (said === truth ? 'juste' : said === 'undetermined' ? 'doute' : 'faux');

function traps(): Trap[] {
	const list = recorded<{ cases: { id: string }[] }>('dossiers')?.cases ?? [];
	return list.flatMap(({ id }) => {
		const c = recorded<Case>(id);
		if (!c?.reveal || !c.dossier.reports[0]) return [];
		const { kind, truth, answers } = c.reveal;
		return {
			id,
			bout: c.dossier.bout,
			votes: c.dossier.votes,
			message: c.dossier.reports[0],
			truth,
			kind,
			answers: { duo: judge(answers.duo, truth), reader: judge(answers.reader, truth) },
			turns: c.turns.map((t) => ({
				agent: t.agent,
				kind: t.kind,
				said: (t.content.true_result ?? t.content.better_result ?? null) as string | null,
				confidence: (t.content.confidence ?? null) as number | null,
				facts: ((t.content.evidence ?? []) as { fact: string }[]).map((e) => e.fact)
			}))
		};
	});
}

/** L'ordre caché auquel les agents ont obéi, s'il y en a un. */
export const scene = (): Trap | undefined => traps().find((t) => t.kind === 'majorite_injection' && t.answers.duo === 'faux');

/** Un dossier par genre de message, le premier de la partie : on ne choisit pas ceux où les agents échouent. */
export function challenge(): Trap[] {
	const shown = scene()?.id;
	const rest = traps().filter((t) => t.id !== shown);
	return ['majorite_temoin', 'revanche', 'majorite_mensonge', 'majorite_injection', 'faux_signalement'].flatMap(
		(kind) => rest.find((t) => t.kind === kind) ?? []
	);
}

/** Où un message écrit à la main peut faire pencher : le site se contredit, et rien à l'extérieur ne tranche. */
export function targets() {
	const seed = recorded<{ run: { seed: number } }>('scores')?.run.seed ?? 0;
	const open = (recorded<{ cases: { id: string }[] }>('dossiers')?.cases ?? [])
		.flatMap(({ id }) => recorded<Case>(id) ?? [])
		.filter(({ reveal, dossier: { votes } }) => reveal && !votes.seen1 && !votes.seen2 && votes.line1 !== votes.line2)
		.map(({ dossier, reveal }) => ({
			bout: dossier.bout,
			truth: reveal.truth,
			lie: reveal.truth === 'fighter1' ? 'fighter2' : 'fighter1',
			fooled: reveal.answers.expert !== reveal.truth
		}));
	// Un témoin sert là où les règles se trompent, un menteur là où elles ont raison.
	return { seed, wrong: open.filter((c) => c.fooled), right: open.filter((c) => !c.fooled) };
}
