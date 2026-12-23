import { PrismaPg } from '@prisma/adapter-pg';
import { PrismaClient } from './generated/prisma/client';
import { databaseUrl } from './env';

// Rôle web_ro : l'interface lit le suivi, et ne peut rien écrire.
export const db = new PrismaClient({
	adapter: new PrismaPg({ connectionString: databaseUrl }, { schema: 'control' })
});
