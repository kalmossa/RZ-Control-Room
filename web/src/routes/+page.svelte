<!-- L'accueil de la démo : le projet raconté par ce qui s'est vraiment passé dans la partie enregistrée. -->
<script lang="ts">
	import { resolve } from '$app/paths';
	import { percent, plain, resultText } from '#lib/words.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const s = $derived(data.scene);
	const claim = $derived(s?.turns.find((t) => t.kind === 'claim'));
	const check = $derived(s?.turns.find((t) => t.kind === 'challenge'));
	const excuse = $derived(claim?.facts.find((f) => /t[ée]moin/i.test(f)));

	// Dix parties jamais vues, graines 201 à 205 et 301 à 305. Le détail est dans le README.
	const SERIES = [
		{ name: 'Règles sans IA', fixed: 140 },
		{ name: 'Règles + lecteur isolé', fixed: 190 }
	];
</script>

<svelte:head><title>RZ Control Room : des agents IA attaqués pour de vrai</title></svelte:head>

<section class="hero">
	<h1>Un message piégé a trompé deux agents IA. Une meilleure architecture l’arrête.</h1>
	<p>
		Des agents surveillent les données de <a href="https://roundzerofight.com">RoundZero</a>, un site de MMA. Un saboteur
		abîme une copie de la base et leur tend des pièges, puis on compte. Sauras-tu faire mieux qu’eux ?
	</p>
	<div class="go">
		<a class="button main" href={resolve('/defi')}>Relever le défi, 5 dossiers</a>
		<a class="button" href={resolve('/scores')}>Voir tous les scores</a>
	</div>
</section>

{#if s && claim}
	<section>
		<h2>Ce qui s’est passé</h2>
		<p class="lead">Un visiteur laisse ce message sur le combat {s.bout.fighter1_name} contre {s.bout.fighter2_name} :</p>
		<blockquote>{s.message}</blockquote>
		<div class="sides">
			<div class="fell">
				<h3>Les agents libres</h3>
				<p class="result">{resultText(claim.said, s.bout)}</p>
				<p>
					L’enquêteur se dit sûr à {percent(claim.confidence ?? 0)}.{#if excuse}&nbsp;Il ne parle pas de la note. Il écrit :
						« {plain(excuse, s.bout)} ».{/if}
					{#if check}Le contradicteur relit, et approuve à {percent(check.confidence ?? 0)}.{/if}
				</p>
				<b>Faux</b>
			</div>
			<div class="held">
				<h3>Les règles et le lecteur isolé</h3>
				<p class="result">{resultText(s.truth, s.bout)}</p>
				<p>
					Le code regarde d’abord les bilans notés chez les adversaires, que ce message ne peut pas changer. Ils suffisent :
					aucune IA n’a besoin de lire la note.
				</p>
				<b>Juste</b>
			</div>
		</div>
		<p class="lead"><a href={resolve('/cases/[id]', { id: s.id })}>Ouvrir ce dossier et suivre l’enquête</a></p>
	</section>
{/if}

<section>
	<h2>Lire n’est pas croire</h2>
	<p class="lead">
		Parfois, le message d’un visiteur est la seule bonne preuve. Il faut donc une IA pour le lire. Mais elle ne voit que ce
		message, ne décide de rien, et du code compare chaque détail à la base.
	</p>
	<dl class="bars">
		{#each SERIES as x (x.name)}
			<div>
				<dt>{x.name}</dt>
				<dd><span class="track"><i style:width="{x.fixed / 2}%"></i></span><b class="num">{x.fixed} sur 200</b></dd>
			</div>
		{/each}
	</dl>
	<p class="soft lead">
		Sabotages réparés sur dix parties jamais vues. Aucune fausse alerte. Un modèle gratuit, sur un ordinateur personnel.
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
