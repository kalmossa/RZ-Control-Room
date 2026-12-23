<!-- Manche après manche : le saboteur apprend, qui tient encore debout ? -->
<script lang="ts">
	import { CONTENDERS } from './words';

	interface Round {
		id: string;
		round: number;
		scores: Record<string, { fixed: number; sabotages: number }>;
	}
	let { rounds }: { rounds: Round[] } = $props();
	const played = $derived(CONTENDERS.filter((c) => rounds.some((r) => r.scores[c.key])));
</script>

<div class="wide">
	<table>
		<thead><tr><th>Sabotages réparés</th>{#each rounds as r (r.id)}<th>Manche {r.round}</th>{/each}</tr></thead>
		<tbody>
			{#each played as c (c.key)}
				<tr>
					<th scope="row">{c.name}</th>
					{#each rounds as r (r.id)}
						{const s = $derived(r.scores[c.key])}
						<td>
							{#if s}
								<span class="track"><i style:width="{(100 * s.fixed) / s.sabotages}%"></i></span>
								<span class="num">{s.fixed} / {s.sabotages}</span>
							{/if}
						</td>
					{/each}
				</tr>
			{/each}
		</tbody>
	</table>
</div>

<style>
	tbody th { color: var(--ink); font-size: 16px; white-space: nowrap; }
	td { min-width: 130px; }
	.track { display: block; height: 12px; margin-bottom: 4px; background: var(--bad); }
	.track i { display: block; height: 100%; background: var(--good); border-right: 2px solid var(--ground); }
</style>
