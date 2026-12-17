<!-- Custom API definition: authentication, OpenAPI import and the list of operations exposed to the agent. -->
<script lang="ts">
	import { ChevronDown, ChevronRight, FileDown, Plus, Trash2 } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';
	import Switch from '../ui/Switch.svelte';
	import { CUSTOM_AUTH, type Operation, type Param } from './connectorTypes';

	let { options = $bindable(), baseUrl = $bindable(), description = $bindable() }: {
		options: Record<string, unknown>;
		baseUrl: string;
		description: string;
	} = $props();

	let specUrl = $state('');
	let specText = $state('');
	let importing = $state(false);
	let showPaste = $state(false);
	let expanded = $state<number | null>(null);
	const operations = $derived((options.operations as Operation[]) ?? []);

	function setOperations(list: Operation[]) {
		options = { ...options, operations: list };
	}

	async function importSpec() {
		importing = true;
		try {
			const result = await api.post<{ title: string; description: string; base_url: string; operations: Operation[] }>(
				'/api/admin/connectors/openapi', { url: specUrl || null, text: specText || null });
			const existing = new Set(operations.map((o) => `${o.method} ${o.path}`));
			setOperations([...operations, ...result.operations.filter((o) => !existing.has(`${o.method} ${o.path}`))]);
			if (!baseUrl && result.base_url) baseUrl = result.base_url;
			if (!description && result.description) description = result.description;
			toasts.push(`Imported ${result.operations.length} endpoints from “${result.title}”. Reading endpoints are switched on; review the others.`, 'success');
			showPaste = false;
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			importing = false;
		}
	}

	function addOperation() {
		setOperations([...operations, { name: 'new_operation', description: '', method: 'GET', path: '/', params: [], writes: false, enabled: true }]);
		expanded = operations.length;
	}

	function update(index: number, patch: Partial<Operation>) {
		setOperations(operations.map((o, i) => (i === index ? { ...o, ...patch } : o)));
	}

	function updateParam(index: number, p: number, patch: Partial<Param>) {
		update(index, { params: operations[index].params.map((x, j) => (j === p ? { ...x, ...patch } : x)) });
	}
</script>

