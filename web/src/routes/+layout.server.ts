import { call } from '#lib/server/api.ts';
import { db } from '#lib/server/db.ts';
import type { LayoutServerLoad } from './$types';

export interface Activity {
	busy: boolean;
	log: string[];
	has_model: boolean;
	guard: boolean;
}

export const load: LayoutServerLoad = async ({ depends }) => {
	depends('app:activity');
	const [activity, waiting] = await Promise.all([
		call<Activity>('/activity'),
		db.case.count({ where: { status: 'awaiting' } })
	]);
	return { activity, waiting };
};
