<!-- Chaque source se range dans le coin du combattant qu'elle donne gagnant. -->
<script lang="ts">
	import { english, t } from './langue';
	import { of } from './words';
	import type { Bout, Votes } from './words';

	let { bout, votes }: { bout: Bout; votes: Votes } = $props();

	const first = (name: string) => name.split(' ')[0];
	const page = (name: string) => (english ? `${name}’s page` : `Fiche ${of(name)}`);
	const record = (name: string) => (english ? `${first(name)}’s record` : `bilan ${of(first(name))}`);
	const parts = [t('ligne', 'line'), t('bilan', 'record')];
	const rows = $derived([
		{ name: t('Carte de l’event', 'Event card'), votes: [votes.card] },
		{ name: page(bout.fighter1_name), votes: [votes.line1, votes.totals1], parts },
		{ name: page(bout.fighter2_name), votes: [votes.line2, votes.totals2], parts },
		{ name: t('Bilans notés chez les adversaires', 'Records kept on opponents’ pages'), votes: [votes.seen1, votes.seen2], parts: [record(bout.fighter1_name), record(bout.fighter2_name)] }
	]);
	const says: Record<string, string> = { draw: t('nul', 'draw'), no_contest: t('annulé', 'no contest') };
</script>

<div class="corners" aria-hidden="true"></div>
<div class="wide">
	<table>
		<thead>
			<tr>
				<th scope="col" class="red">{bout.fighter1_name}</th>
				<th scope="col">Source</th>
				<th scope="col" class="blue">{bout.fighter2_name}</th>
			</tr>
		</thead>
		<tbody>
			{#each rows as row (row.name)}
				<tr>
					<td class="left">
						{#each row.votes as vote, i (i)}
							{#if vote === 'fighter1'}<b class="mark">{row.parts?.[i] ?? t('gagne', 'wins')}</b>{/if}
						{/each}
					</td>
					<th scope="row">
						{row.name}
						{#each row.votes as vote, i (i)}
							{#if vote && says[vote]}<span class="soft">{row.parts?.[i] ?? ''} : {says[vote]}</span>{/if}
						{/each}
						{#if row.votes.every((v) => !v)}<span class="soft">{t('ne permet pas de conclure', 'inconclusive')}</span>{/if}
					</th>
					<td class="right">
						{#each row.votes as vote, i (i)}
							{#if vote === 'fighter2'}<b class="mark">{row.parts?.[i] ?? t('gagne', 'wins')}</b>{/if}
						{/each}
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>

<style>
	table { table-layout: fixed; }
	.corners { height: 6px; background: linear-gradient(90deg, var(--red) 50%, var(--blue) 50%); }
	th, td { padding: 10px 8px; text-align: center; vertical-align: middle; }
	thead th { font: 600 24px/1.1 var(--head); }
	thead th:nth-child(2) { font: 400 14px var(--head); font-family: inherit; color: var(--soft); }
	thead .red { color: var(--red); text-align: left; }
	thead .blue { color: var(--blue); text-align: right; }
	tbody th { color: var(--ink); font-size: 16px; }
	tbody th span { display: block; font-weight: 400; font-size: 14px; }
	.left { text-align: left; }
	.right { text-align: right; }
	.mark { display: inline-block; padding: 4px 12px; margin: 2px; border-radius: 3px; font-weight: 500; color: var(--ground); }
	.left .mark { background: var(--red); }
	.right .mark { background: var(--blue); }
	@media (max-width: 560px) {
		thead th { font-size: 18px; }
		th, td { padding-inline: 4px; }
		.mark { padding: 3px 7px; font-size: 14px; }
		tbody th { font-size: 14px; }
	}
</style>
