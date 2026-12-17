<!-- Per-user credentials for the integrations an admin made available; secrets are write-only. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { trimOnBlur } from '$lib/utils/trim';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import type { Integration } from '$lib/api/types';
	import { toasts } from '$lib/stores/toasts.svelte';

	let items = $state<Integration[]>([]);
	let drafts = $state<Record<string, Record<string, string>>>({});
	let status = $state<Record<string, string>>({});

	async function load() {
		items = await api.get<Integration[]>('/api/me/integrations');
		for (const item of items) drafts[item.id] ??= {};
	}

	onMount(load);

	async function save(item: Integration) {
		try {
			await api.put(`/api/me/integrations/${item.id}`, { values: drafts[item.id] });
			drafts[item.id] = {};
			await load();
			await verify(item);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function verify(item: Integration) {
		status[item.id] = 'Checking…';
		const result = await api.post<{ ok: boolean; detail: string }>(`/api/me/integrations/${item.id}/verify`);
		status[item.id] = (result.ok ? '✓ ' : '✕ ') + result.detail;
	}

	async function clear(item: Integration) {
		await api.delete(`/api/me/integrations/${item.id}`);
		status[item.id] = '';
		await load();
	}
</script>

<div class="stack">
	<p class="small muted" style="margin:0">{t('Your keys are encrypted with a key that belongs only to your account. They are never shown again, never shared with other users, and never sent to the AI model.')}</p>
	{#each items as item (item.id)}
		<div class="card stack">
			<div class="row">
				<strong class="grow">{item.name}</strong>
				<span class="badge">{item.title}</span>
				{#if item.managed}<span class="badge ok">{t('managed by your admin')}</span>
				{:else if item.configured}<span class="badge ok">{t('connected')}</span>{/if}
			</div>
			<p class="small muted" style="margin:0">{item.description} — {item.base_url}</p>
			{#if item.credential_help && !item.managed}<p class="help small">{item.credential_help}</p>{/if}
			{#each item.credential_fields as field (field.key)}
				<label class="field">
					{field.label}
					<input use:trimOnBlur type={field.secret ? 'password' : 'text'} autocomplete="off"
						placeholder={item.configured ? (field.secret ? '•••••••• (unchanged)' : '(unchanged)') : field.help}
						bind:value={drafts[item.id][field.key]} />
				</label>
			{/each}
			{#if !item.managed}
			<div class="row">
				<button class="primary" onclick={() => save(item)}>{t('Save')}</button>
				{#if item.configured}
					<button onclick={() => verify(item)}>{t('Test')}</button>
					<button class="danger" onclick={() => clear(item)}>{t('Remove')}</button>
				{/if}
				<span class="small muted">{status[item.id] ?? ''}</span>
			</div>
			{/if}
		</div>
	{:else}
		<p class="muted">{t('No integrations are available to you yet.')}</p>
	{/each}
</div>

<style>
	.help { margin: 0; padding: 0.5rem 0.7rem; border-radius: 10px; background: var(--surface); }
</style>
