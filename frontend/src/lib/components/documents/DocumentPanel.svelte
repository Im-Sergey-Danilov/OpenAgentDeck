<!-- Right-hand document pane of the side-by-side view: edit, save as a new version, export, close. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { untrack } from 'svelte';
	import { api } from '$lib/api/client';
	import type { DocumentInfo } from '$lib/api/types';
	import { toasts } from '$lib/stores/toasts.svelte';
	import SheetEditor from './SheetEditor.svelte';
	import SlidesEditor from './SlidesEditor.svelte';
	import TextEditor from './TextEditor.svelte';

	let { document, onsaved, onclose }: {
		document: DocumentInfo;
		onsaved: (doc: DocumentInfo) => void;
		onclose: () => void;
	} = $props();

	const FORMATS: Record<string, string[]> = {
		text: ['docx', 'odt', 'pdf', 'md', 'html'],
		sheet: ['xlsx', 'ods', 'csv'],
		slides: ['pptx', 'odp', 'pdf']
	};

	const initial = untrack(() => $state.snapshot(document));
	let draft = $state<DocumentInfo['content']>(structuredClone(initial.content));
	let title = $state(initial.title);
	let baseVersion = $state(initial.version);
	let dirty = $state(false);
	let saving = $state(false);
	let exportFormat = $state(initial.format);

	$effect(() => {
		const incoming = document;
		if (incoming.version !== baseVersion || !dirty) {
			if (dirty && incoming.version !== baseVersion) toasts.push(t('The assistant changed this document; your unsaved edits were replaced.'), 'info');
			draft = structuredClone($state.snapshot(incoming.content));
			title = incoming.title;
			baseVersion = incoming.version;
			exportFormat = incoming.format;
			dirty = false;
		}
	});

	function changed() {
		dirty = true;
	}

	async function save() {
		saving = true;
		try {
			const saved = await api.put<DocumentInfo>(`/api/documents/${document.id}`, {
				content: $state.snapshot(draft), title, base_version: baseVersion
			});
			dirty = false;
			baseVersion = saved.version;
			onsaved(saved);
			toasts.push(`Saved version ${saved.version}`, 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			saving = false;
		}
	}

	async function download() {
		if (dirty) await save();
		try {
			await api.download(`/api/documents/${document.id}/export?format=${exportFormat}`, `${title}.${exportFormat}`);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	function keydown(event: KeyboardEvent) {
		if ((event.ctrlKey || event.metaKey) && event.key === 's') {
			event.preventDefault();
			save();
		}
	}
</script>

<svelte:window onkeydown={keydown} />

<section class="panel">
	<header class="row">
		<input class="title" bind:value={title} oninput={changed} />
		<span class="badge" title={t('Version')}>v{baseVersion}{dirty ? ' •' : ''}</span>
		<button class="primary small" onclick={save} disabled={saving || !dirty}>{t('Save')}</button>
		<select class="format" bind:value={exportFormat}>
			{#each FORMATS[document.kind] as fmt (fmt)}<option value={fmt}>.{fmt}</option>{/each}
		</select>
		<button class="small" onclick={download} title={t('Download')}>⤓</button>
		<button class="ghost small" onclick={onclose} title={t('Close')}>✕</button>
	</header>
	<div class="body">
		{#key document.id + ':' + baseVersion}
			{#if document.kind === 'text'}
				<TextEditor bind:markdown={draft.markdown as string} onchange={changed} />
			{:else if document.kind === 'sheet'}
				<SheetEditor bind:sheets={draft.sheets!} onchange={changed} />
			{:else}
				<SlidesEditor bind:slides={draft.slides!} onchange={changed} />
			{/if}
		{/key}
	</div>
	<footer class="small muted">Last edited by {document.last_editor === 'agent' ? 'the assistant' : 'a person'} · the assistant reads your saved version</footer>
</section>

<style>
	.panel { display: flex; flex-direction: column; height: 100%; min-width: 0; background: var(--background); border-left: 1px solid var(--border); }
	header { padding: 0.5rem 0.75rem; gap: 0.4rem; border-bottom: 1px solid var(--border); }
	.title { font-weight: 600; border-color: transparent; }
	.title:hover { border-color: var(--border); }
	.format { width: auto; padding: 0.3rem; }
	.body { flex: 1; display: flex; flex-direction: column; min-height: 0; }
	footer { padding: 0.35rem 0.75rem; border-top: 1px solid var(--border); }
</style>
