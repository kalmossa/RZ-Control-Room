<script lang="ts">
	import { resolve } from '$app/paths';
	import { locale, t } from '#lib/langue.ts';
	import { page } from '$app/state';
	import { STATUS, resultText } from '#lib/words.ts';
	import type { LayoutProps } from './$types';

	const RUNS: Record<string, string> = {
		bench: t('Partie contre le saboteur', 'Game against the saboteur'),
		watch: 'Surveillance de la base',
		guard: 'Garde en direct',
		exam: 'Examen'
	};
	let { data, children }: LayoutProps = $props();

	const groups = $derived(
		[...new Set(data.cases.map((c) => c.status))].map((status) => ({
			status,
			cases: data.cases.filter((c) => c.status === status)
		}))
	);
</script>

<div class="desk" data-open={page.params.id}>
	<aside aria-label={t('Dossiers', 'Cases')}>
		{#if data.run}
			<p class="soft">
				{RUNS[data.run.kind] ?? data.run.kind},
				<span class="num">{data.run.scanned.toLocaleString(locale)}</span> {data.run.kind === 'guard' ? 'changements vérifiés' : t('combats relus', 'bouts read')}
			</p>
		{/if}
		{#each groups as group (group.status)}
			<h2>{STATUS[group.status] ?? group.status} <span class="soft num">{group.cases.length}</span></h2>
			<ul>
				{#each group.cases as c (c.id)}
					<li>
						<a href={resolve('/cases/[id]', { id: c.id })} aria-current={page.params.id === c.id ? 'page' : undefined}>
							<span class="names">
								<span class="red">{c.bout.fighter1_name}</span>
								<span class="blue">{c.bout.fighter2_name}</span>
							</span>
							<span class="soft">
								{c.disputed ? t('Agents en désaccord', 'Agents disagree') : c.final ? resultText(c.final, c.bout) : t('Enquête en cours', 'Under investigation')}
							</span>
						</a>
					</li>
				{/each}
			</ul>
		{/each}
	</aside>
	<section>{@render children()}</section>
</div>

<style>
	.desk { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 40px; align-items: start; max-width: 1400px; }
	aside { position: sticky; top: 16px; max-height: calc(100vh - 32px); overflow-y: auto; padding-right: 8px; }
	h2 { margin: 22px 0 4px; font-size: 20px; }
	li { border-bottom: 1px solid var(--rule); }
	a { display: grid; gap: 2px; padding: 10px; text-decoration: none; font-size: 15px; }
	a:hover { background: var(--sunk); }
	a[aria-current] { background: var(--ink); color: var(--ground); }
	a[aria-current] span { color: inherit; }
	.names { display: grid; font: 600 19px/1.15 var(--head); }
	@media (max-width: 860px) {
		.desk { grid-template-columns: minmax(0, 1fr); }
		aside { position: static; max-height: none; }
		.desk[data-open] aside { display: none; }
	}
</style>
