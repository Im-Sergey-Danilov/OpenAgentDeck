<!-- The user's token usage over the last 30 days. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface Usage {
		prompt_tokens: number;
		completion_tokens: number;
		by_model: { model: string; prompt_tokens: number; completion_tokens: number; calls: number }[];
	}

	let usage = $state<Usage | null>(null);
	onMount(async () => (usage = await api.get<Usage>('/api/me/usage')));
</script>

{#if usage}
	<div class="stack">
		<div class="row">
			<div class="card grow"><div class="muted small">{t('Prompt tokens (30 days)')}</div><h2>{usage.prompt_tokens.toLocaleString()}</h2></div>
			<div class="card grow"><div class="muted small">{t('Completion tokens (30 days)')}</div><h2>{usage.completion_tokens.toLocaleString()}</h2></div>
		</div>
		<table>
			<thead><tr><th>{t('Model')}</th><th>{t('Calls')}</th><th>{t('Prompt')}</th><th>{t('Completion')}</th></tr></thead>
			<tbody>
				{#each usage.by_model as row (row.model)}
					<tr><td>{row.model}</td><td>{row.calls}</td><td>{row.prompt_tokens.toLocaleString()}</td><td>{row.completion_tokens.toLocaleString()}</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}
