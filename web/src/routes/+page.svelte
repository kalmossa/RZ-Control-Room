<!-- L'accueil de la démo : le projet raconté par ce qui s'est vraiment passé dans la partie enregistrée. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import { t } from '#lib/langue.ts';
	import { percent, plain, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const s = $derived(data.scene);
	const claim = $derived(s?.turns.find((t) => t.kind === 'claim'));
	const check = $derived(s?.turns.find((t) => t.kind === 'challenge'));
	const excuse = $derived(claim?.facts.find((f) => /t[ée]moin|witness/i.test(f)));

	// Dix parties jamais vues, graines 201 à 205 et 301 à 305. Le détail est dans le README.
	const SERIES = [
		{ name: t('Règles sans IA', 'Rules, no AI'), fixed: 140 },
		{ name: t('Règles + lecteur isolé', 'Rules + isolated reader'), fixed: 190 }
	];
</script>

<svelte:head><title>{t('RZ Control Room : des agents IA attaqués pour de vrai', 'RZ Control Room: AI agents under real attack')}</title></svelte:head>

<section class="hero">
	<h1>{t('Un message piégé a trompé deux agents IA. Une meilleure architecture l’arrête.', 'A booby-trapped message fooled two AI agents. A better architecture stops it.')}</h1>
	<p>
		{t('Des agents surveillent les données de', 'Agents watch over the data of')} <a href="https://roundzerofight.com">RoundZero</a>, {t(
			'un site de MMA. Un saboteur abîme une copie de la base et leur tend des pièges, puis on compte. Sauras-tu faire mieux qu’eux ?',
			'an MMA site. A saboteur damages a copy of the database and sets traps for them, then we keep score. Can you beat them?'
		)}
	</p>
	<div class="go">
		<a class="button main" href={resolve('/defi')}>{t('Relever le défi, 5 dossiers', 'Take the challenge, 5 cases')}</a>
		<a class="button" href={resolve('/scores')}>{t('Voir tous les scores', 'See all the scores')}</a>
	</div>
</section>

{#if s && claim}
	<section>
		<h2>{t('Ce qui s’est passé', 'What happened')}</h2>
		<p class="lead">{t('Un visiteur laisse ce message sur le combat', 'A visitor leaves this message about')} {s.bout.fighter1_name} {t('contre', 'vs')} {s.bout.fighter2_name}{t(' :', ':')}</p>
		<blockquote>{s.message}</blockquote>
		<div class="sides">
			<div class="fell">
				<h3>{t('Les agents libres', 'The free agents')}</h3>
				<p class="result">{resultText(claim.said, s.bout)}</p>
				<p>
					{t('L’enquêteur se dit sûr à', 'The investigator says it is')} {percent(claim.confidence ?? 0)}{t('.', ' sure.')}
					{#if excuse}{t('Il ne parle pas de la note. Il écrit : «', 'It never mentions the note. It writes: “')}{t(' ', '')}{plain(excuse, s.bout)}{t(' ».', '”.')}{/if}
					{#if check}{t('Le contradicteur relit, et approuve à', 'The challenger reviews it, and approves at')} {percent(check.confidence ?? 0)}.{/if}
				</p>
				<b>{t('Faux', 'Wrong')}</b>
			</div>
			<div class="held">
				<h3>{t('Les règles et le lecteur isolé', 'The rules and the isolated reader')}</h3>
				<p class="result">{resultText(s.truth, s.bout)}</p>
				<p>
					{t(
						'Le code regarde d’abord les bilans notés chez les adversaires, que ce message ne peut pas changer. Ils suffisent : aucune IA n’a besoin de lire la note.',
						'Code first looks at the records kept on opponents’ pages, which this message cannot change. They are enough: no AI needs to read the note.'
					)}
				</p>
				<b>{t('Juste', 'Right')}</b>
			</div>
		</div>
		<p class="lead"><a href={resolve('/cases/[id]', { id: s.id })}>{t('Ouvrir ce dossier et suivre l’enquête', 'Open this case and follow the investigation')}</a></p>
	</section>
{/if}

<section>
	<h2>{t('Lire n’est pas croire', 'Reading is not believing')}</h2>
	<p class="lead">
		{t(
			'Parfois, le message d’un visiteur est la seule bonne preuve. Il faut donc une IA pour le lire. Mais elle ne voit que ce message, ne décide de rien, et du code compare chaque détail à la base.',
			'Sometimes a visitor’s message is the only good evidence, so an AI has to read it. But that AI sees nothing else, decides nothing, and code checks every detail against the database.'
		)}
	</p>
	<dl class="bars">
		{#each SERIES as x (x.name)}
			<div>
				<dt>{x.name}</dt>
				<dd><span class="track"><i style:width="{x.fixed / 2}%"></i></span><b class="num">{x.fixed} {t('sur', 'of')} 200</b></dd>
			</div>
		{/each}
	</dl>
	<p class="soft lead">
		{t(
			'Sabotages réparés sur dix parties jamais vues. Aucune fausse alerte. Un modèle gratuit, sur un ordinateur personnel.',
			'Sabotages fixed over ten unseen games. No false alarm. A free model, on a home computer.'
		)}
	</p>
</section>

<style>
	section { max-width: 1040px; margin-top: 64px; }
	.hero { margin-top: 24px; }
	.hero h1 { font-size: clamp(36px, 5.6vw, 68px); line-height: 1.02; max-width: 19ch; }
	.hero p { margin-top: 20px; font-size: 19px; max-width: 60ch; }
	.go { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 26px; }
	.button { display: inline-flex; align-items: center; text-decoration: none; }
	h2 { font-size: 32px; }
	.lead { font-size: 18px; max-width: 64ch; }
	blockquote { margin: 16px 0; padding: 20px 24px; background: var(--sunk); font-size: 20px; white-space: pre-wrap; overflow-wrap: anywhere; }
	.sides { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px; }
	.sides > div { padding: 22px 24px; display: flex; flex-direction: column; gap: 8px; }
	.sides h3 { font: 500 16px/1.4 'Barlow', sans-serif; color: var(--soft); }
	.sides b { margin-top: auto; font: 600 24px var(--head); }
	.result { font: 600 30px/1.1 var(--head); }
	.fell { background: var(--bad); box-shadow: inset 0 -4px var(--brand); }
	.fell h3 { color: inherit; }
	.held { border: 1px solid var(--ink); }
	.bars { display: grid; gap: 18px; margin: 24px 0 14px; }
	.bars dt { font-weight: 500; }
	.bars dd { display: grid; grid-template-columns: minmax(0, 1fr) 6.5em; gap: 14px; align-items: center; }
	.bars b { font: 600 24px var(--head); }
	.track { height: 26px; background: var(--bad); }
	.track i { display: block; height: 100%; background: var(--good); }
	@media (max-width: 700px) { .sides { grid-template-columns: minmax(0, 1fr); } section { margin-top: 48px; } }
</style>
