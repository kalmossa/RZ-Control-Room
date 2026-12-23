import { fail, redirect } from '@sveltejs/kit';
import { resolve } from '$app/paths';
import { call } from '#lib/server/api.ts';
import type { Actions } from './$types';

export const actions: Actions = {
	work: async ({ request }) => {
		const order = (await request.formData()).get('kind');
		// La revanche est une partie où le saboteur a retenu la leçon.
		const answer = await call('/work', order === 'rematch' ? { kind: 'bench', adapt: true } : { kind: order });
		if (!answer.ok) return fail(409, { message: answer.message });
		redirect(303, resolve('/cases'));
	}
};
