<!-- Creative-mode task card: status, start-now action, live plan with step states, brief and result. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { Circle, CircleCheck, CircleDashed, CircleSlash, LoaderCircle, Play, Sparkles } from '@lucide/svelte';
	import type { Task } from '$lib/api/types';

	let { task, busy, onstart }: { task: Task; busy: boolean; onstart: () => void } = $props();
	let showBrief = $state(false);
	const labels: Record<Task['status'], string> = {
		interview: 'Clarifying the task', accepted: 'Starting', running: 'Working in the background', done: 'Finished', failed: 'Failed'
	};
	const done = $derived(task.plan.filter((s) => s.status === 'done' || s.status === 'skipped').length);
</script>

<div class="task card {task.status}">
	<div class="row">
		<span class="spark"><Sparkles size={16} /></span>
		<strong class="grow">{labels[task.status]}</strong>
		{#if task.plan.length}<span class="badge">{done}/{task.plan.length} steps</span>{/if}
		{#if task.status === 'interview'}
			<button class="primary small" disabled={busy} onclick={onstart} title={t('Stop asking questions and start the work now')}><Play size={14} /> {t('Start now')}</button>
		{/if}
	</div>
	{#if task.status === 'interview'}
		<p class="small muted hint">{t('Answer the questions, or press')} <b>{t('Start now')}</b> {t('and I will use sensible defaults. You can close this page while I work.')}</p>
	{/if}
	{#if task.plan.length}
		{#if task.plan.length}<div class="bar"><span style:width="{(done / task.plan.length) * 100}%"></span></div>{/if}
		<ol class="plan">
			{#each task.plan as step, i (i)}
				<li class={step.status}>
					{#if step.status === 'done'}<CircleCheck size={16} />
					{:else if step.status === 'in_progress'}<LoaderCircle size={16} class="spin" />
					{:else if step.status === 'skipped'}<CircleSlash size={16} />
					{:else}<Circle size={16} />{/if}
					<span><span class="title">{step.title}</span>{#if step.note}<span class="note">{step.note}</span>{/if}</span>
				</li>
			{/each}
		</ol>
	{:else if task.status === 'running' || task.status === 'accepted'}
		<div class="row small muted"><CircleDashed size={15} class="spin" /> {t('Planning…')}</div>
	{/if}
	{#if task.brief}
		<button class="ghost small brief-toggle" onclick={() => (showBrief = !showBrief)}>{showBrief ? 'Hide' : 'Show'} brief</button>
		{#if showBrief}<pre class="brief">{task.brief}</pre>{/if}
	{/if}
</div>

<style>
	.task { padding: 0.9rem 1rem; display: flex; flex-direction: column; gap: 0.6rem; border-color: color-mix(in srgb, var(--primary) 30%, var(--border)); background: color-mix(in srgb, var(--primary) 3%, var(--background)); }
	.task.done { border-color: color-mix(in srgb, var(--success) 40%, var(--border)); }
	.task.failed { border-color: color-mix(in srgb, var(--danger) 40%, var(--border)); }
	.spark { color: var(--primary); display: inline-flex; }
	.hint { margin: 0; }
	.bar { height: 4px; border-radius: 4px; background: var(--surface-2); overflow: hidden; }
	.bar span { display: block; height: 100%; background: var(--primary); transition: width 0.4s; }
	.plan { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.35rem; }
	.plan li { display: flex; gap: 0.5rem; align-items: flex-start; font-size: 0.88rem; color: var(--muted); }
	.plan li :global(svg) { flex-shrink: 0; margin-top: 2px; }
	.plan li.done :global(svg) { color: var(--success); }
	.plan li.in_progress { color: var(--text); font-weight: 500; }
	.plan li.in_progress :global(svg) { color: var(--primary); }
	.plan .note { display: block; font-size: 0.8rem; color: var(--muted); font-weight: 400; }
	.brief-toggle { align-self: flex-start; padding: 0.15rem 0.4rem; }
	.brief { margin: 0; white-space: pre-wrap; font-family: var(--font); font-size: 0.84rem; background: var(--surface); padding: 0.75rem; border-radius: 10px; max-height: 260px; overflow: auto; }
</style>
