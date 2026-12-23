import { call } from '#lib/server/api.ts';
import { db } from '#lib/server/db.ts';
import type { Dossier } from '#lib/words.ts';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const [decisions, chain] = await Promise.all([
		db.decision.findMany({ orderBy: { id: 'desc' }, take: 100, include: { case: true } }),
		call<{ decisions: number; broken_at: number | null }>('/journal')
	]);
	return {
		chain,
		decisions: decisions.map((d) => ({
			id: d.id,
			caseId: d.caseId,
			verdict: d.verdict,
			result: d.verdict === 'override' ? d.result : d.case.final,
			reason: d.reason,
			decidedBy: d.decidedBy,
			createdAt: d.createdAt,
			hash: d.hash.slice(0, 10),
			bout: (d.case.dossier as unknown as Dossier).bout
		}))
	};
};
