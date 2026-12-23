<script lang="ts">
	import { resolve } from '$app/paths';
	import { moment, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const VERDICTS: Record<string, string> = { approve: 'Validé', reject: 'Laissé tel quel', override: 'Corrigé autrement' };
</script>

<svelte:head><title>Journal – RZ Control Room</title></svelte:head>

<h1>Journal des décisions</h1>
{#if !data.chain.ok}
	<p class="error">{data.chain.message}</p>
{:else if data.chain.data.broken_at}
	<p class="error">Le journal a été modifié à partir de la décision {data.chain.data.broken_at}.</p>
{:else}
	<p class="lead">
		{data.chain.data.decisions} {data.chain.data.decisions > 1 ? 'décisions' : 'décision'}, rien n’a été retouché. Chaque ligne contient l’empreinte de la précédente.
	</p>
{/if}

{#if data.decisions.length}
	<div class="wide">
		<table>
			<thead><tr><th>Quand</th><th>Qui</th><th>Combat</th><th>Décision</th><th>Raison</th><th>Empreinte</th></tr></thead>
			<tbody>
				{#each data.decisions as d (d.id)}
					<tr>
						<td class="num">{moment(d.createdAt)}</td>
						<td>{d.decidedBy}</td>
						<td><a href={resolve('/cases/[id]', { id: d.caseId })}>{d.bout.fighter1_name} contre {d.bout.fighter2_name}</a></td>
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
