import { db } from '#lib/server/db.ts';
import { replay } from '#lib/server/replay.ts';
import type { Dossier } from '#lib/words.ts';
import type { LayoutServerLoad } from './$types';

const ORDER = ['awaiting', 'open', 'approved', 'rejected', 'closed', 'expired'];

export const load: LayoutServerLoad = async ({ depends }) => {
	depends('app:activity');
	return (await replay('dossiers', load_)) ?? { run: null, cases: [] };
};

async function load_() {
	const run = await db.run.findFirst({
		where: { kind: { in: ['bench', 'watch', 'guard'] } },
		orderBy: { startedAt: 'desc' },
		include: { cases: { include: { decision: true }, orderBy: { createdAt: 'asc' } } }
	});
	const cases = (run?.cases ?? []).map((c) => {
		const { bout } = c.dossier as unknown as Dossier;
		return { id: c.id, status: c.status, final: c.final, disputed: c.disputed, resolvedBy: c.resolvedBy, signals: c.signals, bout };
	});
	cases.sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status));
	return { run: run && { id: run.id, kind: run.kind, scanned: run.scanned, startedAt: run.startedAt }, cases };
}
