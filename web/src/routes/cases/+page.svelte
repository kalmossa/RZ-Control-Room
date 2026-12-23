<script lang="ts">
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const waiting = $derived(data.cases.filter((c) => c.status === 'awaiting'));
</script>

<svelte:head><title>Dossiers – RZ Control Room</title></svelte:head>

{#if form?.message}<p class="error">{form.message}</p>{/if}
{#if !data.run}
	<h1>Aucun combat surveillé pour l’instant</h1>
	<p>« Surveiller la base » cherche les vraies contradictions. « Lancer une partie » lâche le saboteur sur la copie.</p>
{:else if waiting.length}
	<h1>{waiting.length} {waiting.length > 1 ? 'dossiers attendent' : 'dossier attend'} ta décision</h1>
	<p class="gap"><a class="button main" href="/cases/{waiting[0].id}">Ouvrir le premier</a></p>
{:else}
	<h1>Tout est décidé</h1>
	<p>Plus aucun dossier n’attend. Les décisions sont dans le <a href="/journal">journal</a>.</p>
{/if}

<style>
	p { margin-top: 14px; max-width: 62ch; }
	.button { display: inline-flex; align-items: center; text-decoration: none; }
</style>
