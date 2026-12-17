<!-- Admin: integrations overview, a catalog to add new ones (including custom APIs), and the editor. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { Blocks, Plus, Users, KeyRound } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import Dialog from '../ui/Dialog.svelte';
	import Switch from '../ui/Switch.svelte';
	import ConnectorEditor from './ConnectorEditor.svelte';
	import type { Instance, Kind } from './connectorTypes';

	let kinds = $state<Kind[]>([]);
	let instances = $state<Instance[]>([]);
	let groups = $state<{ id: string; name: string }[]>([]);
	let editing = $state<Instance | null>(null);
	let catalog = $state(false);
	const kindOf = (k: string) => kinds.find((x) => x.kind === k);

	async function load() {
		[kinds, instances, groups] = await Promise.all([
			api.get<Kind[]>('/api/admin/connectors/kinds'),
			api.get<Instance[]>('/api/admin/connectors'),
			api.get<{ id: string; name: string }[]>('/api/admin/groups')
		]);
	}
	onMount(load);

	function create(kind: Kind) {
		catalog = false;
		editing = { kind: kind.kind, name: '', base_url: '', options: kind.custom ? { auth_type: 'none', operations: [] } : {},
			enabled: true, for_everyone: true, group_ids: [], description: '', credential_mode: kind.custom ? 'shared' : 'user' };
	}

	async function toggle(instance: Instance, enabled: boolean) {
		await api.put(`/api/admin/connectors/${instance.id}`, { ...instance, enabled });
		await load();
	}

	async function remove(instance: Instance) {
		if (!confirm(`Delete ${instance.name}? Users' saved keys for it are removed too.`)) return;
		await api.delete(`/api/admin/connectors/${instance.id}`);
		editing = null;
		await load();
	}
</script>

<div class="stack">
	<div><button class="primary" onclick={() => (catalog = true)}><Plus size={16} /> Add integration</button></div>

	{#if editing && kindOf(editing.kind)}
		{#key editing.id ?? 'new'}
			<ConnectorEditor instance={editing} kind={kindOf(editing.kind)!} {groups} onsaved={load} oncancel={() => (editing = null)} />
		{/key}
	{/if}

	<div class="list">
		{#each instances as instance (instance.id)}
			<div class="item card">
				<div class="kind-icon">{(kindOf(instance.kind)?.title ?? '?').slice(0, 1)}</div>
				<div class="grow info">
					<div class="row"><strong>{instance.name}</strong><span class="badge">{kindOf(instance.kind)?.title ?? instance.kind}</span>
						{#if instance.credential_mode === 'shared'}<span class="badge" title="Shared service account"><KeyRound size={11} /> shared</span>{/if}
						{#if !instance.for_everyone}<span class="badge"><Users size={11} /> {instance.group_ids.length} groups</span>{/if}
					</div>
					<div class="small muted ellipsis">{instance.description || instance.base_url}</div>
				</div>
				<Switch checked={instance.enabled} label="Enabled" onchange={(v) => toggle(instance, v)} />
				<button class="small" onclick={() => (editing = instance)}>Edit</button>
				<button class="small danger" onclick={() => remove(instance)}>Delete</button>
			</div>
		{:else}
			<div class="card empty"><Blocks size={30} /><p>No integrations yet. Add a company system so the assistant can use it.</p></div>
		{/each}
	</div>
</div>

{#if catalog}
	<Dialog title="Add an integration" width="760px" onclose={() => (catalog = false)}>
		<div class="catalog">
			{#each kinds as kind (kind.kind)}
				<button class="kind" class:custom={kind.custom} onclick={() => create(kind)}>
					<span class="kind-icon">{kind.title.slice(0, 1)}</span>
					<span class="grow"><strong>{kind.title}</strong><span class="small muted">{kind.description}</span></span>
				</button>
			{/each}
		</div>
	</Dialog>
{/if}

<style>
	.list { display: flex; flex-direction: column; gap: 0.5rem; }
	.item { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem 1rem; }
	.info { display: flex; flex-direction: column; gap: 0.15rem; }
	.ellipsis { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.kind-icon { width: 36px; height: 36px; border-radius: 10px; display: grid; place-items: center; font-weight: 700; color: var(--primary); background: color-mix(in srgb, var(--primary) 12%, var(--background)); flex-shrink: 0; }
	.empty { text-align: center; color: var(--muted); padding: 2rem; }
	.catalog { display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; }
	.kind { justify-content: flex-start; align-items: flex-start; gap: 0.75rem; text-align: left; padding: 0.75rem; border-radius: 14px; font-weight: 400; }
	.kind strong { display: block; font-weight: 600; margin-bottom: 0.15rem; }
	.kind.custom { grid-column: 1 / -1; border-color: color-mix(in srgb, var(--primary) 40%, var(--border)); background: color-mix(in srgb, var(--primary) 4%, var(--background)); }
	@media (max-width: 700px) { .catalog { grid-template-columns: 1fr; } }
</style>
