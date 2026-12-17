<!-- Image setting: preview, upload to the server, or paste a URL. -->
<script lang="ts">
	import { ImageUp, X } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';

	let { label, value = $bindable(''), hint = '', dark = false }: { label: string; value: string; hint?: string; dark?: boolean } = $props();
	let picker = $state<HTMLInputElement>();
	let uploading = $state(false);

	async function upload(file: File) {
		uploading = true;
		const form = new FormData();
		form.append('file', file);
		try {
			value = (await api.upload<{ url: string }>('/api/admin/branding/assets', form)).url;
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			uploading = false;
		}
	}
</script>

<div class="image-field">
	<div class="preview" class:dark>
		{#if value}<img src={value} alt="" />{:else}<span class="small muted">None</span>{/if}
	</div>
	<div class="grow stack" style="gap: 0.35rem">
		<span class="label">{label}</span>
		<div class="row">
			<button class="small" onclick={() => picker?.click()} disabled={uploading}><ImageUp size={15} /> {uploading ? 'Uploading…' : 'Upload'}</button>
			<input class="url" placeholder="or paste an image URL" bind:value />
			{#if value}<button class="icon" title="Remove" onclick={() => (value = '')}><X size={15} /></button>{/if}
		</div>
		{#if hint}<span class="small muted">{hint}</span>{/if}
	</div>
	<input type="file" accept="image/*,.ico,.svg" hidden bind:this={picker}
		onchange={(e) => { const f = (e.target as HTMLInputElement).files?.[0]; if (f) upload(f); }} />
</div>

<style>
	.image-field { display: flex; gap: 1rem; align-items: center; }
	.preview { width: 88px; height: 64px; border-radius: 12px; border: 1px dashed var(--border); display: grid; place-items: center; background: var(--surface); flex-shrink: 0; overflow: hidden; }
	.preview.dark { background: #17171a; }
	.preview img { max-width: 80%; max-height: 80%; object-fit: contain; }
	.label { font-size: 0.82rem; font-weight: 500; color: var(--muted); }
	.url { font-size: 0.84rem; padding: 0.35rem 0.6rem; }
</style>
