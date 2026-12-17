<!-- Dropdown menu anchored to a trigger; closes on outside click or Escape. -->
<script lang="ts">
	import type { Snippet } from 'svelte';

	let { trigger, children, align = 'left', direction = 'down', width = '240px' }: {
		trigger: Snippet<[() => void, boolean]>;
		children: Snippet<[() => void]>;
		align?: 'left' | 'right';
		direction?: 'down' | 'up';
		width?: string;
	} = $props();

	let open = $state(false);
	let root = $state<HTMLDivElement>();
	const toggle = () => (open = !open);
	const close = () => (open = false);

	function outside(event: MouseEvent) {
		if (open && root && !root.contains(event.target as Node)) close();
	}
</script>

<svelte:window onclick={outside} onkeydown={(e) => e.key === 'Escape' && close()} />

<div class="popover" bind:this={root}>
	{@render trigger(toggle, open)}
	{#if open}
		<div class="panel fade-in {align} {direction}" style:width role="menu">
			{@render children(close)}
		</div>
	{/if}
</div>

<style>
	.popover { position: relative; display: inline-flex; }
	.panel { position: absolute; z-index: 60; background: var(--background); border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow); padding: 0.35rem; display: flex; flex-direction: column; gap: 1px; max-height: 70vh; overflow-y: auto; }
	.panel.down { top: calc(100% + 6px); }
	.panel.up { bottom: calc(100% + 6px); }
	.panel.left { left: 0; }
	.panel.right { right: 0; }
	.panel :global(.menu-item) { display: flex; align-items: center; gap: 0.6rem; width: 100%; justify-content: flex-start; border: none; background: transparent; padding: 0.5rem 0.65rem; border-radius: 9px; font-size: 0.88rem; font-weight: 450; color: var(--text); text-align: left; text-decoration: none; }
	.panel :global(.menu-item:hover) { background: var(--surface); text-decoration: none; }
	.panel :global(.menu-item.danger) { color: var(--danger); }
	.panel :global(.menu-item svg) { color: var(--muted); flex-shrink: 0; }
	.panel :global(.menu-sep) { height: 1px; background: var(--border); margin: 0.3rem 0.2rem; }
	.panel :global(.menu-label) { font-size: 0.72rem; color: var(--muted); padding: 0.35rem 0.65rem 0.15rem; text-transform: uppercase; letter-spacing: 0.05em; font-weight: 600; }
</style>
