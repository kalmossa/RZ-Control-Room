<script lang="ts">
	import '@fontsource/barlow/400.css';
	import '@fontsource/barlow/500.css';
	import '@fontsource/barlow-condensed/600.css';
	import '../app.css';
	import logo from '#lib/assets/logo.png';
	import { invalidateAll } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	// Ce que montre un lien partagé. L'adresse doit être complète : les réseaux ne résolvent pas les chemins relatifs.
	const SITE = 'https://kalmossa.github.io/RZ-Control-Room';
	const PITCH = 'Des agents IA surveillent les données d’un site de MMA. Un saboteur les attaque, et on compte. Essaie de faire mieux qu’eux.';

	const busy = $derived(data.activity.ok && data.activity.data.busy);
	const guard = $derived(data.activity.ok && data.activity.data.guard);
	const last = $derived(data.activity.ok ? data.activity.data.log.at(-1) : undefined);
	const home = $derived(resolve(data.demo ? '/' : '/cases'));
	const at = (path: '/defi' | '/cases' | '/scores' | '/journal') => (page.url.pathname.startsWith(resolve(path)) ? 'page' : undefined);

	$effect(() => {
		if (!busy && !guard) return;
		const timer = setInterval(invalidateAll, 1500);
		return () => clearInterval(timer);
	});
</script>

<svelte:head>
	<link rel="icon" type="image/png" href={logo} />
	{#if data.demo}
		<meta name="description" content={PITCH} />
		<meta property="og:type" content="website" />
		<meta property="og:site_name" content="RZ Control Room" />
		<meta property="og:title" content="Un message piégé a trompé deux agents IA" />
		<meta property="og:description" content={PITCH} />
		<meta property="og:image" content="{SITE}/partage.png" />
		<meta property="og:url" content="{SITE}/" />
		<meta name="twitter:card" content="summary_large_image" />
	{/if}
</svelte:head>

<header>
	<a class="logo" href={home}><img src={logo} alt="RoundZero" width="40" height="40" /> Control Room</a>
	<nav aria-label="Pages">
		{#if data.demo}<a href={resolve('/defi')} aria-current={at('/defi')}>Défi</a>{/if}
		<a href={resolve('/cases')} aria-current={at('/cases')}>Dossiers <span class="num">{data.waiting}</span></a>
		<a href={resolve('/scores')} aria-current={at('/scores')}>Scores</a>
		<a href={resolve('/journal')} aria-current={at('/journal')}>Journal</a>
	</nav>
	<div class="work">
		{#if data.demo}
			<a class="button" href="https://github.com/kalmossa/RZ-Control-Room">Voir le code sur GitHub</a>
		{:else if !data.activity.ok}
			<span class="error">{data.activity.message}</span>
		{:else}
			<span class="soft" role="status">{busy ? (last ?? 'Au travail…') : ''}</span>
			{#if guard}<b class="live">Garde en direct</b>{:else}
			<form method="POST" action="{resolve('/cases')}?/work">
				<button class="button" name="kind" value="watch" disabled={busy}>Surveiller la base</button>
				<button class="button" name="kind" value="bench" disabled={busy}>Lancer une partie</button>
			</form>{/if}
		{/if}
	</div>
</header>
{#if data.demo && page.route.id !== '/'}
	<p class="notice">Démo en lecture seule : une vraie partie, jouée par une IA locale. Les combattants sont fictifs.</p>
{:else if !data.demo && data.activity.ok && !data.activity.data.has_model}
	<p class="notice">Aucun modèle n’est réglé dans <code>.env</code> : les règles travaillent seules, sans agent.</p>
{/if}
<main>{@render children()}</main>

<style>
	header { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 28px; padding: 12px max(16px, 3vw); border-bottom: 1px solid var(--rule); }
	.logo { display: flex; align-items: center; gap: 10px; font: 600 24px/1 var(--head); text-decoration: none; white-space: nowrap; }
	nav { display: flex; gap: 20px; }
	nav a { padding: 10px 0; text-decoration: none; border-bottom: 3px solid transparent; }
	nav a:hover { border-color: var(--rule); }
	nav a[aria-current] { border-color: var(--ink); font-weight: 500; }
	nav span { color: var(--soft); }
	.work { margin-left: auto; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
	.work a { display: inline-flex; align-items: center; text-decoration: none; }
	.work form { display: flex; flex-wrap: wrap; gap: 8px; }
	.live { padding: 6px 12px; background: var(--ink); color: var(--ground); border-radius: 3px; font-weight: 500; }
	.live::before { content: ''; display: inline-block; width: 9px; height: 9px; margin-right: 8px; border-radius: 50%; background: var(--brand); }
	.notice { padding: 8px max(16px, 3vw); background: var(--sunk); color: var(--soft); }
	main { padding: 28px max(16px, 3vw) 64px; }
</style>
