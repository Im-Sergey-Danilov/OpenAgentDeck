<!-- Generic editor for one settings section; changes apply live for everyone after saving. -->
<script lang="ts">
	import { trimOnBlur } from '$lib/utils/trim';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { models } from '$lib/stores/models.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import type { FieldSpec } from './fields';


	let { section, fields, title }: { section: string; fields: FieldSpec[]; title: string } = $props();
	let values = $state<Record<string, unknown>>({});
	let loaded = $state(false);

	onMount(async () => {
		const all = await api.get<Record<string, Record<string, unknown>>>('/api/admin/settings');
		values = all[section] ?? {};
		loaded = true;
	});

	async function reset() {
		if (!confirm(`Reset all ${title} settings to their defaults? Your changes in this section will be lost.`)) return;
		try {
			values = await api.delete(`/api/admin/settings/${section}`);
			if (['theme', 'branding', 'general'].includes(section)) await appConfig.load();
			toasts.push(`${title} reset to defaults`, 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function save() {
		try {
			values = await api.put(`/api/admin/settings/${section}`, values);
			toasts.push(`${title} saved`, 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}
</script>

{#if loaded}
	<div class="stack card" style="max-width: 720px">
		{#each fields as field (field.key)}
			{#if field.type === 'bool'}
				<label class="check"><input type="checkbox" bind:checked={values[field.key] as boolean} /> {field.label}</label>
			{:else}
				<label class="field">
					{field.label}
					{#if field.type === 'textarea'}
						<textarea rows="6" bind:value={values[field.key] as string}></textarea>
					{:else if field.type === 'number'}
						<input type="number" bind:value={values[field.key] as number} />
					{:else if field.type === 'select'}
						<select bind:value={values[field.key]}>
							{#each field.options ?? [] as option (option)}<option value={option}>{option}</option>{/each}
						</select>
					{:else if field.type === 'model'}
						<select bind:value={values[field.key]}>
							<option value="">(first available)</option>
							{#each models.items as model (model.id)}<option value={model.id}>{model.id}</option>{/each}
						</select>
					{:else if field.type === 'color'}
						<div class="row">
							<input type="color" style="width: 48px; padding: 2px" bind:value={values[field.key] as string} />
							<input bind:value={values[field.key] as string} />
						</div>
					{:else if field.type === 'models'}
						<div class="model-list">
							{#each models.items as model (model.id)}
								<label class="check small"><input type="checkbox" checked={((values[field.key] as string[]) ?? []).includes(model.id)}
									onchange={(e) => {
										const current = (values[field.key] as string[]) ?? [];
										values[field.key] = (e.target as HTMLInputElement).checked ? [...current, model.id] : current.filter((m) => m !== model.id);
									}} /> {model.id} <span class="muted">· {model.provider}</span></label>
							{/each}
						</div>
					{:else if field.type === 'lines'}
						<textarea rows="5" value={((values[field.key] as string[]) ?? []).join('\n')}
							oninput={(e) => (values[field.key] = (e.target as HTMLTextAreaElement).value.split('\n').map((l) => l.trim()).filter(Boolean))}></textarea>
					{:else if field.type === 'secret'}
						<input use:trimOnBlur type="password" autocomplete="new-password" bind:value={values[field.key] as string} />
					{:else}
						<input bind:value={values[field.key] as string} />
					{/if}
				</label>
			{/if}
			{#if field.help}<span class="small muted" style="margin-top: -0.45rem">{field.help}</span>{/if}
		{/each}
		<div class="row">
			<button class="primary" onclick={save}>Save</button>
			<span class="grow"></span>
			<button class="ghost" onclick={reset} title="Restore the original settings of this section">Reset to defaults</button>
		</div>
	</div>
{/if}

<style>
	.model-list { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 0.35rem; padding: 0.6rem; border: 1px solid var(--border); border-radius: 10px; color: var(--text); font-weight: 400; }
</style>
