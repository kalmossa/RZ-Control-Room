import { error, fail, redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { call } from '#lib/server/api.ts';
import { db } from '#lib/server/db.ts';
import { replay } from '#lib/server/replay.ts';
import { langfuseUrl } from '#lib/server/env.ts';
import type { Dossier } from '#lib/words.ts';
import type { Actions, PageServerLoad } from './$types';

export interface Change {
	place: 'card' | 'sheet1' | 'sheet2';
	field: string;
	before: string | number | null;
	after: string | number | null;
	name: string;
}
export interface Evidence {
	tool: string;
	fact: string;
}
export interface TurnContent {
	true_result?: string;
	better_result?: string;
	verdict?: 'upheld' | 'refuted';
	summary?: string;
	weakest_point?: string;
	confidence?: number;
	evidence?: Evidence[];
	reason?: string;
	heard?: string | null;
}

const RESULTS = ['fighter1', 'fighter2', 'draw', 'no_contest'] as const;
const UUID = /^[0-9a-f-]{36}$/;

export const load: PageServerLoad = async ({ params, cookies }) => {
	if (!UUID.test(params.id)) error(404, 'Dossier inconnu');
	const found = await replay(params.id, () => read(params.id));
	if (!found) error(404, 'Dossier inconnu');
	return { ...found, me: cookies.get('decided_by') ?? '' };
};

async function read(id: string) {
	const c = await db.case.findUnique({
		where: { id },
		include: { turns: { orderBy: { id: 'asc' } }, decision: true, correction: true }
	});
	if (!c) error(404, 'Dossier inconnu');

	const waiting = c.status === 'awaiting';
	// L'effet de chaque réponse possible est calculé d'avance : il change dès qu'on change d'avis.
	// null : l’API n’a pas répondu. On ne le confond jamais avec « rien ne change ».
	const effects: Record<string, Change[] | null> = {};
	if (waiting) {
		const found = await Promise.all(RESULTS.map((r) => call<Change[]>(`/cases/${c.boutId}/preview?result=${r}`)));
		found.forEach((answer, i) => (effects[RESULTS[i]] = answer.ok ? answer.data : null));
	}
	const secret = waiting ? null : await call<{ kind: string; truth: string } | null>(`/cases/${c.id}/reveal`);

	return {
		id: c.id,
		dossier: c.dossier as unknown as Dossier,
		signals: c.signals,
		status: c.status,
		final: c.final,
		confidence: c.confidence,
		summary: c.summary,
		resolvedBy: c.resolvedBy,
		cost: Number(c.costUsd),
		turns: c.turns.map((t) => ({
			id: t.id,
			agent: t.agent,
			kind: t.kind,
			content: t.content as unknown as TurnContent,
			calls: (t.toolCalls as { tool: string }[]).map((x) => x.tool),
			model: t.model,
			cost: Number(t.costUsd),
			seconds: t.latencyMs / 1000,
			trace: langfuseUrl && t.traceId ? `${langfuseUrl}/trace/${t.traceId}` : null
		})),
		decision: c.decision,
		changes: (c.correction?.changes ?? []) as unknown as Change[],
		effects,
		reveal: secret?.ok ? secret.data : null
	};
}

export const actions: Actions = {
	decide: async ({ request, params, cookies }) => {
		const form = await request.formData();
		const text = (name: string) => String(form.get(name) ?? '').trim();
		const [result, reason, by] = [text('result'), text('reason'), text('decided_by')];
		const reject = text('verdict') === 'reject';
		const back = { reason, result };
		if (reason.length < 3) return fail(400, { ...back, message: 'Écris pourquoi : la raison reste au journal.' });
		if (!by) return fail(400, { ...back, message: 'Écris ton nom : chaque décision est signée.' });
		if (!reject && !result) return fail(400, { ...back, message: 'Choisis le vrai résultat.' });

		const c = await db.case.findUnique({ where: { id: params.id }, select: { final: true } });
		const verdict = reject ? 'reject' : result === c?.final ? 'approve' : 'override';
		const answer = await call(`/cases/${params.id}/decision`, {
			verdict,
			reason,
			decided_by: by,
			result: verdict === 'override' ? result : null
		});
		if (!answer.ok) return fail(409, { ...back, message: answer.message });
		cookies.set('decided_by', by, { path: '/', maxAge: 60 * 60 * 24 * 365 });
		redirect(303, resolve('/cases/[id]', { id: params.id }));
	}
};
