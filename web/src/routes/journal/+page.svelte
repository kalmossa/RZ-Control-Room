<script lang="ts">
	import { resolve } from '$app/paths';
	import { t } from '#lib/langue.ts';
	import { moment, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const VERDICTS: Record<string, string> = {
		approve: t('Validé', 'Approved'),
		reject: t('Laissé tel quel', 'Left as is'),
		override: t('Corrigé autrement', 'Fixed differently')
	};
</script>

<svelte:head><title>{t('Journal', 'Log')} – RZ Control Room</title></svelte:head>

<h1>{t('Journal des décisions', 'Decision log')}</h1>
{#if !data.chain.ok}
	<p class="error">{data.chain.message}</p>
{:else if data.chain.data.broken_at}
	<p class="error">Le journal a été modifié à partir de la décision {data.chain.data.broken_at}.</p>
{:else}
	<p class="lead">
		{data.chain.data.decisions} {data.chain.data.decisions > 1 ? t('décisions', 'decisions') : t('décision', 'decision')}{t(
			', rien n’a été retouché. Chaque ligne contient l’empreinte de la précédente.',
			', nothing was tampered with. Each line carries the fingerprint of the one before.'
		)}
	</p>
{/if}

{#if data.decisions.length}
	<div class="wide">
		<table>
			<thead><tr><th>{t('Quand', 'When')}</th><th>{t('Qui', 'Who')}</th><th>{t('Combat', 'Bout')}</th><th>{t('Décision', 'Decision')}</th><th>{t('Raison', 'Reason')}</th><th>{t('Empreinte', 'Fingerprint')}</th></tr></thead>
			<tbody>
				{#each data.decisions as d (d.id)}
					<tr>
						<td class="num">{moment(d.createdAt)}</td>
						<td>{d.decidedBy}</td>
						<td><a href={resolve('/cases/[id]', { id: d.caseId })}>{d.bout.fighter1_name} {t('contre', 'vs')} {d.bout.fighter2_name}</a></td>
						<td>{VERDICTS[d.verdict]}{d.verdict === 'reject' ? '' : `, ${resultText(d.result, d.bout)}`}</td>
						<td class="reason">{d.reason}</td>
						<td><code>{d.hash}</code></td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}

<style>
	.lead, .error { margin: 12px 0 28px; max-width: 70ch; }
	td { min-width: 120px; }
	.reason { min-width: 240px; overflow-wrap: anywhere; }
</style>
