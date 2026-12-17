<!-- Admin: custom Python functions that the agent can call; they run in each user's sandbox. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface Fn { id?: string; name: string; description: string; parameters: object; code: string; enabled: boolean; requires_approval: boolean; network: boolean; min_role: string; }

	let items = $state<Fn[]>([]);
	let editing = $state<Fn | null>(null);
	let schemaText = $state('');
	let testArgs = $state('{}');
	let testOutput = $state('');

	async function load() {
		items = await api.get<Fn[]>('/api/admin/functions');
	}
	onMount(load);

	async function create() {
		const { code } = await api.get<{ code: string }>('/api/admin/functions/template');
		edit({ name: '', description: '', parameters: { type: 'object', properties: {} }, code, enabled: true, requires_approval: false, network: false, min_role: 'user' });
	}

	function edit(fn: Fn) {
		editing = structuredClone($state.snapshot(fn));
		schemaText = JSON.stringify(fn.parameters, null, 2);
		testOutput = '';
	}

	async function save() {
		if (!editing) return;
		try {
			editing.parameters = JSON.parse(schemaText);
		} catch {
			toasts.push('Parameters must be valid JSON schema', 'error');
			return;
		}
		try {
			const saved = editing.id
				? await api.put<Fn>(`/api/admin/functions/${editing.id}`, editing)
				: await api.post<Fn>('/api/admin/functions', editing);
			editing.id = saved.id;
			toasts.push('Saved', 'success');
			await load();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function test() {
		if (!editing?.id) return toasts.push('Save first', 'info');
		testOutput = 'Running…';
		try {
			testOutput = (await api.post<{ output: string }>(`/api/admin/functions/${editing.id}/test`, { args: JSON.parse(testArgs) })).output;
		} catch (e) {
			testOutput = (e as Error).message;
		}
	}

	async function remove(fn: Fn) {
		if (!confirm(`Delete ${fn.name}?`)) return;
		await api.delete(`/api/admin/functions/${fn.id}`);
		editing = null;
		await load();
	}
</script>

<div class="stack">
	<p class="small muted">Functions are Python tools: define <code>run(args, context)</code> returning text. They run in the calling user's
		isolated sandbox with the sandbox limits, so they cannot touch the server.</p>
	<div><button class="primary" onclick={create}>＋ Function</button></div>
	{#if editing}
		<div class="card stack">
			<div class="row">
				<label class="field grow">Name (tool name)<input bind:value={editing.name} placeholder="get_weather" /></label>
				<label class="field">Minimum role
					<select bind:value={editing.min_role}><option>user</option><option>power_user</option><option>admin</option></select>
				</label>
			</div>
			<label class="field">Description for the model<input bind:value={editing.description} /></label>
			<label class="field">Parameters (JSON schema)<textarea class="code" rows="5" bind:value={schemaText}></textarea></label>
			<label class="field">Code<textarea class="code" rows="14" bind:value={editing.code} spellcheck="false"></textarea></label>
			<div class="row">
				<label class="check"><input type="checkbox" bind:checked={editing.enabled} /> Enabled</label>
				<label class="check"><input type="checkbox" bind:checked={editing.requires_approval} /> Needs user approval</label>
				<label class="check"><input type="checkbox" bind:checked={editing.network} /> Network access</label>
			</div>
			<div class="row"><button class="primary" onclick={save}>Save</button><button onclick={() => (editing = null)}>Close</button></div>
			<div class="row"><input class="code" bind:value={testArgs} /><button onclick={test}>Test run</button></div>
			{#if testOutput}<pre>{testOutput}</pre>{/if}
		</div>
	{/if}
	<table>
		<thead><tr><th>Name</th><th>Description</th><th>Role</th><th>Status</th><th></th></tr></thead>
		<tbody>
			{#each items as fn (fn.id)}
				<tr>
					<td><code>{fn.name}</code></td><td class="small">{fn.description}</td><td><span class="badge">{fn.min_role}</span></td>
					<td class="small">{fn.enabled ? 'enabled' : 'disabled'}{fn.requires_approval ? ' · approval' : ''}{fn.network ? ' · network' : ''}</td>
					<td class="row"><button class="small" onclick={() => edit(fn)}>Edit</button><button class="small danger" onclick={() => remove(fn)}>Delete</button></td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>

<style>
	.code { font-family: ui-monospace, monospace; font-size: 0.85rem; }
	pre { background: var(--surface); padding: 0.6rem; border-radius: 8px; white-space: pre-wrap; margin: 0; }
</style>
