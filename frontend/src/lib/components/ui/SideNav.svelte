<!-- Grouped vertical navigation with icons, used by the settings and admin pages. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import type { NavItem } from './nav';

	let { groups, active = $bindable() }: { groups: { label: string; items: NavItem[] }[]; active: string } = $props();
</script>

<nav>
	{#each groups as group (group.label)}
		{#if group.label}<div class="group">{t(group.label)}</div>{/if}
		{#each group.items as item (item.id)}
			<button class:active={item.id === active} onclick={() => (active = item.id)}>
				<item.icon size={16} /> {t(item.label)}
			</button>
		{/each}
	{/each}
</nav>

<style>
	nav { display: flex; flex-direction: column; gap: 1px; width: 210px; flex-shrink: 0; position: sticky; top: 1rem; }
	.group { font-size: 0.7rem; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; padding: 0.9rem 0.65rem 0.3rem; }
	.group:first-child { padding-top: 0; }
	button { justify-content: flex-start; gap: 0.6rem; border: none; background: transparent; padding: 0.45rem 0.65rem; font-weight: 450; color: var(--muted); font-size: 0.9rem; }
	button :global(svg) { flex-shrink: 0; }
	button:hover { color: var(--text); }
	button.active { background: var(--surface); color: var(--text); font-weight: 550; }
	@media (max-width: 760px) { nav { width: 100%; position: static; flex-direction: row; flex-wrap: wrap; } .group { display: none; } }
</style>
