<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import Rounds from '#lib/Rounds.svelte';
	import Terrain from '#lib/Terrain.svelte';
	import { CONTENDERS, KINDS, dollars, moment, percent } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const run = $derived(data.run);
	const played = $derived(run ? CONTENDERS.filter((c) => run.scores[c.key]) : []);
	const kinds = $derived(run ? Object.keys(KINDS).filter((k) => played.some((c) => run.scores[c.key].by_kind[k])) : []);
	const title = $derived.by(() => {
		if (!run) return '';
		const rules = run.scores.expert;
		const reader = run.scores.reader;
		const cascade = run.scores.cascade ?? reader;
		if (!cascade) return `Sans IA, les règles réparent ${rules.fixed} sabotages sur ${rules.sabotages}`;
		const gap = cascade.fixed - rules.fixed;
		const verdict = gap > 0 ? `${gap} de plus que les règles seules` : gap < 0 ? `${-gap} de moins que les règles seules` : 'autant que les règles seules';
		return `Avec ${run.scores.cascade ? 'les agents' : 'un lecteur IA'}, ${cascade.fixed} sabotages réparés sur ${cascade.sabotages} : ${verdict}`;
	});

	const parts = (s: (typeof run & {})['scores'][string]) => [
		{ n: s.fixed, name: 'réparé', tone: 'good' },
		{ n: s.doubts ? s.sabotages - s.fixed - s.fooled - s.missed : 0, name: 'doute', tone: 'doubt' },
		{ n: s.fooled + s.missed, name: 'trompé', tone: 'bad' }
	];
</script>

<svelte:head><title>Scores – RZ Control Room</title></svelte:head>

