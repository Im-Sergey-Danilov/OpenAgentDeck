<!-- Admin: every model from all connections — public or private (admins and chosen groups), enabled, names. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { Eye, EyeOff, Globe, Lock, RefreshCw, Search, Users } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { models as userModels } from '$lib/stores/models.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import Dialog from '../ui/Dialog.svelte';
	import Switch from '../ui/Switch.svelte';

	interface Model { id: string; provider: string; name: string; description: string; public: boolean; group_ids: string[]; enabled: boolean; configured: boolean; }
	interface Group { id: string; name: string; }

	let items = $state<Model[]>([]);
	let groups = $state<Group[]>([]);
	let filter = $state('');
	let editing = $state<Model | null>(null);
	let loading = $state(false);
	const shown = $derived(items.filter((m) => `${m.name} ${m.id} ${m.provider}`.toLowerCase().includes(filter.toLowerCase())));

	async function load(refresh = false) {
		loading = true;
		try {
			[items, groups] = await Promise.all([
				refresh ? api.post<Model[]>('/api/admin/models/refresh') : api.get<Model[]>('/api/admin/models'),
				api.get<Group[]>('/api/admin/groups')
			]);
		} finally {
			loading = false;
		}
	}
	onMount(() => load());

	async function save(model: Model, patch: Partial<Model>) {
		try {
			await api.put(`/api/admin/models/${encodeURIComponent(model.id)}`, patch);
			Object.assign(model, patch);
			userModels.load();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function saveEdit() {
		if (!editing) return;
		const target = items.find((m) => m.id === editing!.id)!;
		try {
			await api.put(`/api/admin/models/${encodeURIComponent(target.id)}`, {
				display_name: editing.name === editing.id ? '' : editing.name,
				description: editing.description,
				group_ids: editing.group_ids
			});
			Object.assign(target, { name: editing.name || target.id, description: editing.description, group_ids: editing.group_ids });
			userModels.load();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
			return;
		}
		editing = null;
		toasts.push('Model saved', 'success');
	}

	function groupNames(ids: string[]) {
		return groups.filter((g) => ids.includes(g.id)).map((g) => g.name).join(', ');
	}
</script>

<div class="stack">
	<div class="row">
		<label class="search"><Search size={15} /><input placeholder="Search models" bind:value={filter} /></label>
		<span class="grow"></span>
		<span class="small muted">{items.filter((m) => m.enabled && m.public).length} public · {items.filter((m) => m.enabled && !m.public).length} private · {items.filter((m) => !m.enabled).length} hidden</span>
		<button class="small" onclick={() => load(true)} disabled={loading}><RefreshCw size={14} class={loading ? 'spin' : ''} /> Refresh from connections</button>
	</div>

	<div class="table card">
		<table>
			<thead><tr><th>Model</th><th>Connection</th><th>Visibility</th><th>Enabled</th><th></th></tr></thead>
			<tbody>
				{#each shown as model (model.id)}
					<tr class:off={!model.enabled}>
						<td>
							<div class="name">{model.name}</div>
							{#if model.name !== model.id}<div class="small muted mono">{model.id}</div>{/if}
							{#if model.description}<div class="small muted">{model.description}</div>{/if}
						</td>
						<td class="small muted">{model.provider}</td>
						<td>
							<div class="vis">
								<button class:active={model.public} onclick={() => save(model, { public: true })} title="Everyone can use it"><Globe size={14} /> Public</button>
								<button class:active={!model.public} onclick={() => save(model, { public: false })} title="Only admins and selected groups"><Lock size={14} /> Private</button>
							</div>
							{#if !model.public}
								<div class="small muted groups"><Users size={12} /> {model.group_ids.length ? groupNames(model.group_ids) : 'admins only'}</div>
							{/if}
						</td>
						<td><Switch checked={model.enabled} label="Enabled" onchange={(v) => save(model, { enabled: v })} /></td>
						<td class="right"><button class="small" onclick={() => (editing = { ...$state.snapshot(model) })}>Edit</button></td>
					</tr>
				{:else}
					<tr><td colspan="5" class="muted empty">No models found. Add a connection under Models → Connections.</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
	<p class="small muted legend"><Eye size={13} /> Public: everyone sees it. <Lock size={13} /> Private: only admins and the groups you choose. <EyeOff size={13} /> Disabled: hidden from everyone.</p>
</div>

{#if editing}
	<Dialog title="Edit model" onclose={() => (editing = null)}>
		<div class="stack">
			<p class="small muted mono" style="margin:0">{editing.id} · {editing.provider}</p>
			<label class="field">Display name<input bind:value={editing.name} /></label>
			<label class="field">Description shown to users<input bind:value={editing.description} placeholder="e.g. Fast and cheap, good for everyday questions" /></label>
			<div class="field">
				<span>Groups that may use it while private</span>
				<div class="group-list">
					{#each groups as group (group.id)}
						<label class="check small"><input type="checkbox" checked={editing.group_ids.includes(group.id)}
							onchange={(e) => { if (!editing) return; editing.group_ids = (e.target as HTMLInputElement).checked ? [...editing.group_ids, group.id] : editing.group_ids.filter((g) => g !== group.id); }} /> {group.name}</label>
					{:else}<span class="small muted">No groups yet — create them under People → Groups.</span>{/each}
				</div>
			</div>
			<div class="row"><button class="primary" onclick={saveEdit}>Save</button><button class="ghost" onclick={() => (editing = null)}>Cancel</button></div>
		</div>
	</Dialog>
{/if}

<style>
	.search { display: flex; align-items: center; gap: 0.4rem; border: 1px solid var(--border); border-radius: 10px; padding: 0 0.6rem; color: var(--muted); width: 280px; }
	.search input { border: none; padding: 0.45rem 0; box-shadow: none !important; }
	.table { padding: 0; overflow: hidden; }
	td:first-child, th:first-child { padding-left: 1rem; }
	tr.off td { opacity: 0.55; }
	.name { font-weight: 550; }
	.mono { font-family: var(--mono); font-size: 0.75rem; }
	.vis { display: inline-flex; padding: 2px; gap: 2px; background: var(--surface); border-radius: 9px; }
	.vis button { border: none; background: transparent; padding: 0.25rem 0.55rem; font-size: 0.78rem; color: var(--muted); border-radius: 7px; gap: 0.3rem; }
	.vis button.active { background: var(--background); color: var(--text); box-shadow: var(--shadow-sm); }
	.groups { display: flex; align-items: center; gap: 0.3rem; margin-top: 0.3rem; }
	.right { text-align: right; }
	.empty { text-align: center; padding: 2rem; }
	.legend { display: flex; align-items: center; gap: 0.35rem; flex-wrap: wrap; margin: 0; }
	.group-list { display: grid; grid-template-columns: 1fr 1fr; gap: 0.3rem; color: var(--text); font-weight: 400; }
</style>
