import { error } from '@sveltejs/kit';
import { isDemo } from '#lib/server/replay.ts';
import { challenge } from '#lib/server/story.ts';

export const load = () => {
	if (!isDemo) error(404, 'Le défi n’existe que dans la démo');
	return { cases: challenge() };
};
