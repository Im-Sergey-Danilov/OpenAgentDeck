<!-- The user's memory: what arrived from connected sources, searchable, with manual sync and wipe. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface MemoryEvent { id: string; kind: string; source: string; occurred_at: string; sender: string; subject: string; location: string; body: string; }
	interface Memory { enabled: boolean; stats: { source: string; kind: string; count: number; latest: string }[]; errors: Record<string, string>; events: MemoryEvent[]; }

	let data = $state<Memory | null>(null);
	let query = $state('');
	let syncing = $state(false);

	async function load() {
		data = await api.get<Memory>(`/api/me/memory?q=${encodeURIComponent(query)}`);
	}
	onMount(load);

	async function sync() {
		syncing = true;
		try {
			const result = await api.post<{ added: number }>('/api/me/memory/sync');
			toasts.push(`${result.added} new items`, 'success');
			await load();
		} finally {
			syncing = false;
		}
	}

	async function wipe() {
		if (!confirm(t('Delete everything in your memory? It will be rebuilt on the next sync.'))) return;
		await api.delete('/api/me/memory');
		await load();
	}
</script>

{#if data}
	<div class="stack">
		<p class="small muted">{t('The assistant remembers which emails and messages reached you, from whom, where and when, using your connected integrations (Settings → Integrations). It also keeps a short digest of each of your chats and what every file it created is for. Only you and your assistant runs can see it. Deleting a chat removes its memories.')}</p>
		{#if !data.enabled}<p class="muted">{t('The memory engine is disabled by your administrator.')}</p>{/if}
		<div class="row">
			{#each data.stats as stat (stat.source + stat.kind)}
				<div class="card"><div class="small muted">{stat.source} · {stat.kind}</div><strong>{stat.count}</strong></div>
			{:else}<span class="muted small">{t('Nothing remembered yet.')}</span>{/each}
		</div>
		{#each Object.values(data.errors) as error, i (i)}<p class="small" style="color: var(--danger)">Sync error: {error}</p>{/each}
		<div class="row">
			<input placeholder={t('Search memory')} bind:value={query} onkeydown={(e) => e.key === 'Enter' && load()} />
			<button onclick={load}>{t('Search')}</button>
			<button onclick={sync} disabled={syncing}>{syncing ? 'Syncing…' : 'Sync now'}</button>
			<button class="danger" onclick={wipe}>{t('Clear')}</button>
		</div>
		<table>
			<thead><tr><th>{t('When')}</th><th>{t('Source')}</th><th>{t('From')}</th><th>{t('Subject / where')}</th></tr></thead>
			<tbody>
				{#each data.events as event (event.id)}
					<tr title={event.body}>
						<td class="small">{new Date(event.occurred_at).toLocaleString()}</td>
						<td class="small">{event.source}</td>
						<td class="small">{event.sender}</td>
						<td>{event.subject || event.body.slice(0, 80)} <span class="small muted">{event.location}</span></td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}
