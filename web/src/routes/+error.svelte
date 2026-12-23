<script lang="ts">
	import { resolve } from '$app/paths';
	import { t } from '#lib/langue.ts';
	import { page } from '$app/state';
</script>

<h1>{page.status === 404 ? t('Page introuvable', 'Page not found') : t('Quelque chose a cassé', 'Something broke')}</h1>
<p>{page.error?.message}. <a href={resolve('/cases')}>{t('Revenir aux dossiers', 'Back to the cases')}</a></p>
