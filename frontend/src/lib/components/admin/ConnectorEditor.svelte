<!-- Editor for one integration: identity and description for the agent, connection details, credentials
     (each user or a shared service account), access and, for custom APIs, the endpoint definition. -->
<script lang="ts">
	import { trimOnBlur } from '$lib/utils/trim';
	import { untrack } from 'svelte';
	import StatusLine from '../chat/StatusLine.svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';
	import AiSetupPanel from './AiSetupPanel.svelte';
	import ValidationReportView from './ValidationReport.svelte';
	import { models } from '$lib/stores/models.svelte';
	import CustomApiEditor from './CustomApiEditor.svelte';
	import { credentialFields, type AiProposal, type Instance, type Kind, type ValidationReport } from './connectorTypes';

	let { instance, kind, groups, onsaved, oncancel }: {
		instance: Instance;
		kind: Kind;
		groups: { id: string; name: string }[];
		onsaved: () => void;
		oncancel: () => void;
	} = $props();

	let draft = $state<Instance>(structuredClone(untrack(() => $state.snapshot(instance))));
	let shared = $state<Record<string, string>>({});
	let saving = $state(false);
	let checking = $state(false);
	let checkStart = $state(0);
	let testResult = $state('');
	let report = $state<ValidationReport | null>(null);
	let testKey = $state('');
	const fields = $derived(credentialFields(kind, draft.options));

	async function check(): Promise<ValidationReport | null> {
		checking = true;
		checkStart = Date.now();
		try {
			report = await api.post<ValidationReport>('/api/admin/connectors/validate', {
				kind: draft.kind, name: draft.name, base_url: draft.base_url, options: $state.snapshot(draft.options),
				credential_mode: draft.credential_mode, shared_credentials: Object.keys(shared).length ? shared : null,
				test_key: testKey || null, instance_id: draft.id ?? null, model: models.defaultId
			});
			draft.options = report.options;
			editorKey += 1;
			return report;
		} catch (e) {
			toasts.push((e as Error).message, 'error');
			return null;
		} finally {
			checking = false;
		}
	}

	async function checkAndSave() {
		const result = await check();
		if (result?.ok) await save();
	}

	function disableFailing() {
		if (!report) return;
		const failing = new Set(report.smoke.filter((s) => !s.ok).map((s) => s.name));
		const operations = ((draft.options.operations as { name: string; enabled: boolean }[]) ?? []).map((op) =>
			failing.has(op.name) ? { ...op, enabled: false } : op);
		draft.options = { ...draft.options, operations };
		report = { ...report, smoke: report.smoke.filter((s) => s.ok) };
		editorKey += 1;
		toasts.push(`Disabled ${failing.size} endpoint(s)`, 'success');
	}

	async function save(andTest = false) {
		saving = true;
		try {
			const body = { ...$state.snapshot(draft), shared_credentials: Object.keys(shared).length ? shared : null };
			const saved = draft.id
				? await api.put<Instance>(`/api/admin/connectors/${draft.id}`, body)
				: await api.post<Instance>('/api/admin/connectors', body);
			draft.id = saved.id;
			draft.has_shared_credentials = saved.has_shared_credentials;
			shared = {};
			toasts.push(`${draft.name} saved`, 'success');
			if (andTest) await test();
			onsaved();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			saving = false;
		}
	}

	async function test() {
		testResult = 'Testing…';
		const result = await api.post<{ ok: boolean; detail: string }>(`/api/admin/connectors/${draft.id}/test`);
		testResult = (result.ok ? '✓ ' : '✕ ') + result.detail;
	}

	function applyProposal(proposal: AiProposal, testKey: string) {
		draft.name = draft.name || proposal.name;
		draft.base_url = proposal.base_url || draft.base_url;
		draft.description = proposal.description;
		draft.credential_mode = proposal.credential_mode;
		draft.options = { ...draft.options, ...proposal.options };
		report = proposal.report;
		if (testKey && proposal.credential_mode === 'shared') {
			const type = proposal.options.auth_type as string;
			if (type === 'bearer') shared = { token: testKey };
			else if (type === 'basic') shared = { username: testKey.split(':')[0], password: testKey.split(':').slice(1).join(':') };
			else if (type !== 'none') shared = { api_key: testKey };
		}
		editorKey += 1;
	}

	let editorKey = $state(0);
	const blocked = $derived(!!report && !report.ok);

	function toggleGroup(id: string) {
		draft.group_ids = draft.group_ids.includes(id) ? draft.group_ids.filter((g) => g !== id) : [...draft.group_ids, id];
	}
</script>

