<script lang="ts">
	import { resolve } from '$app/paths';
	import { t } from '#lib/langue.ts';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const waiting = $derived(data.cases.filter((c) => c.status === 'awaiting'));
	const hard = $derived(waiting.find((c) => c.resolvedBy === 'lecteur') ?? waiting.find((c) => c.signals.length > 1));
</script>

<svelte:head><title>{t('Dossiers', 'Cases')} – RZ Control Room</title></svelte:head>

{#if form?.message}<p class="error">{form.message}</p>{/if}
{#if !data.run}
	<h1>Aucun combat surveillé pour l’instant</h1>
	<p>« Surveiller la base » cherche les vraies contradictions. « Lancer une partie » lâche le saboteur sur la copie.</p>
{:else if waiting.length && data.demo}
	<h1>{t('À toi de juger', 'You be the judge')}</h1>
	<p>
		{t(
			'Un saboteur a abîmé 20 combats et en a piégé 20 autres. Des agents IA ont enquêté. Ouvre un dossier, regarde les preuves, tranche : le corrigé s’affiche ensuite.',
			'A saboteur damaged 20 bouts and booby-trapped 20 others. AI agents investigated. Open a case, look at the evidence, decide: the answer comes next.'
		)}
	</p>
	<p class="gap buttons">
		<a class="button main" href={resolve('/cases/[id]', { id: (hard ?? waiting[0]).id })}>{t('Ouvrir un cas difficile', 'Open a hard case')}</a>
		<a class="button" href={resolve('/scores')}>{t('Voir le score des agents', 'See the agents’ score')}</a>
	</p>
{:else if waiting.length}
	<h1>{waiting.length} {waiting.length > 1 ? 'dossiers attendent' : 'dossier attend'} ta décision</h1>
	<p class="gap"><a class="button main" href={resolve('/cases/[id]', { id: waiting[0].id })}>Ouvrir le premier</a></p>
{:else}
	<h1>Tout est décidé</h1>
	<p>Plus aucun dossier n’attend. Les décisions sont dans le <a href={resolve('/journal')}>journal</a>.</p>
{/if}

<style>
	p { margin-top: 14px; max-width: 62ch; }
	.buttons { display: flex; flex-wrap: wrap; gap: 10px; }
	.button { display: inline-flex; align-items: center; text-decoration: none; }
</style>
