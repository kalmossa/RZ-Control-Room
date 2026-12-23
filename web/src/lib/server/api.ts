import { apiKey, apiUrl } from './env';

export type Answer<T> = { ok: true; data: T } | { ok: false; message: string };

/** Appelle l'API Python. Une panne devient un message lisible, jamais une page blanche. */
export async function call<T>(path: string, body?: unknown): Promise<Answer<T>> {
	let response: Response;
	try {
		response = await fetch(apiUrl + path, {
			method: body === undefined ? 'GET' : 'POST',
			headers: { authorization: `Bearer ${apiKey}`, 'content-type': 'application/json' },
			body: body === undefined ? undefined : JSON.stringify(body),
			signal: AbortSignal.timeout(20_000)
		});
	} catch {
		return { ok: false, message: 'L’API ne répond pas. Lance « uv run rzcr api ».' };
	}
	const data = await response.json().catch(() => null);
	if (response.ok) return { ok: true, data: data as T };
	const detail = typeof data?.detail === 'string' ? data.detail : `erreur ${response.status}`;
	return { ok: false, message: detail };
}