<div class="editor card stack fade-in">
	<div class="row"><h4 class="grow">{draft.id ? 'Edit' : 'New'} {kind.title} integration</h4><span class="small muted">{kind.description}</span></div>

	{#if kind.custom}<AiSetupPanel onresult={applyProposal} />{/if}

	<div class="grid">
		<label class="field">Display name<input bind:value={draft.name} placeholder={kind.custom ? 'e.g. Intranet' : `e.g. Company ${kind.title}`} /></label>
		<label class="field">URL<input use:trimOnBlur bind:value={draft.base_url} placeholder={kind.base_url_help} /></label>
	</div>
	<label class="field">What is this system? (the assistant reads this to know when to use it)
		<textarea rows="2" bind:value={draft.description} placeholder="e.g. Our internal employee directory and IT ticket system. Use it to look up colleagues or open IT tickets."></textarea>
	</label>
	{#each kind.option_fields as field (field.key)}
		<label class="field">{field.label}<input placeholder={field.help || field.default}
			value={(draft.options[field.key] as string) ?? field.default ?? ''}
			oninput={(e) => (draft.options = { ...draft.options, [field.key]: (e.target as HTMLInputElement).value })} /></label>
	{/each}

	{#if kind.custom}
		{#key editorKey}
			<CustomApiEditor bind:options={draft.options} bind:baseUrl={draft.base_url} bind:description={draft.description} />
		{/key}
	{/if}

	{#if fields.length}
		<div class="section">
			<div class="small muted label">Credentials</div>
			<div class="modes">
				<label class="check"><input type="radio" bind:group={draft.credential_mode} value="user" /> Each user signs in with their own account or key</label>
				<label class="check"><input type="radio" bind:group={draft.credential_mode} value="shared" /> Shared service account for everyone (set here)</label>
			</div>
			{#if draft.credential_mode === 'shared'}
				<div class="grid">
					{#each fields as field (field.key)}
						<label class="field">{field.label}
							<input use:trimOnBlur type={field.secret ? 'password' : 'text'} autocomplete="new-password" bind:value={shared[field.key]}
								placeholder={draft.has_shared_credentials ? '•••••••• (unchanged)' : field.help} />
						</label>
					{/each}
				</div>
				<p class="small muted">Stored encrypted. Never shown again, never sent to the model.</p>
			{:else}
				<p class="small muted">Users enter their credentials under Settings → Integrations.</p>
				<label class="field">Key for checking only (not saved)
					<input use:trimOnBlur type="password" autocomplete="new-password" bind:value={testKey} placeholder="Optional: your own key, to test before saving" />
				</label>
			{/if}
			<label class="field">Instructions for {draft.credential_mode === 'shared' ? 'admins' : 'users'}: where to get the {fields.map((f) => f.label.toLowerCase()).join(' / ')}
				<textarea rows="2" value={(draft.options.credential_help as string) ?? ''} placeholder="e.g. In the portal open Profile → API keys and create a key with read access."
					oninput={(e) => (draft.options = { ...draft.options, credential_help: (e.target as HTMLTextAreaElement).value })}></textarea>
			</label>
		</div>
	{/if}

	<div class="section">
		<div class="small muted label">Access</div>
		<label class="check"><input type="checkbox" bind:checked={draft.enabled} /> Enabled</label>
		<label class="check"><input type="checkbox" bind:checked={draft.for_everyone} /> Available to everyone</label>
		{#if !draft.for_everyone}
			<div class="row" style="flex-wrap: wrap">
				{#each groups as group (group.id)}
					<label class="check small"><input type="checkbox" checked={draft.group_ids.includes(group.id)} onchange={() => toggleGroup(group.id)} /> {group.name}</label>
				{:else}<span class="small muted">No groups yet — create them under People → Groups.</span>{/each}
			</div>
		{/if}
	</div>

	{#if report}<ValidationReportView {report} ondisablefailing={disableFailing} />{/if}

	<div class="row">
		<button class="primary" onclick={checkAndSave} disabled={saving || checking || !draft.name || !draft.base_url}>
			{checking ? 'Checking…' : saving ? 'Saving…' : 'Check and save'}</button>
		<button onclick={check} disabled={checking || !draft.base_url}>Check only</button>
		{#if blocked}<button class="ghost danger" onclick={() => save(false)} disabled={saving}>Save anyway</button>{/if}
		<button class="ghost" onclick={oncancel}>Close</button>
		{#if checking}<StatusLine text="Asking the model and calling the API" since={checkStart} />{/if}
		<span class="small muted grow">{testResult}</span>
	</div>
</div>

<style>
	.editor { border-color: color-mix(in srgb, var(--primary) 35%, var(--border)); }
	h4 { margin: 0; }
	.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
	.section { display: flex; flex-direction: column; gap: 0.5rem; padding-top: 0.75rem; border-top: 1px solid var(--border); }
	.label { font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; font-size: 0.72rem; }
	.modes { display: flex; flex-direction: column; gap: 0.35rem; }
</style>
