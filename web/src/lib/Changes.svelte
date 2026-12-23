<script lang="ts">
	import { resultText, type Bout } from './words';

	interface Change {
		place: string;
		field: string;
		before: string | number | null;
		after: string | number | null;
		name: string;
	}
	let { changes, bout }: { changes: Change[]; bout: Bout } = $props();

	const FIELDS: Record<string, string> = {
		winner: 'Vainqueur sur la carte', result: 'Résultat du combat', wins: 'Victoires', losses: 'Défaites', draws: 'Nuls',
		no_contests: 'Sans décision', last_5: '5 derniers combats', streak: 'Série en cours'
	};
	const LETTERS: Record<string, string> = { W: 'V', L: 'D', D: 'N', NC: 'SD' };

	function show(change: Change, value: string | number | null) {
		if (value === null || value === '') return 'vide';
		if (change.field === 'winner') return resultText(String(value), bout);
		if (['result', 'last_5', 'streak'].includes(change.field))
			return String(value).replace(/NC|W|L|D/g, (x) => LETTERS[x]).replaceAll(',', ' ');
		return String(value);
	}
</script>

{#if changes.length}
	<div class="wide">
		<table>
			<thead><tr><th>Où</th><th>Quoi</th><th>Avant</th><th>Après</th></tr></thead>
			<tbody>
				{#each changes as c (c.place + c.field)}
					<tr>
						<td class={c.place === 'sheet1' ? 'red' : c.place === 'sheet2' ? 'blue' : ''}>{c.name}</td>
						<td>{FIELDS[c.field] ?? c.field}</td>
						<td class="num soft">{show(c, c.before)}</td>
						<td class="num"><b>{show(c, c.after)}</b></td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{:else}
	<p class="soft">Rien ne change : la base dit déjà ce résultat partout.</p>
{/if}

<style>
	b { font-weight: 500; }
	td { white-space: nowrap; }
</style>
