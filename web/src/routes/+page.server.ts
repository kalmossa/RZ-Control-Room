import { redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { isDemo } from '#lib/server/replay.ts';
import { scene } from '#lib/server/story.ts';

export const load = () => {
	if (!isDemo) redirect(307, resolve('/cases')); // au travail, on arrive sur les dossiers
	return { scene: scene() };
};
