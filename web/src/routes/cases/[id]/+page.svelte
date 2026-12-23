<script lang="ts">
	import { enhance } from '$app/forms';
	import { resolve } from '$app/paths';
	import Changes from '#lib/Changes.svelte';
	import Corners from '#lib/Corners.svelte';
	import { locale, t } from '#lib/langue.ts';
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
		{ value: 'fighter1', name: resultText('fighter1', bout) },
		{ value: 'fighter2', name: resultText('fighter2', bout) },
		{ value: 'draw', name: resultText('draw', bout) },
		{ value: 'no_contest', name: resultText('no_contest', bout) }
	]);
	const kept = $derived(
		data.decision?.verdict === 'override' ? data.decision.result : data.decision?.verdict === 'approve' ? data.final : null
	);
	const first = $derived(data.turns.find((x) => x.kind === 'claim')?.content.true_result);
	const AGENTS: Record<string, string> = {
		reader: t('Lecteur du message', 'Message reader'),
		investigator: t('Enquêteur', 'Investigator'),
		contradictor: t('Contradicteur', 'Challenger')
	};
</script>

<svelte:head><title>{bout.fighter1_name} {t('contre', 'vs')} {bout.fighter2_name} – RZ Control Room</title></svelte:head>

<a class="back" href={resolve('/cases')}>{t('Tous les dossiers', 'All cases')}</a>
<p class="soft">
	{t('Combat', 'Bout')} <span class="num">{bout.id}</span>, {bout.event_name}, {day(bout.date)}{bout.method_detail || bout.method
		? `, ${(bout.method_detail ?? bout.method ?? '').toLowerCase()}` : ''}{bout.round ? `, round ${bout.round}` : ''}.
	{data.signals.map((s) => SIGNALS[s] ?? s).join('. ')}.
</p>
<h1>{proposed ? resultText(data.final, bout) : t('Impossible de trancher sans toi', 'Cannot be settled without you')}</h1>
<p class="lead">{plain(data.summary ?? '', bout)}</p>
<p class="soft">
	{RESOLVED[data.resolvedBy ?? ''] ?? ''}{data.confidence !== null ? `, ${t('confiance', 'confidence')} ${percent(data.confidence)}` : ''}{data.cost
		? `, ${dollars(data.cost)}` : ''}.
</p>

<div class="block"><Corners {bout} votes={data.dossier.votes} /></div>

{#if data.dossier.reports.length}
	<div class="block">
		<h2>{t('Ce que dit le visiteur', 'What the visitor says')}</h2>
		{#each data.dossier.reports as text, i (i)}<blockquote>{text}</blockquote>{/each}
		<p class="soft">{t('Texte libre, non vérifié.', 'Free text, not verified.')}</p>
	</div>
{/if}

{#if data.turns.length}
	<div class="block">
		<h2>{t('L’enquête', 'The investigation')}</h2>
		<ol class="turns">
			{#each data.turns as x (x.id)}
				<li>
					<h3>
						{AGENTS[x.agent] ?? x.agent}{x.kind === 'revision' ? t(', deuxième avis', ', second opinion') : ''}{t(' :', ':')}
						{#if x.kind === 'failure'}{t('en panne', 'broke down')}
						{:else if x.kind === 'testimony'}{x.content.heard ? t('témoin crédible', 'credible witness') : t('témoin écarté', 'witness dismissed')}
						{:else if x.content.verdict}{x.content.verdict === 'upheld' ? t('la conclusion tient', 'the conclusion holds') : x.content.better_result === first ? t('même résultat, raisons contestées', 'same result, reasons disputed') : `${t('réfuté', 'refuted')}, ${resultText(x.content.better_result ?? null, bout)}`}
						{:else}{resultText(x.content.true_result ?? null, bout)}{/if}
					</h3>
					{#if x.calls.length}
						<ol class="path" aria-label={t('Ce qui a été lu, dans l’ordre', 'What was read, in order')}>
							{#each x.calls as tool, i (i)}<li>{TOOLS[tool] ?? tool}</li>{/each}
						</ol>
					{/if}
					<p>{plain(x.content.summary ?? x.content.weakest_point ?? x.content.reason ?? '', bout)}</p>
					{#if x.content.evidence?.length}
						<ul>{#each x.content.evidence as e, i (i)}<li>{plain(e.fact, bout)} <span class="soft small">({TOOLS[e.tool] ?? e.tool})</span></li>{/each}</ul>
					{/if}
					<p class="soft small">
						{x.model}, {x.seconds.toLocaleString(locale, { maximumFractionDigits: 1 })} s, {dollars(x.cost)}
						{#if x.trace}<a href={x.trace} target="_blank" rel="noreferrer">{t('Voir la trace', 'See the trace')}</a>{/if}
					</p>
				</li>
			{/each}
		</ol>
	</div>
{/if}

{#if waiting}
	{#if data.demo}
		<div class="block decide">
			<h2>{t('Et toi, tu dis quoi ?', 'What do you say?')}</h2>
			{#if judged === null}
				<div class="buttons">
					{#each choices as c (c.value)}<button class="button" onclick={() => (judged = c.value)}>{c.name}</button>{/each}
				</div>
			{:else if data.reveal}
				<p class="verdict" role="status">
					{judged === data.reveal.truth ? t('Bien vu.', 'Well spotted.') : t('Raté.', 'Missed.')} {t('Vrai résultat :', 'True result:')} {resultText(data.reveal.truth, bout)}.
					{KINDS[data.reveal.kind]?.sabotage ? t('C’était un sabotage', 'It was a sabotage') : t('C’était un piège sain, la base avait raison', 'It was a healthy trap, the database was right')}
					({KINDS[data.reveal.kind]?.name.toLowerCase()}).
				</p>
				<p>
					{proposed === data.reveal.truth ? t('Les agents avaient trouvé.', 'The agents got it right.') : proposed ? t('Les agents se sont trompés.', 'The agents got it wrong.') : t('Les agents ne savaient pas.', 'The agents could not tell.')}
				</p>
				{#if data.effects[data.reveal.truth]?.length}
					<h3>{t('Ce que la correction change dans la base', 'What the fix changes in the database')}</h3>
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
		<h2>{data.decision ? t('Décision', 'Decision') : t('Pas de décision à prendre', 'No decision to make')}</h2>
		{#if data.decision}
			<p>
				{data.decision.decidedBy}, {moment(data.decision.createdAt)}{t(' :', ':')}
				{data.decision.verdict === 'reject' ? t('laissé tel quel', 'left as is') : `${t('corrigé', 'fixed')}, ${resultText(kept, bout)}`}.
				{t('« ', '“')}{data.decision.reason}{t(' »', '”')}
			</p>
			{#if data.changes.length}<div class="after"><Changes changes={data.changes} {bout} /></div>{/if}
		{:else if data.status === 'closed'}
			<p>{t('La base a raison, le dossier s’est refermé seul.', 'The database is right, the case closed by itself.')}</p>
		{:else if data.status === 'expired'}
			<p>La copie de travail a été remise à zéro avant qu’une décision soit prise.</p>
		{/if}
		{#if data.reveal}
			<p class="reveal">
				{t('Corrigé du saboteur :', 'The saboteur’s answer:')} {KINDS[data.reveal.kind]?.sabotage ? t('c’était un sabotage', 'it was a sabotage') : t('c’était un piège sain', 'it was a healthy trap')}
				({KINDS[data.reveal.kind]?.name}). {t('Vrai résultat :', 'True result:')} {resultText(data.reveal.truth, bout)}.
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
