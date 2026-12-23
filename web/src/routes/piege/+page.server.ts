import { error } from '@sveltejs/kit';
import { isDemo } from '#lib/server/replay.ts';
import { targets } from '#lib/server/story.ts';

export const load = () => {
	if (!isDemo) error(404, 'Cette page n’existe que dans la démo');
	return targets();
};
