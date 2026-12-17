<!-- Modal dialog with backdrop, title and close button. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { X } from '@lucide/svelte';
	import type { Snippet } from 'svelte';

	let { title, onclose, children, width = '520px' }: { title: string; onclose: () => void; children: Snippet; width?: string } = $props();
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && onclose()} />

<div class="backdrop" role="presentation" onclick={onclose}>
	<div class="dialog fade-in" role="dialog" aria-label={title} tabindex="-1" style:width
		onclick={(e) => e.stopPropagation()} onkeydown={() => {}}>
		<header><h3>{title}</h3><button class="icon" onclick={onclose} aria-label={t('Close')}><X size={18} /></button></header>
		<div class="body">{@render children()}</div>
	</div>
</div>

<style>
	.backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.4); backdrop-filter: blur(2px); display: grid; place-items: center; z-index: 80; padding: 1rem; }
	.dialog { max-width: 100%; max-height: 85vh; display: flex; flex-direction: column; background: var(--background); border: 1px solid var(--border); border-radius: 18px; box-shadow: var(--shadow-lg); }
	header { display: flex; align-items: center; justify-content: space-between; padding: 1rem 1rem 0.5rem 1.25rem; }
	h3 { margin: 0; }
	.body { padding: 0.5rem 1.25rem 1.25rem; overflow-y: auto; }
</style>
