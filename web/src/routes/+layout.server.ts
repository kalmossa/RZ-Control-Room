import { error } from '@sveltejs/kit';
import { call } from '#lib/server/api.ts';
import { db } from '#lib/server/db.ts';
import { isDemo, replay } from '#lib/server/replay.ts';
import type { LayoutServerLoad } from './$types';

export interface Activity {
	busy: boolean;
	log: string[];
	has_model: boolean;
	guard: boolean;
}

export const load: LayoutServerLoad = async ({ depends }) => {
	depends('app:activity');
	const found = await replay('accueil', async () => {
		const [activity, waiting] = await Promise.all([
			call<Activity>('/activity'),
			db.case.count({ where: { status: 'awaiting' } })
		]);
		return { activity, waiting };
	});
	if (!found) error(500, 'La démo est incomplète');
	return { ...found, demo: isDemo };
};
