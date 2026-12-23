import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

// Un seul fichier de réglages pour tout le projet : le `.env` à la racine.
for (const file of [resolve('.env'), resolve('../.env')]) {
	if (existsSync(file)) {
		process.loadEnvFile(file);
		break;
	}
}

function need(name: string): string {
	const value = process.env[name];
	if (!value) throw new Error(`${name} manque : lance « uv run rzcr env »`);
	return value;
}

const { DB_HOST = '127.0.0.1', DB_PORT = '5434', DB_NAME = 'control_room' } = process.env;

export const databaseUrl = `postgresql://web_ro:${need('WEB_RO_PASSWORD')}@${DB_HOST}:${DB_PORT}/${DB_NAME}`;
export const apiUrl = process.env.API_URL ?? 'http://127.0.0.1:4200';
export const apiKey = need('API_KEY');
export const langfuseUrl = process.env.LANGFUSE_PUBLIC_KEY
	? (process.env.LANGFUSE_BASE_URL ?? 'http://127.0.0.1:3000')
	: null;
