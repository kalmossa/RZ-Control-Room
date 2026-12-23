import { existsSync, readFileSync, writeFileSync } from 'node:fs';

/**
 * La démo en ligne rejoue une vraie partie, sans base ni API.
 *
 * REPLAY=lire : chaque page prend ses données dans le fichier. REPLAY=ecrire : la page marche comme d'habitude, et ce
 * qu'elle a montré est gardé. Sans REPLAY, ce module ne fait rien.
 */
const mode = process.env.REPLAY;
const file = process.env.REPLAY_FILE ?? 'demo/partie.json';
const tape: Record<string, unknown> = mode && existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {};

export const isDemo = mode === 'lire';

/** Ce que contient l'enregistrement, pour les pages qui n'existent que dans la démo. */
export const recorded = <T>(key: string) => tape[key] as T | undefined;

export async function replay<T>(key: string, live: () => Promise<T>): Promise<T | undefined> {
	if (isDemo) return tape[key] as T | undefined;
	const data = await live();
	if (mode === 'ecrire') {
		tape[key] = data;
		writeFileSync(file, JSON.stringify(tape, null, '\t'));
	}
	return data;
}
