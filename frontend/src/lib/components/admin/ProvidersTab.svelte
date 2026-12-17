<!-- Admin: LLM connections (LiteLLM, vLLM, any OpenAI-compatible endpoint). -->
<script lang="ts">
	import { trimOnBlur } from '$lib/utils/trim';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { models } from '$lib/stores/models.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface Provider { id?: string; name: string; kind: string; base_url: string; enabled: boolean; model_allowlist: string[]; has_api_key?: boolean; api_key?: string | null; }

	const presets: Record<string, string> = { litellm: 'http://litellm:4000/v1', vllm: 'http://vllm:8000/v1', openai: 'https://api.openai.com/v1' };
	let providers = $state<Provider[]>([]);
	let editing = $state<Provider | null>(null);
	let allowlist = $state('');
	let testResult = $state<Record<string, string>>({});

	async function load() {
		providers = await api.get<Provider[]>('/api/admin/providers');
	}
	onMount(load);

	function edit(provider?: Provider) {
		editing = provider ? { ...$state.snapshot(provider), api_key: null } : { name: '', kind: 'litellm', base_url: presets.litellm, enabled: true, model_allowlist: [], api_key: '' };
		allowlist = editing.model_allowlist.join(', ');
	}

	async function save() {
		if (!editing) return;
		const body = { ...editing, model_allowlist: allowlist.split(',').map((s) => s.trim()).filter(Boolean) };
		try {
			if (editing.id) await api.put(`/api/admin/providers/${editing.id}`, body);
			else await api.post('/api/admin/providers', body);
			editing = null;
			await load();
			setTimeout(() => models.load(), 500);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function test(provider: Provider) {
		testResult[provider.id!] = 'Testing…';
		const result = await api.post<{ ok: boolean; models?: string[]; error?: string }>(`/api/admin/providers/${provider.id}/test`);
		testResult[provider.id!] = result.ok ? `✓ ${result.models?.length} models` : `✕ ${result.error}`;
	}

	async function remove(provider: Provider) {
		if (!confirm(`Delete ${provider.name}?`)) return;
		await api.delete(`/api/admin/providers/${provider.id}`);
		await load();
		models.load();
	}
</script>

<div class="stack">
	<p class="small muted">Connect LiteLLM (recommended: budgets and spend tracking), or vLLM / any OpenAI-compatible API directly.</p>
	<div><button class="primary" onclick={() => edit()}>＋ Connection</button></div>
	{#if editing}
		<div class="card stack">
			<div class="row">
				<label class="field grow">Name<input bind:value={editing.name} /></label>
				<label class="field">Type
					<select bind:value={editing.kind} onchange={() => editing && !editing.id && (editing.base_url = presets[editing.kind])}>
						<option value="litellm">LiteLLM</option><option value="vllm">vLLM</option><option value="openai">OpenAI-compatible</option>
					</select>
				</label>
			</div>
			<label class="field">Base URL<input use:trimOnBlur bind:value={editing.base_url} /></label>
			<label class="field">API key<input use:trimOnBlur type="password" bind:value={editing.api_key} placeholder={editing.has_api_key ? '•••••••• (unchanged)' : 'optional'} /></label>
			<label class="field">Model allow-list (comma separated, empty = all)<input bind:value={allowlist} /></label>
			<label class="check"><input type="checkbox" bind:checked={editing.enabled} /> Enabled</label>
			<div class="row"><button class="primary" onclick={save}>Save</button><button onclick={() => (editing = null)}>Cancel</button></div>
		</div>
	{/if}
	<table>
		<thead><tr><th>Name</th><th>Type</th><th>URL</th><th>Status</th><th></th></tr></thead>
		<tbody>
			{#each providers as provider (provider.id)}
				<tr>
					<td>{provider.name}</td><td><span class="badge">{provider.kind}</span></td>
					<td class="small">{provider.base_url}</td>
					<td class="small">{provider.enabled ? 'enabled' : 'disabled'} {testResult[provider.id!] ?? ''}</td>
					<td class="row">
						<button class="small" onclick={() => test(provider)}>Test</button>
						<button class="small" onclick={() => edit(provider)}>Edit</button>
						<button class="small danger" onclick={() => remove(provider)}>Delete</button>
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
