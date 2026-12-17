<!-- Personal API keys for the OpenAI-compatible API. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';

	interface Key { id: string; name: string; hint: string; created_at: string; last_used_at: string | null; }

	let keys = $state<Key[]>([]);
	let name = $state('');
	let created = $state<string | null>(null);

	async function load() {
		keys = await api.get<Key[]>('/api/me/api-keys');
	}

	onMount(load);

	async function create() {
		if (!name.trim()) return;
		const result = await api.post<Key & { key: string }>('/api/me/api-keys', { name });
		created = result.key;
		name = '';
		await load();
	}

	async function revoke(id: string) {
		if (!confirm(t('Revoke this key?'))) return;
		await api.delete(`/api/me/api-keys/${id}`);
		await load();
	}
</script>

<div class="stack">
	<p class="small muted">
		{t('Use keys with any OpenAI client: base URL')} <code>{location.origin}/api/v1</code>{t('. Every response includes token')}
		<code>{t('usage')}</code>; <code>POST /api/v1/tokens/count</code> {t('counts tokens of a request body.')}
	</p>
	<div class="row">
		<input placeholder={t('Key name')} bind:value={name} />
		<button class="primary" onclick={create}>{t('Create')}</button>
	</div>
	{#if created}
		<div class="card">
			<p class="small">{t('Copy this key now. It will not be shown again.')}</p>
			<code>{created}</code>
		</div>
	{/if}
	<table>
		<thead><tr><th>{t('Name')}</th><th>{t('Key')}</th><th>{t('Created')}</th><th>{t('Last used')}</th><th></th></tr></thead>
		<tbody>
			{#each keys as key (key.id)}
				<tr>
					<td>{key.name}</td>
					<td><code>sk-aui-…{key.hint}</code></td>
					<td>{new Date(key.created_at).toLocaleDateString()}</td>
					<td>{key.last_used_at ? new Date(key.last_used_at).toLocaleString() : '—'}</td>
					<td><button class="danger small" onclick={() => revoke(key.id)}>{t('Revoke')}</button></td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
