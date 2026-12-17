<!-- Collapsible view of the model's reasoning; open and live while the model is thinking. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { Brain, ChevronRight } from '@lucide/svelte';
	import StatusLine from './StatusLine.svelte';

	let { text, live }: { text: string; live: boolean } = $props();
	let open = $state(false);
	const since = Date.now();
	const words = $derived(text.trim().split(/\s+/).filter(Boolean).length);
</script>

<div class="thinking" class:live>
	<button class="head" onclick={() => (open = !open)}>
		<Brain size={15} />
		{#if live}
			<StatusLine text="Thinking" {since} />
		{:else}
			<span>{t('Thought process')} <span class="muted small">· {words} words</span></span>
		{/if}
		<span class="chev" class:open><ChevronRight size={15} /></span>
	</button>
	{#if open || live}
		<div class="body" class:clamped={live && !open}>{text}</div>
	{/if}
</div>

<style>
	.thinking { border-left: 2px solid var(--border); padding-left: 0.75rem; margin: 0.1rem 0; }
	.thinking.live { border-left-color: color-mix(in srgb, var(--primary) 50%, var(--border)); }
	.head { border: none; background: transparent; padding: 0.15rem 0; color: var(--muted); font-size: 0.88rem; gap: 0.45rem; }
	.head:hover { background: transparent !important; color: var(--text); }
	.chev { display: inline-flex; transition: transform 0.15s; }
	.chev.open { transform: rotate(90deg); }
	.body { white-space: pre-wrap; font-size: 0.85rem; color: var(--muted); line-height: 1.6; padding: 0.25rem 0 0.4rem; }
	.body.clamped { max-height: 7.5em; overflow: hidden; mask-image: linear-gradient(transparent, #000 40%); display: flex; flex-direction: column; justify-content: flex-end; }
</style>
