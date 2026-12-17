<!-- Result of checking an integration: model acceptance, connection, live endpoint tests and review notes. -->
<script lang="ts">
	import { CircleAlert, CircleCheck, Info, TriangleAlert, Wrench } from '@lucide/svelte';
	import type { ValidationReport } from './connectorTypes';

	let { report, ondisablefailing }: { report: ValidationReport; ondisablefailing?: () => void } = $props();
	const failing = $derived(report.smoke.filter((s) => !s.ok));
	const order = { error: 0, warning: 1, fixed: 2 };
	const issues = $derived([...report.issues].sort((a, b) => order[a.level] - order[b.level]));
</script>

<div class="report" class:bad={!report.ok} class:warn={report.ok && (failing.length > 0 || report.issues.some((i) => i.level === 'warning'))}>
	<div class="title">
		{#if !report.ok}<CircleAlert size={17} /> Problems found — fix them or save anyway
		{:else if failing.length || report.issues.some((i) => i.level === 'warning')}<TriangleAlert size={17} /> Passed with warnings
		{:else}<CircleCheck size={17} /> All checks passed{/if}
	</div>
	{#if report.model}
		<div class="line" class:fail={!report.model.ok}>
			{#if report.model.ok}<CircleCheck size={15} />{:else}<CircleAlert size={15} />{/if}
			<span><b>Model:</b> {report.model.ok ? report.model.detail : `${report.model.model} rejected the tools — ${report.model.detail}`}</span>
		</div>
	{/if}
	{#if report.connection}
		<div class="line" class:fail={!report.connection.ok}>
			{#if report.connection.ok}<CircleCheck size={15} />{:else}<CircleAlert size={15} />{/if}
			<span><b>Connection:</b> {report.connection.detail}</span>
		</div>
	{/if}
	{#if report.smoke.length}
		<div class="line" class:fail={failing.length > 0}>
			{#if failing.length}<TriangleAlert size={15} />{:else}<CircleCheck size={15} />{/if}
			<span><b>Live test:</b> {report.smoke.length - failing.length} of {report.smoke.length} read endpoints work</span>
		</div>
		{#each failing as item (item.operation)}
			<div class="sub fail"><code>{item.operation}</code> {item.detail}</div>
		{/each}
		{#if failing.length && ondisablefailing}
			<div><button class="small" onclick={ondisablefailing}>Disable failing endpoints</button></div>
		{/if}
	{/if}
	{#each issues as issue, i (i)}
		<div class="line {issue.level}">
			{#if issue.level === 'error'}<CircleAlert size={15} />{:else if issue.level === 'warning'}<Info size={15} />{:else}<Wrench size={15} />{/if}
			<span>{#if issue.operation}<code>{issue.operation}</code> {/if}{issue.message}</span>
		</div>
	{/each}
</div>

<style>
	.report { display: flex; flex-direction: column; gap: 0.35rem; padding: 0.8rem 0.95rem; border-radius: 12px; border: 1px solid color-mix(in srgb, var(--success) 40%, var(--border)); background: color-mix(in srgb, var(--success) 5%, var(--background)); font-size: 0.86rem; }
	.report.bad { border-color: color-mix(in srgb, var(--danger) 40%, var(--border)); background: color-mix(in srgb, var(--danger) 4%, var(--background)); }
	.title { display: flex; align-items: center; gap: 0.45rem; font-weight: 600; color: var(--success); margin-bottom: 0.15rem; }
	.bad .title { color: var(--danger); }
	.report.warn { border-color: color-mix(in srgb, var(--warning) 45%, var(--border)); background: color-mix(in srgb, var(--warning) 5%, var(--background)); }
	.warn .title { color: var(--warning); }
	.line { display: flex; gap: 0.45rem; align-items: flex-start; color: var(--text); }
	.line :global(svg) { flex-shrink: 0; margin-top: 2px; color: var(--success); }
	.line.fail :global(svg), .line.error :global(svg) { color: var(--danger); }
	.line.warning :global(svg) { color: var(--warning); }
	.line.fixed :global(svg) { color: var(--muted); }
	.line.fixed { color: var(--muted); }
	.sub { margin-left: 1.5rem; font-size: 0.8rem; color: var(--danger); }
	code { font-size: 0.78rem; background: var(--surface); padding: 0 0.3rem; border-radius: 5px; }
</style>
