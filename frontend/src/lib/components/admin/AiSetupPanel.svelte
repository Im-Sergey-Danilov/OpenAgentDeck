<!-- "Set up with AI": finds the API description, lets a chosen model design the whole integration, optionally tests a key. -->
<script lang="ts">
	import { CircleAlert, CircleCheck, Sparkles, Wand2 } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { models } from '$lib/stores/models.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import { trimOnBlur } from '$lib/utils/trim';
	import StatusLine from '../chat/StatusLine.svelte';
	import type { AiProposal } from './connectorTypes';
	import ValidationReportView from './ValidationReport.svelte';


	let { onresult }: { onresult: (proposal: AiProposal, testKey: string) => void } = $props();

	let address = $state('');
	let apiBase = $state('');
	let pasted = $state('');
	let showPaste = $state(false);
	let model = $state(models.defaultId ?? '');
	let notes = $state('');
	let testKey = $state('');
	let busy = $state(false);
	let since = $state(0);
	let result = $state<AiProposal | null>(null);

	async function run() {
		busy = true;
		since = Date.now();
		result = null;
		try {
			result = await api.post<AiProposal>('/api/admin/connectors/ai-setup', {
				model, notes: notes || null, test_key: testKey || null,
				text: showPaste ? pasted : null,
				url: !showPaste ? address : null,
				base_url: apiBase || null
			});
			onresult(result, testKey);
			toasts.push(`Set up ${result.name}: ${result.enabled_count} of ${result.total_count} endpoints enabled. Review and save.`, 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			busy = false;
		}
	}
</script>

<div class="ai card">
	<div class="row head"><span class="spark"><Sparkles size={17} /></span><strong class="grow">Set up with AI</strong>
		<button class="ghost small" onclick={() => (showPaste = !showPaste)}>{showPaste ? 'Use an address' : 'Paste the spec instead'}</button></div>
	<p class="small muted intro">Give the API's address (or its OpenAPI/Swagger URL). A model reads the description and fills in everything below:
		name, description for the assistant, authentication, what users must provide, and every endpoint. You review before saving.</p>
	{#if showPaste}
		<label class="field">OpenAPI / Swagger spec
			<textarea rows="5" placeholder="Paste the OpenAPI / Swagger JSON or YAML" bind:value={pasted}></textarea>
		</label>
	{:else}
		<label class="field">Where is the API description?
			<input use:trimOnBlur placeholder="API address, documentation page or spec URL, e.g. https://intranet.example.com/api/docs" bind:value={address} />
		</label>
	{/if}
	<label class="field">API base URL {showPaste ? '(required unless the spec contains it)' : '(optional — taken from the spec if empty)'}
		<input use:trimOnBlur placeholder="Where requests go, e.g. https://intranet.example.com/api" bind:value={apiBase} />
	</label>
	<div class="grid">
		<label class="field">Model that does the setup
			<select bind:value={model}>{#each models.items as m (m.id)}<option value={m.id}>{m.name}</option>{/each}</select>
		</label>
		<label class="field">API key for a connection test (optional)
			<input use:trimOnBlur type="password" autocomplete="new-password" placeholder="If shared, it is saved as the service account" bind:value={testKey} />
		</label>
	</div>
	<label class="field">What should the assistant be able to do? (optional)
		<input bind:value={notes} placeholder="e.g. look up employees and open IT tickets, nothing administrative" />
	</label>
	<div class="row">
		<button class="primary" onclick={run} disabled={busy || !model || (showPaste ? !pasted : !address)}><Wand2 size={16} /> {busy ? 'Working…' : 'Set up with AI'}</button>
		{#if busy}<StatusLine text="Reading the API and designing the tools" {since} />{/if}
	</div>
	{#if result}
		<div class="result small">
			<div><CircleCheck size={14} /> Read <code>{result.source}</code> with {models.nameOf(result.model)} — {result.enabled_count} of {result.total_count} endpoints enabled.</div>
			{#if result.test}
				<div class:bad={!result.test.ok}>{#if result.test.ok}<CircleCheck size={14} />{:else}<CircleAlert size={14} />{/if}
					Connection test: {result.test.ok ? 'works' : 'failed'} — {result.test.detail}</div>
			{/if}
			{#each result.warnings as warning, i (i)}<div class="bad"><CircleAlert size={14} /> {warning}</div>{/each}
		</div>
		{#if result.report}<ValidationReportView report={result.report} />{/if}
	{/if}
</div>

<style>
	.ai { display: flex; flex-direction: column; gap: 0.7rem; border-color: color-mix(in srgb, var(--primary) 40%, var(--border)); background: color-mix(in srgb, var(--primary) 4%, var(--background)); box-shadow: none; }
	.spark { color: var(--primary); display: inline-flex; }
	.intro { margin: -0.3rem 0 0; }
	.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
	.result { display: flex; flex-direction: column; gap: 0.3rem; color: var(--success); }
	.result div { display: flex; align-items: center; gap: 0.4rem; }
	.result .bad { color: var(--danger); }
	.result code { color: var(--text); }
</style>
