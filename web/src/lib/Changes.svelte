<script lang="ts">
	import { english, t } from './langue';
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
		winner: t('Vainqueur sur la carte', 'Winner on the card'), result: t('Résultat du combat', 'Result of the bout'), wins: t('Victoires', 'Wins'),
		losses: t('Défaites', 'Losses'), draws: t('Nuls', 'Draws'), no_contests: t('Sans décision', 'No contests'), last_5: t('5 derniers combats', 'Last 5 bouts'),
		streak: t('Série en cours', 'Current streak')
	};
	const LETTERS: Record<string, string> = english ? { W: 'W', L: 'L', D: 'D', NC: 'NC' } : { W: 'V', L: 'D', D: 'N', NC: 'SD' };

	function show(change: Change, value: string | number | null) {
		if (value === null || value === '') return t('vide', 'empty');
		if (change.field === 'winner') return resultText(String(value), bout);
		if (['result', 'last_5', 'streak'].includes(change.field))
			return String(value).replace(/NC|W|L|D/g, (x) => LETTERS[x]).replaceAll(',', ' ');
		return String(value);
	}
</script>

{#if changes.length}
	<div class="wide">
		<table>
			<thead><tr><th>{t('Où', 'Where')}</th><th>{t('Quoi', 'What')}</th><th>{t('Avant', 'Before')}</th><th>{t('Après', 'After')}</th></tr></thead>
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
	<p class="soft">{t('Rien ne change : la base dit déjà ce résultat partout.', 'Nothing changes: the database already says this everywhere.')}</p>
{/if}

<style>
	b { font-weight: 500; }
	td { white-space: nowrap; }
</style>