<div class="stack">
	<div class="grid">
		<label class="field">Authentication
			<select value={options.auth_type ?? 'none'} onchange={(e) => (options = { ...options, auth_type: (e.target as HTMLSelectElement).value })}>
				{#each Object.entries(CUSTOM_AUTH) as [key, auth] (key)}<option value={key}>{auth.label}</option>{/each}
			</select>
		</label>
		{#if options.auth_type === 'header'}
			<label class="field">Header name<input value={options.auth_header ?? 'X-API-Key'} oninput={(e) => (options = { ...options, auth_header: (e.target as HTMLInputElement).value })} /></label>
		{:else if options.auth_type === 'query'}
			<label class="field">Query parameter<input value={options.auth_query ?? 'api_key'} oninput={(e) => (options = { ...options, auth_query: (e.target as HTMLInputElement).value })} /></label>
		{:else}
			<label class="field">Health-check path (for “Test”)<input value={options.verify_path ?? ''} placeholder="/health" oninput={(e) => (options = { ...options, verify_path: (e.target as HTMLInputElement).value })} /></label>
		{/if}
	</div>

	<div class="import card">
		<div class="row"><FileDown size={17} /><strong class="grow">Import from OpenAPI / Swagger</strong>
			<button class="ghost small" onclick={() => (showPaste = !showPaste)}>{showPaste ? 'Use a URL' : 'Paste the spec'}</button></div>
		{#if showPaste}
			<textarea rows="6" placeholder="Paste the OpenAPI JSON or YAML" bind:value={specText}></textarea>
		{:else}
			<input placeholder="https://intranet.example.com/openapi.json" bind:value={specUrl} />
		{/if}
		<div><button class="small" onclick={importSpec} disabled={importing || (!specUrl && !specText)}>{importing ? 'Importing…' : 'Import endpoints'}</button></div>
	</div>

	<div class="ops-head row">
		<strong class="grow">Endpoints the assistant may call ({operations.filter((o) => o.enabled).length} of {operations.length} on)</strong>
		<button class="small" onclick={addOperation}><Plus size={15} /> Add endpoint</button>
	</div>
	<div class="ops">
		{#each operations as op, i (i)}
			<div class="op" class:off={!op.enabled}>
				<div class="op-row">
					<Switch checked={op.enabled} label="Enabled" onchange={(v) => update(i, { enabled: v })} />
					<span class="method {op.method.toLowerCase()}">{op.method}</span>
					<code class="path">{op.path}</code>
					<span class="grow name">{op.name}</span>
					{#if op.writes}<span class="badge warn">needs approval</span>{/if}
					<button class="icon" onclick={() => (expanded = expanded === i ? null : i)} aria-label="Edit">
						{#if expanded === i}<ChevronDown size={16} />{:else}<ChevronRight size={16} />{/if}
					</button>
				</div>
				{#if expanded === i}
					<div class="op-edit stack">
						<div class="grid three">
							<label class="field">Method
								<select value={op.method} onchange={(e) => update(i, { method: (e.target as HTMLSelectElement).value })}>
									{#each ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'] as m (m)}<option>{m}</option>{/each}
								</select>
							</label>
							<label class="field">Path (use {'{param}'})<input value={op.path} oninput={(e) => update(i, { path: (e.target as HTMLInputElement).value })} /></label>
							<label class="field">Tool name<input value={op.name} oninput={(e) => update(i, { name: (e.target as HTMLInputElement).value })} /></label>
						</div>
						<label class="field">What it does (the assistant reads this)<input value={op.description} oninput={(e) => update(i, { description: (e.target as HTMLInputElement).value })} /></label>
						<label class="check small"><input type="checkbox" checked={op.writes} onchange={(e) => update(i, { writes: (e.target as HTMLInputElement).checked })} /> Changes data — ask the user before calling</label>
						<div class="small muted">Parameters</div>
						{#each op.params as param, p (p)}
							<div class="param">
								<input value={param.name} placeholder="name" oninput={(e) => updateParam(i, p, { name: (e.target as HTMLInputElement).value })} />
								<select value={param.in} onchange={(e) => updateParam(i, p, { in: (e.target as HTMLSelectElement).value as Param['in'] })}>
									<option value="query">query</option><option value="path">path</option><option value="body">body</option>
								</select>
								<select value={param.type} onchange={(e) => updateParam(i, p, { type: (e.target as HTMLSelectElement).value })}>
									{#each ['string', 'integer', 'number', 'boolean', 'object', 'array'] as t (t)}<option>{t}</option>{/each}
								</select>
								<input value={param.description} placeholder="description" oninput={(e) => updateParam(i, p, { description: (e.target as HTMLInputElement).value })} />
								<label class="check small"><input type="checkbox" checked={param.required} onchange={(e) => updateParam(i, p, { required: (e.target as HTMLInputElement).checked })} /> required</label>
								<button class="icon" onclick={() => update(i, { params: op.params.filter((_, j) => j !== p) })}><Trash2 size={14} /></button>
							</div>
						{/each}
						<div class="row">
							<button class="small" onclick={() => update(i, { params: [...op.params, { name: '', in: 'query', type: 'string', description: '', required: false }] })}><Plus size={14} /> Parameter</button>
							<span class="grow"></span>
							<button class="small danger" onclick={() => { setOperations(operations.filter((_, j) => j !== i)); expanded = null; }}><Trash2 size={14} /> Remove endpoint</button>
						</div>
					</div>
				{/if}
			</div>
		{:else}
			<p class="small muted">No endpoints yet. Import an OpenAPI spec or add endpoints by hand.</p>
		{/each}
	</div>
</div>

<style>
	.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
	.grid.three { grid-template-columns: 110px 1fr 1fr; }
	.import { display: flex; flex-direction: column; gap: 0.6rem; background: var(--surface); box-shadow: none; }
	.ops { display: flex; flex-direction: column; border: 1px solid var(--border); border-radius: 14px; overflow: hidden; }
	.op { border-bottom: 1px solid var(--border); }
	.op:last-child { border-bottom: none; }
	.op.off .op-row { opacity: 0.6; }
	.op-row { display: flex; align-items: center; gap: 0.6rem; padding: 0.5rem 0.75rem; }
	.method { font-size: 0.68rem; font-weight: 700; padding: 0.15rem 0.4rem; border-radius: 6px; background: var(--surface-2); min-width: 48px; text-align: center; }
	.method.get { color: #059669; } .method.post { color: #2563eb; } .method.put, .method.patch { color: #d97706; } .method.delete { color: #dc2626; }
	.path { font-size: 0.8rem; max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.name { font-size: 0.82rem; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.op-edit { padding: 0.75rem 1rem 1rem; background: color-mix(in srgb, var(--surface) 45%, transparent); }
	.param { display: grid; grid-template-columns: 1fr 90px 95px 2fr auto auto; gap: 0.4rem; align-items: center; }
	.param input, .param select { padding: 0.35rem 0.5rem; font-size: 0.84rem; }
</style>
