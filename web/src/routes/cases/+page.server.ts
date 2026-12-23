import { fail, redirect } from '@sveltejs/kit';
import { call } from '#lib/server/api.ts';
import type { Actions } from './$types';

export const actions: Actions = {
	work: async ({ request }) => {
		const kind = (await request.formData()).get('kind');
		const answer = await call('/work', { kind });
		if (!answer.ok) return fail(409, { message: answer.message });
		redirect(303, '/cases');
	}
};
