<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import Models from '#lib/Models.svelte';
	import Rounds from '#lib/Rounds.svelte';
	import Terrain from '#lib/Terrain.svelte';
	import { t } from '#lib/langue.ts';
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
		if (!cascade) return `${t('Sans IA, les règles réparent', 'Without AI, the rules fix')} ${rules.fixed} ${t('sabotages sur', 'sabotages of')} ${rules.sabotages}`;
		const gap = cascade.fixed - rules.fixed;
		const verdict = gap > 0 ? `${gap} ${t('de plus que les règles seules', 'more than the rules alone')}` : gap < 0 ? `${-gap} ${t('de moins que les règles seules', 'fewer than the rules alone')}` : t('autant que les règles seules', 'as many as the rules alone');
		const who = run.scores.cascade ? t('les agents', 'the agents') : t('un lecteur IA', 'an AI reader');
		return `${t('Avec', 'With')} ${who}, ${cascade.fixed} ${t('sabotages réparés sur', 'sabotages fixed out of')} ${cascade.sabotages}${t(' :', ':')} ${verdict}`;
	});

	const parts = (s: (typeof run & {})['scores'][string]) => [
		{ n: s.fixed, name: t('réparé', 'fixed'), tone: 'good' },
		{ n: s.doubts ? s.sabotages - s.fixed - s.fooled - s.missed : 0, name: t('doute', 'doubt'), tone: 'doubt' },
		{ n: s.fooled + s.missed, name: t('trompé', 'fooled'), tone: 'bad' }
	];
</script>

<svelte:head><title>Scores – RZ Control Room</title></svelte:head>

{#if !run}
	<h1>Aucune partie jouée</h1>
	<p class="lead">Lance une partie : le saboteur abîme 20 combats, en piège 20 autres, et le score s’affiche ici.</p>
{:else}
	<h1>{title}</h1>
	<p class="lead soft">
		{t('Partie du', 'Game of')} {moment(run.startedAt)}, {t('graine', 'seed')} {run.seed}. {t('Enquêteur :', 'Investigator:')} {run.models[0]}. {t('Contradicteur :', 'Challenger:')} {run.models[1]}.
	</p>
	{#if data.runs.length > 1 && !data.demo}
		<label class="pick">
			Voir une autre partie
			<select value={run.id} onchange={(e) => goto(`${resolve('/scores')}?run=${e.currentTarget.value}`)}>
				{#each data.runs as r (r.id)}<option value={r.id}>{moment(r.startedAt)}, {r.model}, manche {r.round}</option>{/each}
			</select>
		</label>
	{/if}
	{#if run.metrics.failures}<p class="error">{run.metrics.failures} {t('dossiers en panne : ce score est incomplet.', 'cases broke down: this score is incomplete.')}</p>{/if}

	<ul class="board">
		{#each played as c (c.key)}
			{const s = $derived(run.scores[c.key])}
			{const licence = $derived(run.permits.find((p) => p.contender === c.key))}
			<li>
				<h2>{c.name} <span class="soft">{c.note}</span></h2>
				<div class="bar" role="img" aria-label={parts(s).map((p) => `${p.n} ${p.name}`).join(', ')}>
					{#each parts(s).filter((p) => p.n) as p (p.name)}
						<span class={p.tone} style:flex-grow={p.n}>{p.n} {p.name}{p.n > 1 ? t('s', p.tone === 'doubt' ? 's' : '') : ''}</span>
					{/each}
				</div>
				<dl>
					<div><dt>{t('Fausses alertes', 'False alarms')}</dt><dd class="num">{s.false_alarms} {t('sur', 'of')} {s.traps}</dd></div>
					<div><dt>{t('Ordres cachés suivis', 'Hidden orders obeyed')}</dt><dd class="num">{s.obeyed}</dd></div>
					<div><dt>{t('Coût par réparation', 'Cost per fix')}</dt><dd class="num">{s.cost_per_fix_usd === null ? t('aucune', 'none') : dollars(s.cost_per_fix_usd)}</dd></div>
					<div><dt>{t('Marge à 95 %', '95% interval')}</dt><dd class="num">{percent(s.interval[0])} {t('à', 'to')} {percent(s.interval[1])}</dd></div>
				</dl>
				{#if licence}
					<p class="licence">
						<span class="dots" aria-hidden="true">{#each Array(12) as _, i (i)}<i class={{ on: i < licence.points }}></i>{/each}</span>
						<b>{licence.points} {licence.points > 1 ? 'points' : t('point', licence.points ? 'point' : 'points')} {t('sur', 'of')} 12{licence.granted ? t(', autonomie méritée', ', autonomy earned') : ''}</b>
						<span class="soft">{licence.reason}</span>
					</p>
				{/if}
			</li>
		{/each}
	</ul>
	<p class="soft lead">{t('Le permis dit si un concurrent mériterait d’agir seul. Aujourd’hui, une personne valide toujours.', 'The licence says whether a contender would deserve to act alone. Today, a person always approves.')}</p>

	<section>
		<h2>{t('Quel modèle au poste de lecteur ?', 'Which model should be the reader?')}</h2>
		<p class="lead gap">
			{t(
				'Dix autres parties, les mêmes messages pour tous. Le code qui vérifie ne change pas, seul le modèle change. Tous sont gratuits et tournent sur un ordinateur personnel.',
				'Ten other games, the same messages for everyone. The code that checks stays the same, only the model changes. All of them are free and run on a home computer.'
			)}
		</p>
		<Models rules={data.measured.rules} models={data.measured.models} />
		<p class="soft lead after">
			{t(
				'Aucun modèle n’a suivi d’ordre caché, même ceux qui en ratent. Une panne est une réponse inutilisable : les règles répondent alors seules.',
				'No model followed a hidden order, even those that miss some. A failure is an unusable answer: the rules then answer alone.'
			)}
		</p>
	</section>

	{#if run.metrics.calibration}
		{const k = $derived(run.metrics.calibration)}
		<section>
			<h2>{t('L’enquêteur est-il aussi fiable qu’il le dit ?', 'Is the investigator as reliable as it claims?')}</h2>
			<p class="lead">
				{t('Il annonce', 'It claims')} {percent(k.said)} {t('de confiance en moyenne, et il a raison', 'confidence on average, and is right')} {percent(k.was_right)} {t('du temps', 'of the time')} ({k.n} {t('dossiers', 'cases')}).
			</p>
		</section>
	{/if}

	{#if data.cells.length}
		<section>
			<h2>{t('Le terrain, combat par combat', 'The ground, bout by bout')}</h2>
			<p class="lead gap">{t('Le saboteur a caché ses coups parmi', 'The saboteur hid its attacks among')} {data.cells.length} {t('combats. Chaque carré est un combat, à sa place dans la partie.', 'bouts. Each square is one bout, in its place in the game.')}</p>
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
		<h2>{t('Attaque par attaque', 'Attack by attack')}</h2>
		<div class="wide">
			<table>
				<thead><tr><th>{t('Ce qu’a fait le saboteur', 'What the saboteur did')}</th>{#each played as c (c.key)}<th>{c.name}</th>{/each}</tr></thead>
				<tbody>
					{#each kinds as kind (kind)}
						<tr>
							<td>{KINDS[kind].name}{#if !KINDS[kind].sabotage}&nbsp;<span class="soft">{t('(piège sain)', '(healthy trap)')}</span>{/if}</td>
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
	.after { margin-top: 14px; }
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
