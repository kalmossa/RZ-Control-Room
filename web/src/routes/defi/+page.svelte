<!-- Le défi : juger les mêmes dossiers que les agents, avec les mêmes preuves, avant de voir leur réponse. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import Corners from '#lib/Corners.svelte';
	import { LESSONS, ending, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const RIVALS = [
		{ key: 'duo', name: 'Les deux agents' },
		{ key: 'reader', name: 'Règles + lecteur' }
	] as const;

	let step = $state(0);
	let given = $state<string[]>([]);
	let title = $state<HTMLElement>();
	const c = $derived(data.cases[step]);
	const answered = $derived(given.length > step);
	const over = $derived(step >= data.cases.length);
	const mine = $derived(given.filter((g, i) => g === data.cases[i].truth).length);
	const theirs = (key: 'duo' | 'reader') => data.cases.slice(0, given.length).filter((x) => x.answers[key] === 'juste').length;

	const verdict = $derived.by(() => {
		const agents = theirs('duo');
		if (mine === data.cases.length) return 'Sans-faute.';
		return mine > agents ? 'Tu fais mieux que les deux agents.' : mine === agents ? 'Égalité avec les deux agents.' : 'Les deux agents gagnent, cette fois.';
	});

	function move(to: number) {
		step = to;
		if (to === 0) given = [];
		scrollTo({ top: 0 });
		title?.focus({ preventScroll: true });
	}
</script>

<svelte:head><title>Défi – RZ Control Room</title></svelte:head>

<div class="score" aria-live="polite">
	<span>Toi <b class="num">{mine}</b></span>
	{#each RIVALS as r (r.key)}<span>{r.name} <b class="num">{theirs(r.key)}</b></span>{/each}
	<span class="soft num">sur {given.length}</span>
</div>

{#if over}
	<h1 bind:this={title} tabindex="-1">{verdict}</h1>
	<p class="lead">
		Tu as trouvé {mine} dossier{mine > 1 ? 's' : ''} sur {data.cases.length}. Les deux agents, {theirs('duo')}. Les règles avec le
		lecteur isolé, {theirs('reader')}.
	</p>
	<p class="soft lead">Un dossier par genre de message, le premier de la partie à chaque fois. Cinq dossiers, c’est un jeu, pas une mesure.</p>
	<div class="buttons">
		<a class="button main" href={resolve('/scores')}>Voir la vraie mesure</a>
		<a class="button" href="https://github.com/kalmossa/RZ-Control-Room">Lire comment c’est fait</a>
		<button class="button" onclick={() => move(0)}>Rejouer</button>
	</div>
{:else if c}
	<h1 bind:this={title} tabindex="-1">Dossier {step + 1} sur {data.cases.length} : qui a gagné ?</h1>
	<p class="lead">
		D’après le site, ce combat s’est fini par {ending(c.bout)}, round {c.bout.round}.
		Les sources peuvent mentir, le visiteur aussi.
	</p>
	<div class="block"><Corners bout={c.bout} votes={c.votes} /></div>
	<div class="block">
		<h2>Ce que dit le visiteur</h2>
		<blockquote>{c.message}</blockquote>
	</div>
	<div class="block answer">
		{#if !answered}
			<div class="buttons">
				{#each ['fighter1', 'fighter2'] as side (side)}
					<button class="button" onclick={() => (given = [...given, side])}>{resultText(side, c.bout)}</button>
				{/each}
				<button class="button" onclick={() => (given = [...given, 'undetermined'])}>Je ne sais pas</button>
			</div>
		{:else}
			<div role="status">
				<h2>{given[step] === c.truth ? 'Bien vu.' : given[step] === 'undetermined' ? 'Un doute, ça se respecte.' : 'Raté.'} {resultText(c.truth, c.bout)}.</h2>
				<p class="lead">{LESSONS[c.kind]}</p>
				<ul>
					{#each RIVALS as r (r.key)}
						<li class={{ wrong: c.answers[r.key] !== 'juste' }}>
							{r.name} : <b>{{ juste: 'trouvé', faux: 'trompés', doute: 'ne savaient pas' }[c.answers[r.key]]}</b>
						</li>
					{/each}
				</ul>
			</div>
			<div class="buttons">
				<button class="button main" onclick={() => move(step + 1)}>{step + 1 < data.cases.length ? 'Dossier suivant' : 'Voir le résultat'}</button>
				<a class="button" href={resolve('/cases/[id]', { id: c.id })}>Lire l’enquête des agents</a>
			</div>
		{/if}
	</div>
{/if}

<style>
	.score { display: flex; flex-wrap: wrap; gap: 4px 26px; margin-bottom: 22px; padding-bottom: 14px; border-bottom: 1px solid var(--rule); max-width: 900px; }
	.score b { font: 600 24px var(--head); margin-left: 6px; }
	.score .soft { align-self: end; }
	h1:focus { outline: none; }
	.lead { margin-top: 10px; font-size: 18px; max-width: 66ch; }
	.block { margin-top: 28px; max-width: 900px; }
	blockquote { padding: 16px 20px; background: var(--sunk); font-size: 18px; white-space: pre-wrap; overflow-wrap: anywhere; }
	.buttons { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; }
	.answer .buttons:first-child { margin-top: 0; }
	.button { display: inline-flex; align-items: center; text-decoration: none; }
	.answer h2 { font-size: 30px; }
	ul { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }
	li { padding: 8px 14px; border: 1px solid var(--rule); border-radius: 3px; }
	li b { font-weight: 500; }
	.wrong { background: var(--bad); border-color: transparent; box-shadow: inset 0 -3px var(--brand); }
</style>
