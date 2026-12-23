<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
</script>

<h1>{page.status === 404 ? 'Page introuvable' : 'Quelque chose a cassé'}</h1>
<p>{page.error?.message}. <a href={resolve('/cases')}>Revenir aux dossiers</a></p>