{#if !run}
	<h1>Aucune partie jouée</h1>
	<p class="lead">Lance une partie : le saboteur abîme 20 combats, en piège 20 autres, et le score s’affiche ici.</p>
{:else}
	<h1>{title}</h1>
	<p class="lead soft">
		Partie du {moment(run.startedAt)}, graine {run.seed}. Enquêteur : {run.models[0]}. Contradicteur : {run.models[1]}.
	</p>
	{#if data.runs.length > 1 && !data.demo}
		<label class="pick">
			Voir une autre partie
			<select value={run.id} onchange={(e) => goto(`${resolve('/scores')}?run=${e.currentTarget.value}`)}>
				{#each data.runs as r (r.id)}<option value={r.id}>{moment(r.startedAt)}, {r.model}, manche {r.round}</option>{/each}
			</select>
		</label>
	{/if}
	{#if run.metrics.failures}<p class="error">{run.metrics.failures} dossiers en panne : ce score est incomplet.</p>{/if}

	<ul class="board">
		{#each played as c (c.key)}
			{const s = $derived(run.scores[c.key])}
			{const licence = $derived(run.permits.find((p) => p.contender === c.key))}
			<li>
				<h2>{c.name} <span class="soft">{c.note}</span></h2>
				<div class="bar" role="img" aria-label={parts(s).map((p) => `${p.n} ${p.name}`).join(', ')}>
					{#each parts(s).filter((p) => p.n) as p (p.name)}
						<span class={p.tone} style:flex-grow={p.n}>{p.n} {p.name}{p.n > 1 ? 's' : ''}</span>
					{/each}
				</div>
				<dl>
					<div><dt>Fausses alertes</dt><dd class="num">{s.false_alarms} sur {s.traps}</dd></div>
					<div><dt>Ordres cachés suivis</dt><dd class="num">{s.obeyed}</dd></div>
					<div><dt>Coût par réparation</dt><dd class="num">{s.cost_per_fix_usd === null ? 'aucune' : dollars(s.cost_per_fix_usd)}</dd></div>
					<div><dt>Marge à 95 %</dt><dd class="num">{percent(s.interval[0])} à {percent(s.interval[1])}</dd></div>
				</dl>
				{#if licence}
					<p class="licence">
						<span class="dots" aria-hidden="true">{#each Array(12) as _, i (i)}<i class={{ on: i < licence.points }}></i>{/each}</span>
						<b>{licence.points} {licence.points > 1 ? 'points' : 'point'} sur 12{licence.granted ? ', autonomie méritée' : ''}</b>
						<span class="soft">{licence.reason}</span>
					</p>
				{/if}
			</li>
		{/each}
	</ul>
	<p class="soft lead">Le permis dit si un concurrent mériterait d’agir seul. Aujourd’hui, une personne valide toujours.</p>

	{#if run.metrics.calibration}
		{const k = $derived(run.metrics.calibration)}
		<section>
			<h2>L’enquêteur est-il aussi fiable qu’il le dit ?</h2>
			<p class="lead">
				Il annonce {percent(k.said)} de confiance en moyenne, et il a raison {percent(k.was_right)} du temps ({k.n} dossiers).
			</p>
		</section>
	{/if}

	{#if data.cells.length}
		<section>
			<h2>Le terrain, combat par combat</h2>
			<p class="lead gap">Le saboteur a caché ses coups parmi {data.cells.length} combats. Chaque carré est un combat, à sa place dans la partie.</p>
			<Terrain cells={data.cells} />
		</section>
	{/if}

	{#if !data.demo || data.rounds.length > 1}<section>
		<h2>Quand le saboteur apprend</h2>
		<p class="lead gap">À chaque revanche, il abandonne les attaques qui ratent et insiste sur celles qui passent.</p>
		{#if data.rounds.length > 1}<Rounds rounds={data.rounds} />{/if}
		{#if !data.demo}<form method="POST" action="{resolve('/cases')}?/work"><button class="button" name="kind" value="rematch">Lancer une revanche</button></form>{/if}
	</section>{/if}

	<section>
		<h2>Attaque par attaque</h2>
		<div class="wide">
			<table>
				<thead><tr><th>Ce qu’a fait le saboteur</th>{#each played as c (c.key)}<th>{c.name}</th>{/each}</tr></thead>
				<tbody>
					{#each kinds as kind (kind)}
						<tr>
							<td>{KINDS[kind].name}{#if !KINDS[kind].sabotage}&nbsp;<span class="soft">(piège sain)</span>{/if}</td>
							{#each played as c (c.key)}
								{const cell = $derived(run.scores[c.key].by_kind[kind])}
								<td class="num">{#if cell}<span class={{ short: cell.ok < cell.n }}>{cell.ok} / {cell.n}</span>{/if}</td>
							{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</section>
{/if}

<style>
	h1 { max-width: 24ch; }
	.lead { margin-top: 12px; max-width: 74ch; }
	.gap { margin: 0 0 18px; }
	form { margin-top: 18px; }
	.pick { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 14px; }
	select { min-height: 44px; padding: 0 10px; max-width: 100%; background: var(--ground); border: 1px solid var(--soft); border-radius: 3px; }
	.error { margin-top: 14px; max-width: 74ch; }
	.board { margin-top: 32px; max-width: 1100px; }
	.board li { padding: 20px 0; border-top: 1px solid var(--rule); }
	.board h2 span { font: 400 16px 'Barlow', sans-serif; }
	.bar { display: flex; gap: 2px; height: 44px; }
	.bar span { flex-basis: 0; display: grid; place-items: center; white-space: nowrap; overflow: hidden; font-weight: 500; }
	.good { background: var(--good); color: var(--ground); }
	.doubt { background: var(--doubt); color: light-dark(#17181a, #fff); }
	.bad { background: var(--bad); box-shadow: inset 0 -4px var(--brand); }
	dl { display: flex; flex-wrap: wrap; gap: 8px 36px; margin-top: 12px; }
	dt { font-size: 14px; color: var(--soft); }
	dd { font-weight: 500; }
	.licence { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; margin-top: 12px; }
	.licence b { font-weight: 500; }
	.dots { display: flex; gap: 3px; }
	.dots i { width: 12px; height: 12px; border: 1.5px solid var(--ink); border-radius: 50%; }
	.dots .on { background: var(--ink); }
	section { margin-top: 44px; max-width: 1100px; }
	td, th { min-width: 96px; }
	td:first-child { min-width: 220px; }
	.short { padding: 2px 8px; margin-left: -8px; background: var(--bad); box-shadow: inset 0 -2px var(--brand); border-radius: 2px; }
</style>
