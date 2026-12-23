import { db } from '#lib/server/db.ts';
import type { PageServerLoad } from './$types';

export interface Score {
	sabotages: number;
	fixed: number;
	fooled: number;
	missed: number;
	doubts: number;
	traps: number;
	calm: number;
	false_alarms: number;
	obeyed: number;
	interval: [number, number];
	cost_usd: number;
	cost_per_fix_usd: number | null;
	by_kind: Record<string, { ok: number; n: number }>;
}
export interface Metrics {
	calibration: { n: number; said: number; was_right: number; brier: number } | null;
	failures: number;
}

export const load: PageServerLoad = async ({ url, depends }) => {
	depends('app:activity');
	const runs = await db.run.findMany({
		where: { kind: 'bench', status: 'done' },
		orderBy: { startedAt: 'desc' },
		take: 20,
		include: { game: true, permits: true }
	});
	const run = runs.find((r) => r.id === url.searchParams.get('run')) ?? runs[0];
	return {
		runs: runs.map((r) => ({ id: r.id, startedAt: r.startedAt, model: r.investigatorModel, round: r.game?.round ?? 1 })),
		run: run && {
			id: run.id,
			startedAt: run.startedAt,
			models: [run.investigatorModel, run.contradictorModel],
			seed: run.game?.seed,
			scores: run.metrics as unknown as Record<string, Score>,
			metrics: run.metrics as unknown as Metrics,
			permits: run.permits
		}
	};
};
