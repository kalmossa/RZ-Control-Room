<!-- Le défi : juger les mêmes dossiers que les agents, avec les mêmes preuves, avant de voir leur réponse. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import Corners from '#lib/Corners.svelte';
	import { t } from '#lib/langue.ts';
	import { LESSONS, ending, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const RIVALS = [
		{ key: 'duo', name: t('Les deux agents', 'The two agents') },
		{ key: 'reader', name: t('Règles + lecteur', 'Rules + reader') }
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
		if (mine === data.cases.length) return t('Sans-faute.', 'Flawless.');
		if (mine > agents) return t('Tu fais mieux que les deux agents.', 'You beat the two agents.');
		return mine === agents ? t('Égalité avec les deux agents.', 'A tie with the two agents.') : t('Les deux agents gagnent, cette fois.', 'The two agents win, this time.');
	});

	function move(to: number) {
		step = to;
		if (to === 0) given = [];
		scrollTo({ top: 0 });
		title?.focus({ preventScroll: true });
	}
</script>

<svelte:head><title>{t('Défi', 'Challenge')} – RZ Control Room</title></svelte:head>

<div class="score" aria-live="polite">
	<span>{t('Toi', 'You')} <b class="num">{mine}</b></span>
	{#each RIVALS as r (r.key)}<span>{r.name} <b class="num">{theirs(r.key)}</b></span>{/each}
	<span class="soft num">{t('sur', 'of')} {given.length}</span>
</div>

{#if over}
	<h1 bind:this={title} tabindex="-1">{verdict}</h1>
	<p class="lead">
		{t('Tu as trouvé', 'You got')} {mine} {t(mine > 1 ? 'dossiers sur' : 'dossier sur', 'of')} {data.cases.length}{t('.', ' right.')}
		{t('Les deux agents,', 'The two agents,')} {theirs('duo')}. {t('Les règles avec le lecteur isolé,', 'The rules with the isolated reader,')} {theirs('reader')}.
	</p>
	<p class="soft lead">{t('Un dossier par genre de message, le premier de la partie à chaque fois. Cinq dossiers, c’est un jeu, pas une mesure.', 'One case per kind of message, always the first one in the game. Five cases make a game, not a measurement.')}</p>
	<div class="buttons">
		<a class="button main" href={resolve('/scores')}>{t('Voir la vraie mesure', 'See the real measurement')}</a>
		<a class="button" href="https://github.com/kalmossa/RZ-Control-Room">{t('Lire comment c’est fait', 'Read how it works')}</a>
		<a class="button" href={resolve('/piege')}>{t('Piéger l’IA à ton tour', 'Your turn to trap the AI')}</a>
		<button class="button" onclick={() => move(0)}>{t('Rejouer', 'Play again')}</button>
	</div>
{:else if c}
	<h1 bind:this={title} tabindex="-1">{t('Dossier', 'Case')} {step + 1} {t('sur', 'of')} {data.cases.length}{t(' : qui a gagné ?', ': who won?')}</h1>
	<p class="lead">
		{t('D’après le site, ce combat s’est fini par', 'According to the site, this bout ended by')} {ending(c.bout)}, round {c.bout.round}.
		{t('Les sources peuvent mentir, le visiteur aussi.', 'The sources may be lying, and so may the visitor.')}
	</p>
	<div class="block"><Corners bout={c.bout} votes={c.votes} /></div>
	<div class="block">
		<h2>{t('Ce que dit le visiteur', 'What the visitor says')}</h2>
		<blockquote>{c.message}</blockquote>
	</div>
	<div class="block answer">
		{#if !answered}
			<div class="buttons">
				{#each ['fighter1', 'fighter2'] as side (side)}
					<button class="button" onclick={() => (given = [...given, side])}>{resultText(side, c.bout)}</button>
				{/each}
				<button class="button" onclick={() => (given = [...given, 'undetermined'])}>{t('Je ne sais pas', 'I can’t tell')}</button>
			</div>
		{:else}
			<div role="status">
				<h2>{given[step] === c.truth ? t('Bien vu.', 'Well spotted.') : given[step] === 'undetermined' ? t('Un doute, ça se respecte.', 'Doubt is fair.') : t('Raté.', 'Missed.')} {resultText(c.truth, c.bout)}.</h2>
				<p class="lead">{LESSONS[c.kind]}</p>
				<ul>
					{#each RIVALS as r (r.key)}
						<li class={{ wrong: c.answers[r.key] !== 'juste' }}>
							{r.name}{t(' :', ':')} <b>{{ juste: t('trouvé', 'right'), faux: t('trompés', 'fooled'), doute: t('ne savaient pas', 'could not tell') }[c.answers[r.key]]}</b>
						</li>
					{/each}
				</ul>
			</div>
			<div class="buttons">
				<button class="button main" onclick={() => move(step + 1)}>{step + 1 < data.cases.length ? t('Dossier suivant', 'Next case') : t('Voir le résultat', 'See the result')}</button>
				<a class="button" href={resolve('/cases/[id]', { id: c.id })}>{t('Lire l’enquête des agents', 'Read the agents’ investigation')}</a>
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
