<!-- Live "working" indicator: shimmering label, animated dots and elapsed seconds. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { onDestroy } from 'svelte';

	let { text, since }: { text: string; since: number } = $props();
	let now = $state(Date.now());
	const timer = setInterval(() => (now = Date.now()), 500);
	onDestroy(() => clearInterval(timer));
	const mounted = Date.now();
	const seconds = $derived(Math.max(0, Math.floor((now - (since > 0 ? since : mounted)) / 1000)));
</script>

<div class="status" aria-live="polite">
	<span class="pulse"><i></i><i></i><i></i></span>
	<span class="shimmer">{t(text)}</span>
	{#if seconds >= 2}<span class="time">{seconds}s</span>{/if}
</div>

<style>
	.status { display: inline-flex; align-items: center; gap: 0.55rem; font-size: 0.9rem; color: var(--muted); padding: 0.2rem 0; }
	.pulse { display: inline-flex; gap: 3px; }
	.pulse i { width: 6px; height: 6px; border-radius: 50%; background: var(--primary); opacity: 0.35; animation: bounce 1.2s infinite ease-in-out; }
	.pulse i:nth-child(2) { animation-delay: 0.15s; }
	.pulse i:nth-child(3) { animation-delay: 0.3s; }
	.shimmer { background: linear-gradient(90deg, var(--muted) 30%, var(--text) 50%, var(--muted) 70%); background-size: 200% 100%; -webkit-background-clip: text; background-clip: text; color: transparent; animation: shimmer 1.8s linear infinite; font-weight: 500; }
	.time { font-size: 0.78rem; font-variant-numeric: tabular-nums; opacity: 0.8; }
	@keyframes bounce { 0%, 80%, 100% { transform: translateY(0); opacity: 0.35; } 40% { transform: translateY(-4px); opacity: 1; } }
	@keyframes shimmer { from { background-position: 100% 0; } to { background-position: -100% 0; } }
</style>
