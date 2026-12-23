import { PrismaPg } from '@prisma/adapter-pg';
import { PrismaClient } from './generated/prisma/client';
import { databaseUrl } from './env';

// Rôle web_ro : l'interface lit le suivi, et ne peut rien écrire.
export const db = new PrismaClient({
	// Prisma lit les heures comme si la base était en UTC : sans ce réglage, un PostgreSQL à l'heure de Paris décale tout.
	adapter: new PrismaPg({ connectionString: databaseUrl, options: '-c timezone=UTC' }, { schema: 'control' })
});
