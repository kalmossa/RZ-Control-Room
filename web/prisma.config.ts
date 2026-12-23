import { existsSync } from 'node:fs';
import { defineConfig } from 'prisma/config';

const envFile = new URL('../.env', import.meta.url);
if (existsSync(envFile)) process.loadEnvFile(envFile);

const { POSTGRES_PASSWORD = '', DB_HOST = '127.0.0.1', DB_PORT = '5434', DB_NAME = 'control_room' } = process.env;

// Prisma ne possède que le schéma `control`. Les données sportives sont gérées par sql/ et lues par les agents.
export default defineConfig({
	schema: 'prisma/schema.prisma',
	migrations: { path: 'prisma/migrations' },
	datasource: { url: `postgresql://owner:${POSTGRES_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}?schema=control` }
});
