<!-- Banner list of active, non-dismissed announcements. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { Megaphone, X } from '@lucide/svelte';
	import { announcements } from '$lib/stores/announcements.svelte';
	import Markdown from './Markdown.svelte';
</script>

{#each announcements.visible as item (item.id)}
	<div class="banner {item.level}">
		<Megaphone size={16} />
		<div class="grow"><strong>{item.title}</strong>{#if item.body}<Markdown source={item.body} />{/if}</div>
		<button class="icon" aria-label={t('Dismiss')} onclick={() => announcements.dismiss(item.id)}><X size={16} /></button>
	</div>
{/each}

<style>
	.banner { display: flex; gap: 0.7rem; align-items: flex-start; padding: 0.6rem 1rem; font-size: 0.9rem; border-bottom: 1px solid var(--border); background: color-mix(in srgb, var(--primary) 7%, var(--background)); color: var(--text); }
	.banner > :global(svg) { margin-top: 3px; color: var(--primary); flex-shrink: 0; }
	.banner.warning { background: color-mix(in srgb, var(--warning) 10%, var(--background)); }
	.banner.error { background: color-mix(in srgb, var(--danger) 9%, var(--background)); }
	.banner.success { background: color-mix(in srgb, var(--success) 9%, var(--background)); }
	.banner :global(.prose p) { margin: 0.1rem 0; }
	.icon { padding: 0.2rem; }
</style>
