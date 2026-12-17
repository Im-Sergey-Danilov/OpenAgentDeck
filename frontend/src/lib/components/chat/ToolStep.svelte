<!-- One agent activity step (tool call): icon, readable label, live state and expandable output. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { Brain, Check, ChevronRight, FileText, Globe, ListChecks, LoaderCircle, Plug, ShieldAlert, SquareTerminal, X } from '@lucide/svelte';
	import { toolIcon } from '$lib/chat/activity';

	let { name, label, phase, output }: {
		name: string;
		label: string;
		phase: 'running' | 'waiting' | 'done' | 'denied' | 'error' | 'queued';
		output?: string;
	} = $props();
	let open = $state(false);
	const icons = { globe: Globe, file: FileText, terminal: SquareTerminal, brain: Brain, plug: Plug, list: ListChecks };
	const Icon = $derived(icons[toolIcon(name)]);
</script>

<div class="step {phase}">
	<button class="head" onclick={() => output && (open = !open)} disabled={!output}>
		<span class="state">
			{#if phase === 'running' || phase === 'queued'}<LoaderCircle size={15} class="spin" />
			{:else if phase === 'waiting'}<ShieldAlert size={15} />
			{:else if phase === 'denied' || phase === 'error'}<X size={15} />
			{:else}<Check size={15} />{/if}
		</span>
		<Icon size={15} />
		<span class="label">{phase === 'waiting' ? t('{label} — waiting for your approval', { label }) : label}{phase === 'running' ? '…' : ''}</span>
		{#if output}<span class="chev" class:open><ChevronRight size={14} /></span>{/if}
	</button>
	{#if open && output}<pre class="output">{output}</pre>{/if}
</div>

<style>
	.step { font-size: 0.875rem; color: var(--muted); }
	.head { border: none; background: transparent; padding: 0.2rem 0.3rem 0.2rem 0; gap: 0.45rem; color: inherit; font-weight: 450; max-width: 100%; }
	.head:hover:not(:disabled) { background: transparent; color: var(--text); }
	.head:disabled { opacity: 1; cursor: default; }
	.label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.state { display: inline-flex; }
	.done .state { color: var(--success); }
	.running .state, .queued .state { color: var(--primary); }
	.running .label { color: var(--text); }
	.waiting .state { color: var(--warning); }
	.denied .state, .error .state { color: var(--danger); }
	.chev { display: inline-flex; transition: transform 0.15s; }
	.chev.open { transform: rotate(90deg); }
	.output { margin: 0.25rem 0 0.5rem 1.4rem; background: var(--code-bg); border: 1px solid var(--border); border-radius: 10px; padding: 0.6rem 0.75rem; font-size: 0.78rem; max-height: 280px; overflow: auto; white-space: pre-wrap; color: var(--text); font-family: var(--mono); }
	:global(.spin) { animation: spin 0.9s linear infinite; }
	@keyframes spin { to { transform: rotate(360deg); } }
</style>
