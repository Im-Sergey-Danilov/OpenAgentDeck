<!-- Stack of transient notifications; clicking one with a link opens it. -->
<script lang="ts">
	import { goto } from '$app/navigation';
	import { CircleAlert, CircleCheck, Info, X } from '@lucide/svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
</script>

<div class="toasts">
	{#each toasts.items as toast (toast.id)}
		<div class="toast fade-in {toast.level}">
			<span class="icon-wrap">
				{#if toast.level === 'error'}<CircleAlert size={17} />{:else if toast.level === 'success'}<CircleCheck size={17} />{:else}<Info size={17} />{/if}
			</span>
			<button class="text" onclick={() => { toasts.dismiss(toast.id); if (toast.href) goto(toast.href); }}>{toast.text}</button>
			<button class="close" onclick={() => toasts.dismiss(toast.id)} aria-label="Dismiss"><X size={14} /></button>
		</div>
	{/each}
</div>

<style>
	.toasts { position: fixed; right: 1rem; bottom: 1rem; display: flex; flex-direction: column; gap: 0.5rem; z-index: 90; }
	.toast { display: flex; align-items: flex-start; gap: 0.6rem; max-width: 380px; padding: 0.75rem 0.8rem; background: var(--background); border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow); }
	.icon-wrap { display: inline-flex; color: var(--primary); margin-top: 1px; }
	.error .icon-wrap { color: var(--danger); }
	.success .icon-wrap { color: var(--success); }
	.text { border: none; background: transparent !important; padding: 0; text-align: left; font-weight: 450; justify-content: flex-start; white-space: pre-wrap; line-height: 1.45; }
	.close { border: none; background: transparent; padding: 0.1rem; color: var(--muted); }
</style>
