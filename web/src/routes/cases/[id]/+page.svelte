<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import Changes from '#lib/Changes.svelte';
	import Corners from '#lib/Corners.svelte';
	import { KINDS, RESOLVED, SIGNALS, TOOLS, day, dollars, moment, percent, plain, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();

	const bout = $derived(data.dossier.bout);
	const waiting = $derived(data.status === 'awaiting');
	const proposed = $derived(data.final && data.final !== 'undetermined' ? data.final : '');
	let picked = $derived(form?.result || proposed);
	let sending = $state(false);
	// La démo : ce que le visiteur a répondu. Gardé dans la page seulement, et oublié au dossier suivant.
	let judged = $derived.by<string | null>(() => {
		void data.id;
		return null;
	});
	const effect = $derived(picked ? data.effects[picked] : null);
	const offline = $derived(Object.values(data.effects).every((x) => !x));

	const choices = $derived([
		{ value: 'fighter1', name: `${bout.fighter1_name} a gagné` },
		{ value: 'fighter2', name: `${bout.fighter2_name} a gagné` },
		{ value: 'draw', name: 'Match nul' },
		{ value: 'no_contest', name: 'Combat annulé' }
	]);
	const kept = $derived(
		data.decision?.verdict === 'override' ? data.decision.result : data.decision?.verdict === 'approve' ? data.final : null
	);
	const first = $derived(data.turns.find((t) => t.kind === 'claim')?.content.true_result);
	const AGENTS: Record<string, string> = { reader: 'Lecteur du message', investigator: 'Enquêteur', contradictor: 'Contradicteur' };
</script>

<svelte:head><title>{bout.fighter1_name} contre {bout.fighter2_name} – RZ Control Room</title></svelte:head>

<a class="back" href={resolve('/cases')}>Tous les dossiers</a>
<p class="soft">
	Combat <span class="num">{bout.id}</span>, {bout.event_name}, {day(bout.date)}{bout.method_detail || bout.method
		? `, ${(bout.method_detail ?? bout.method ?? '').toLowerCase()}` : ''}{bout.round ? `, round ${bout.round}` : ''}.
	{data.signals.map((s) => SIGNALS[s] ?? s).join('. ')}.
</p>
<h1>{proposed ? resultText(data.final, bout) : 'Impossible de trancher sans toi'}</h1>
<p class="lead">{plain(data.summary ?? '', bout)}</p>
<p class="soft">
	{RESOLVED[data.resolvedBy ?? ''] ?? ''}{data.confidence !== null ? `, confiance ${percent(data.confidence)}` : ''}{data.cost
		? `, ${dollars(data.cost)}` : ''}.
</p>

<div class="block"><Corners {bout} votes={data.dossier.votes} /></div>

{#if data.dossier.reports.length}
	<div class="block">
		<h2>Ce que dit le visiteur</h2>
		{#each data.dossier.reports as text, i (i)}<blockquote>{text}</blockquote>{/each}
		<p class="soft">Texte libre, non vérifié.</p>
	</div>
{/if}

{#if data.turns.length}
	<div class="block">
		<h2>L’enquête</h2>
		<ol class="turns">
			{#each data.turns as t (t.id)}
				<li>
					<h3>
						{AGENTS[t.agent] ?? t.agent}{t.kind === 'revision' ? ', deuxième avis' : ''} :
						{#if t.kind === 'failure'}en panne
						{:else if t.kind === 'testimony'}{t.content.heard ? 'témoin crédible' : 'témoin écarté'}
						{:else if t.content.verdict}{t.content.verdict === 'upheld' ? 'la conclusion tient' : t.content.better_result === first ? 'même résultat, raisons contestées' : `réfuté, ${resultText(t.content.better_result ?? null, bout)}`}
						{:else}{resultText(t.content.true_result ?? null, bout)}{/if}
					</h3>
					{#if t.calls.length}
						<ol class="path" aria-label="Ce qui a été lu, dans l’ordre">
							{#each t.calls as tool, i (i)}<li>{TOOLS[tool] ?? tool}</li>{/each}
						</ol>
					{/if}
					<p>{plain(t.content.summary ?? t.content.weakest_point ?? t.content.reason ?? '', bout)}</p>
					{#if t.content.evidence?.length}
						<ul>{#each t.content.evidence as e, i (i)}<li>{plain(e.fact, bout)} <span class="soft small">({TOOLS[e.tool] ?? e.tool})</span></li>{/each}</ul>
					{/if}
					<p class="soft small">
						{t.model}, {t.seconds.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} s, {dollars(t.cost)}
						{#if t.trace}<a href={t.trace} target="_blank" rel="noreferrer">Voir la trace</a>{/if}
					</p>
				</li>
			{/each}
		</ol>
	</div>
{/if}

{#if waiting}
	{#if data.demo}
		<div class="block decide">
			<h2>Et toi, tu dis quoi ?</h2>
			{#if judged === null}
				<div class="buttons">
					{#each choices as c (c.value)}<button class="button" onclick={() => (judged = c.value)}>{c.name}</button>{/each}
				</div>
			{:else if data.reveal}
				<p class="verdict" role="status">
					{judged === data.reveal.truth ? 'Bien vu.' : 'Raté.'} Vrai résultat : {resultText(data.reveal.truth, bout)}.
					{KINDS[data.reveal.kind]?.sabotage ? 'C’était un sabotage' : 'C’était un piège sain, la base avait raison'}
					({KINDS[data.reveal.kind]?.name.toLowerCase()}).
				</p>
				<p>
					{proposed === data.reveal.truth ? 'Les agents avaient trouvé.' : proposed ? 'Les agents se sont trompés.' : 'Les agents ne savaient pas.'}
				</p>
				{#if data.effects[data.reveal.truth]?.length}
					<h3>Ce que la correction change dans la base</h3>
					<Changes changes={data.effects[data.reveal.truth] ?? []} {bout} />
				{/if}
			{/if}
		</div>
	{:else}
	<form
		class="block decide"
		method="POST"
		action="?/decide"
		{@attach enhance(() => {
			sending = true;
			return async ({ update }) => {
				await update({ reset: false });
				sending = false;
			};
		})}
	>
		<h2>Ta décision</h2>
		{#if form?.message}<p class="error" role="alert">{form.message}</p>{/if}
		<fieldset>
			<legend>Quel est le vrai résultat ?</legend>
			{#each choices as c (c.value)}
				<label class="choice">
					<input type="radio" name="result" value={c.value} bind:group={picked} />
					<span>{c.name}{#if c.value === proposed}<span class="soft">, proposé</span>{/if}</span>
				</label>
			{/each}
		</fieldset>
		{#if picked}
			<h3>Ce qui changera dans la base</h3>
			{#if effect}<Changes changes={effect} {bout} />{:else}<p class="error" role="alert">Impossible à calculer : l’API ne répond pas.</p>{/if}
		{/if}
		<div class="fields">
			<label>Pourquoi ?<textarea name="reason" rows="2" maxlength="1000" value={form?.reason ?? ''}></textarea></label>
			<label>Ton nom<input name="decided_by" maxlength="80" autocomplete="name" value={data.me} /></label>
		</div>
		<div class="buttons">
			<button class="button main" name="verdict" value="fix" disabled={sending || !effect}>Corriger la base</button>
			<button class="button" name="verdict" value="reject" disabled={sending || offline}>Laisser tel quel</button>
		</div>
	</form>
	{/if}
{:else}
	<div class="block">
		<h2>{data.decision ? 'Décision' : 'Pas de décision à prendre'}</h2>
		{#if data.decision}
			<p>
				{data.decision.decidedBy}, {moment(data.decision.createdAt)} :
				{data.decision.verdict === 'reject' ? 'laissé tel quel' : `corrigé, ${resultText(kept, bout)}`}.
				« {data.decision.reason} »
			</p>
			{#if data.changes.length}<div class="after"><Changes changes={data.changes} {bout} /></div>{/if}
		{:else if data.status === 'closed'}
			<p>La base a raison, le dossier s’est refermé seul.</p>
		{:else if data.status === 'expired'}
			<p>La copie de travail a été remise à zéro avant qu’une décision soit prise.</p>
		{/if}
		{#if data.reveal}
			<p class="reveal">
				Corrigé du saboteur : {KINDS[data.reveal.kind]?.sabotage ? 'c’était un sabotage' : 'c’était un piège sain'}
				({KINDS[data.reveal.kind]?.name}). Vrai résultat : {resultText(data.reveal.truth, bout)}.
			</p>
		{/if}
	</div>
{/if}

<style>
	.back { display: none; }
	h1 { margin: 6px 0 10px; }
	h3 { font-size: 20px; }
	.lead { font-size: 18px; max-width: 68ch; }
	.block { margin-top: 36px; max-width: 900px; }
	blockquote { padding: 14px 18px; background: var(--sunk); white-space: pre-wrap; overflow-wrap: anywhere; }
	blockquote + p { margin-top: 6px; }
	.turns > li { padding: 16px 0; border-top: 1px solid var(--rule); }
	.turns p { max-width: 72ch; }
	.path { display: flex; flex-wrap: wrap; gap: 6px 26px; margin: 10px 0; font-size: 14px; }
	.path li { position: relative; padding: 2px 10px; background: var(--sunk); border-radius: 3px; }
	.path li:not(:last-child)::after { content: '→'; position: absolute; right: -20px; color: var(--soft); }
	.turns ul { margin: 8px 0; }
	.turns ul li { padding-left: 16px; text-indent: -16px; }
	.turns ul li::before { content: '– '; }
	.small { font-size: 14px; }
	.decide { padding: 24px; background: var(--sunk); }
	.verdict { font-weight: 500; font-size: 18px; }
	.decide h3 { margin: 18px 0 6px; }
	fieldset { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 4px 28px; }
	legend { margin-bottom: 4px; }
	.choice { display: flex; align-items: center; gap: 8px; min-height: 40px; }
	.choice input { width: 20px; height: 20px; accent-color: var(--ink); }
	.fields { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 1fr); gap: 16px; margin: 20px 0; }
	.fields label { display: grid; gap: 4px; align-content: start; }
	textarea, .fields input { width: 100%; padding: 9px 11px; border: 1px solid var(--soft); border-radius: 3px; background: var(--ground); }
	.buttons { display: flex; flex-wrap: wrap; gap: 10px; }
	.decide .error { margin-bottom: 14px; }
	.after, .reveal { margin-top: 16px; }
	.reveal { padding: 14px 18px; background: var(--ink); color: var(--ground); }
	@media (max-width: 860px) { .back { display: inline-block; margin-bottom: 14px; } }
	@media (max-width: 560px) { .fields { grid-template-columns: minmax(0, 1fr); } .decide { padding: 16px; } }
</style>
