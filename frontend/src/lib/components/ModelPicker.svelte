<!-- Model selector with search; users can star a model as their personal default or fall back to the admin's. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { Check, ChevronDown, Cpu, Lock, RotateCcw, Star } from '@lucide/svelte';
	import { models } from '$lib/stores/models.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import Popover from './ui/Popover.svelte';

	let { value = $bindable(), onpick }: { value: string | null; onpick?: (id: string) => void } = $props();
	let query = $state('');
	const filtered = $derived(models.items.filter((m) => `${m.name} ${m.id}`.toLowerCase().includes(query.toLowerCase())));

	async function star(event: MouseEvent, id: string | null) {
		event.stopPropagation();
		try {
			await models.setPersonalDefault(id);
			toasts.push(id ? `${models.nameOf(id)} is now your default model` : 'Using the organisation default model again', 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}
</script>

{#if models.locked}
	<span class="picker locked" title={t('Your administrator set this model for everyone')}><span class="name">{models.nameOf(value ?? models.defaultId) || 'No model'}</span><Lock size={14} /></span>
{:else}
<Popover width="340px">
	{#snippet trigger(toggle)}
		<button class="picker" onclick={toggle}>
			<span class="name">{value ? models.nameOf(value) : (models.items.length ? 'Select a model' : 'No models configured')}</span>
			<ChevronDown size={16} />
		</button>
	{/snippet}
	{#snippet children(close)}
		{#if models.items.length > 6}<input class="search" placeholder={t('Search models')} bind:value={query} />{/if}
		{#each filtered as model (model.id)}
			<div class="option">
				<button class="menu-item" onclick={() => { value = model.id; onpick?.(model.id); close(); }}>
					<Cpu size={16} />
					<span class="grow"><span class="model">{model.name}{#if model.id === models.defaultId}<span class="tag">{t('default')}</span>{/if}</span>
						<span class="provider">{model.description || model.provider}</span></span>
					{#if model.id === value}<Check size={16} />{/if}
				</button>
				<button class="star" class:on={model.id === models.personalDefault} title={model.id === models.personalDefault ? 'Your default model' : 'Make this my default model'}
					onclick={(e) => star(e, model.id === models.personalDefault ? null : model.id)}>
					<Star size={15} fill={model.id === models.personalDefault ? 'currentColor' : 'none'} />
				</button>
			</div>
		{:else}
			<p class="small muted empty">{t('No models. An administrator can add a connection in the admin panel.')}</p>
		{/each}
		{#if models.personalDefault}
			<div class="menu-sep"></div>
			<button class="menu-item" onclick={(e) => star(e, null)}><RotateCcw size={15} />
				<span class="grow">{t('Use organisation default')}<span class="provider">{models.nameOf(models.orgDefault) || 'set by your administrator'}</span></span></button>
		{/if}
	{/snippet}
</Popover>
{/if}

<style>
	.picker { border: none; background: transparent; font-size: 1.02rem; font-weight: 600; padding: 0.4rem 0.6rem; gap: 0.35rem; border-radius: 10px; }
	.locked { display: inline-flex; align-items: center; gap: 0.4rem; cursor: default; color: var(--text); }
	.locked :global(svg) { color: var(--muted); }
	.name { max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.search { margin-bottom: 0.3rem; }
	.option { display: flex; align-items: center; border-radius: 9px; }
	.option:hover { background: var(--surface); }
	.option :global(.menu-item:hover) { background: transparent; }
	.model { display: flex; align-items: center; gap: 0.4rem; font-weight: 500; overflow: hidden; text-overflow: ellipsis; }
	.tag { font-size: 0.65rem; font-weight: 600; color: var(--primary); background: color-mix(in srgb, var(--primary) 12%, transparent); padding: 0 0.35rem; border-radius: 6px; }
	.provider { display: block; font-size: 0.75rem; color: var(--muted); font-weight: 400; }
	.star { border: none; background: transparent; padding: 0.4rem; margin-right: 0.2rem; color: var(--muted); opacity: 0.35; border-radius: 8px; }
	.option:hover .star, .star.on { opacity: 1; }
	.star.on { color: #f59e0b; }
	.star:hover { background: var(--surface-2) !important; }
	.empty { padding: 0.5rem; margin: 0; }
</style>
