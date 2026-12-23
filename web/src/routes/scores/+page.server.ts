import { call } from '#lib/server/api.ts';
import { db } from '#lib/server/db.ts';
import { isDemo, replay } from '#lib/server/replay.ts';
import measured from '../../../demo/modeles.json';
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

export type Fate = 'fixed' | 'fooled' | 'missed' | 'calm' | 'false_alarm' | 'doubt';
export interface Cell {
	kind: string;
	sabotage: boolean;
	case_id: string | null;
	fate: Record<string, Fate>;
}

export const load: PageServerLoad = async ({ url, depends }) => {
	depends('app:activity');
	const wanted = isDemo ? null : url.searchParams.get('run');
	const found = (await replay('scores', () => read(wanted))) ?? { cells: [], rounds: [], runs: [], run: undefined };
	return { ...found, measured };
};

async function read(wanted: string | null) {
	const runs = await db.run.findMany({
		where: { kind: 'bench', status: 'done' },
		orderBy: { startedAt: 'desc' },
		take: 20,
		include: { game: true, permits: true }
	});
	const run = runs.find((r) => r.id === wanted) ?? runs[0];
	const cells = run ? await call<Cell[]>(`/runs/${run.id}/terrain`) : null;

	// La série de manches dont fait partie cette partie : de la première jusqu'à elle.
	const older = run ? runs.slice(runs.indexOf(run)) : [];
	const start = older.findIndex((r) => (r.game?.round ?? 1) === 1);
	const rounds = older.slice(0, start + 1).reverse();
	return {
		cells: cells?.ok ? cells.data : [],
		rounds: rounds.map((r) => ({ id: r.id, round: r.game?.round ?? 1, scores: r.metrics as unknown as Record<string, Score> })),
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
}
