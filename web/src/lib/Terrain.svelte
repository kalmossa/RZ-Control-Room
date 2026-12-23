<!-- La partie vue du ciel : un carré par combat, au bon endroit, avec son sort. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import { t } from './langue';
	import { CONTENDERS, FATES, KINDS } from './words';

	interface Cell {
		kind: string;
		sabotage: boolean;
		case_id: string | null;
		fate: Record<string, string>;
	}
	let { cells }: { cells: Cell[] } = $props();

	const played = $derived(CONTENDERS.filter((c) => cells.some((x) => x.fate[c.key])));
	let who = $derived<string>(played.at(-1)?.key ?? 'expert');
	const fateOf = (cell: Cell) => cell.fate[who] ?? 'ordinary';
	const count = (fate: string) => cells.filter((c) => fateOf(c) === fate).length;
	const legend = $derived(Object.keys(FATES).filter((f) => count(f)));
</script>

<fieldset>
	<legend>{t('Vu par', 'Seen by')}</legend>
	{#each played as c (c.key)}
		<label><input type="radio" name="who" value={c.key} bind:group={who} /> {c.name}</label>
	{/each}
</fieldset>
<ul class="map" aria-label={t('Les combats de la partie', 'The bouts of the game')}>
	{#each cells as cell, i (i)}
		{const label = $derived(`${KINDS[cell.kind]?.name ?? cell.kind} : ${FATES[fateOf(cell)]}`)}
		<li class={fateOf(cell)} title={label}>
			{#if cell.case_id}<a href={resolve('/cases/[id]', { id: cell.case_id })} aria-label={label}></a>{/if}
		</li>
	{/each}
</ul>
<ul class="legend">
	{#each legend as fate (fate)}<li><i class={fate}></i>{FATES[fate]} <b class="num">{count(fate)}</b></li>{/each}
</ul>

<style>
	fieldset { display: flex; flex-wrap: wrap; gap: 4px 20px; margin: 0 0 16px; padding: 0; border: 0; }
	legend { float: left; margin-right: 20px; color: var(--soft); }
	label { display: inline-flex; align-items: center; gap: 8px; min-height: 32px; cursor: pointer; }
	input { width: 18px; height: 18px; accent-color: var(--ink); }
	.map { display: grid; grid-template-columns: repeat(auto-fill, minmax(26px, 1fr)); gap: 4px; }
	.map li { aspect-ratio: 1; border-radius: 3px; }
	.map a { display: block; width: 100%; height: 100%; }
	.legend { display: flex; flex-wrap: wrap; gap: 6px 24px; margin-top: 16px; }
	.legend li { display: flex; align-items: center; gap: 8px; }
	.legend b { font-weight: 500; }
	.legend i { width: 16px; height: 16px; border-radius: 3px; }
	.ordinary { background: var(--sunk); }
	.calm { border: 2px solid var(--soft); }
	.fixed { background: var(--good); }
	.doubt { background: var(--doubt); }
	.fooled, .false_alarm, .missed { background: var(--brand); }
	/* La couleur ne porte jamais seule l'information : les échecs ont aussi une barre. */
	.fooled, .false_alarm, .missed { background-image: linear-gradient(135deg, transparent 44%, #17181a 44% 56%, transparent 56%); }
</style>
