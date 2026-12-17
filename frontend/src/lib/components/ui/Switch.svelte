<!-- Accessible on/off switch. -->
<script lang="ts">
	let { checked = $bindable(false), label = '', onchange }: { checked?: boolean; label?: string; onchange?: (v: boolean) => void } = $props();
</script>

<button type="button" class="switch" role="switch" aria-checked={checked} aria-label={label}
	onclick={() => { checked = !checked; onchange?.(checked); }}>
	<span class="knob"></span>
</button>

<style>
	.switch { width: 34px; height: 20px; padding: 0; border-radius: 999px; border: none; background: var(--surface-2); position: relative; flex-shrink: 0; }
	.switch:hover:not(:disabled) { background: var(--surface-2); filter: brightness(0.97); }
	.switch[aria-checked='true'] { background: var(--primary); }
	.knob { position: absolute; top: 3px; left: 3px; width: 14px; height: 14px; border-radius: 50%; background: #fff; box-shadow: 0 1px 2px rgb(0 0 0 / 0.3); transition: transform 0.15s; }
	.switch[aria-checked='true'] .knob { transform: translateX(14px); }
</style>
