import type { Handle } from '@sveltejs/kit/hooks';
import { t } from '#lib/langue.ts';

export const handle: Handle = ({ event, resolve }) =>
	resolve(event, { transformPageChunk: ({ html }) => html.replace('%lang%', t('fr', 'en')) });
