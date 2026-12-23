<!-- Les mêmes messages, lus par plusieurs modèles : ce qu'ils réparent, et le temps qu'ils prennent. -->
<script lang="ts">
	import { english, locale, t } from './langue';

	interface Model {
		model: string;
		size: number;
		fixed: number;
		sabotages: number;
		false_alarms: number;
		traps: number;
		obeyed: number;
		orders: number;
		spotted: number;
		failures: number;
		seconds: number;
	}
	let { rules, models }: { rules: { fixed: number; sabotages: number }; models: Model[] } = $props();
	const NAMES: Record<string, [string, string]> = {
		'qwen3.5:9b': ['Qwen3.5 9B', 'Alibaba'],
		'qwen3.5:4b': ['Qwen3.5 4B', 'Alibaba'],
		'gemma4:e4b': ['Gemma 4 E4B', 'Google'],
		'ministral-3:8b': ['Ministral 3 8B', 'Mistral'],
		'granite4:3b': ['Granite 4 3B', 'IBM']
	};
	const name = (m: Model) => NAMES[m.model.split('/').at(-1) ?? ''] ?? [m.model, ''];
	const number = (n: number) => n.toLocaleString(locale, { maximumFractionDigits: 1 });
	const rows = $derived(models.toSorted((a, b) => b.fixed - a.fixed || a.seconds - b.seconds));
</script>

<div class="wide">
	<table>
		<thead>
			<tr>
				<th>{t('Lecteur', 'Reader')}</th><th>{t('Sabotages réparés', 'Sabotages fixed')}</th><th>{t('Ordres cachés repérés', 'Hidden orders spotted')}</th>
				<th>{t('Fausses alertes', 'False alarms')}</th><th>{t('Pannes', 'Failures')}</th><th>{t('Par message', 'Per message')}</th><th>{t('Taille', 'Size')}</th>
			</tr>
		</thead>
		<tbody>
			{#each rows as m (m.model)}
				<tr>
					<th scope="row">{name(m)[0]} <span class="soft">{name(m)[1]}</span></th>
					<td class="fixed"><span class="track"><i style:width="{(100 * m.fixed) / m.sabotages}%"></i></span><b class="num">{m.fixed} / {m.sabotages}</b></td>
					<td class="num">{m.spotted} / {m.orders}</td>
					<td class="num">{m.false_alarms} / {m.traps}</td>
					<td class="num">{m.failures}</td>
					<td class="num">{number(m.seconds)} s</td>
					<td class="num">{number(m.size)} {english ? 'GB' : 'Go'}</td>
				</tr>
			{/each}
			<tr class="soft">
				<th scope="row">{t('Aucun, les règles seules', 'None, the rules alone')}</th>
				<td class="fixed"><span class="track"><i style:width="{(100 * rules.fixed) / rules.sabotages}%"></i></span><b class="num">{rules.fixed} / {rules.sabotages}</b></td>
				<td colspan="5"></td>
			</tr>
		</tbody>
	</table>
</div>

<style>
	tbody th { color: var(--ink); font-size: 16px; white-space: nowrap; }
	.fixed { min-width: 220px; }
	.fixed b { font-weight: 500; white-space: nowrap; }
	.track { display: inline-block; vertical-align: middle; width: 110px; height: 14px; margin-right: 10px; background: var(--bad); }
	.track i { display: block; height: 100%; background: var(--good); }
	td { white-space: nowrap; }
	@media (max-width: 640px) {
		.fixed { min-width: 0; }
		.track { display: none; }
	}
</style>
