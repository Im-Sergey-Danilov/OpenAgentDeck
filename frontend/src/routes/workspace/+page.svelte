<!-- Workspace: the user's sandbox files (what the assistant created or used) and, if allowed, a terminal. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { ChevronRight, Download, File as FileIcon, FileText, Folder, FolderPlus, House, Image, RefreshCw, SquareTerminal, Trash2, Upload } from '@lucide/svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { sandboxAccess } from '$lib/stores/sandbox.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import { formatSize } from '$lib/utils/dates';
	import Terminal from '$lib/components/workspace/Terminal.svelte';

	interface Entry { name: string; path: string; is_dir: boolean; size: number | null; modified: string; }

	let path = $state('/');
	let entries = $state<Entry[]>([]);
	let loading = $state(false);
	let dragging = $state(false);
	let showTerminal = $state(false);
	let picker = $state<HTMLInputElement>();
	const crumbs = $derived(path.split('/').filter(Boolean));
	const info = $derived(sandboxAccess.info);

	async function load(target = path) {
		loading = true;
		try {
			entries = await api.get<Entry[]>(`/api/workspace?path=${encodeURIComponent(target)}`);
			path = target;
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			loading = false;
		}
	}

	onMount(async () => {
		await sandboxAccess.load();
		if (sandboxAccess.info?.allowed) load('/');
	});

	async function upload(files: FileList | File[]) {
		for (const file of Array.from(files)) {
			const form = new FormData();
			form.append('file', file);
			form.append('path', path);
			try {
				await api.upload('/api/workspace/upload', form);
			} catch (e) {
				toasts.push(`${file.name}: ${(e as Error).message}`, 'error');
			}
		}
		await load();
		sandboxAccess.load();
	}

	async function newFolder() {
		const name = prompt('Folder name');
		if (!name) return;
		await api.post('/api/workspace/folder', { path: `${path.replace(/\/$/, '')}/${name}` });
		await load();
	}

	async function remove(entry: Entry) {
		if (!confirm(`Delete ${entry.name}${entry.is_dir ? ' and everything in it' : ''}?`)) return;
		await api.delete(`/api/workspace?path=${encodeURIComponent(entry.path)}`);
		await load();
		sandboxAccess.load();
	}

	function iconFor(entry: Entry) {
		if (entry.is_dir) return Folder;
		if (/\.(png|jpe?g|gif|svg|webp)$/i.test(entry.name)) return Image;
		if (/\.(txt|md|csv|json|docx?|xlsx?|pptx?|pdf|odt|ods)$/i.test(entry.name)) return FileText;
		return FileIcon;
	}

</script>

<div class="page-shell">
	<div class="page-head">
		<div>
			<h2>{t('Workspace')}</h2>
			<p>{t('Files the assistant created or used in your private sandbox. Only you can see them.')}</p>
		</div>
		{#if info?.allowed}
			<div class="row">
				{#if info.terminal}<button class:active={showTerminal} onclick={() => (showTerminal = !showTerminal)}><SquareTerminal size={16} /> {t('Terminal')}</button>{/if}
				<button onclick={newFolder}><FolderPlus size={16} /> {t('New folder')}</button>
				<button class="primary" onclick={() => picker?.click()}><Upload size={16} /> {t('Upload')}</button>
				<input type="file" multiple hidden bind:this={picker} onchange={(e) => { const t = e.target as HTMLInputElement; if (t.files) upload(t.files); t.value = ''; }} />
			</div>
		{/if}
	</div>

	{#if info && !info.allowed}
		<div class="card empty">{t('The workspace is not enabled for your account. An administrator can enable the sandbox in the admin panel.')}</div>
	{:else if info && !info.installed}
		<div class="card empty">{t('The sandbox runtime is not installed on the server.')}</div>
	{:else if info}
		<div class="files card" class:dragging role="region" aria-label={t('Files')}
			ondragover={(e) => { e.preventDefault(); dragging = true; }} ondragleave={() => (dragging = false)}
			ondrop={(e) => { e.preventDefault(); dragging = false; if (e.dataTransfer?.files.length) upload(e.dataTransfer.files); }}>
			<div class="toolbar">
				<nav class="crumbs">
					<button class="ghost small" onclick={() => load('/')}><House size={15} /> {t('workspace')}</button>
					{#each crumbs as crumb, i (i)}
						<ChevronRight size={14} />
						<button class="ghost small" onclick={() => load('/' + crumbs.slice(0, i + 1).join('/'))}>{crumb}</button>
					{/each}
				</nav>
				<span class="grow"></span>
				<span class="small muted">{formatSize(info.used_bytes)} of {info.quota_mb} MB</span>
				<button class="icon" title={t('Refresh')} onclick={() => load()}><RefreshCw size={15} class={loading ? 'spin' : ''} /></button>
			</div>
			<div class="quota"><span style:width="{Math.min(100, (info.used_bytes / (info.quota_mb * 1048576)) * 100)}%"></span></div>
			{#if entries.length}
				<table>
					<thead><tr><th>{t('Name')}</th><th>{t('Size')}</th><th>{t('Modified')}</th><th></th></tr></thead>
					<tbody>
						{#each entries as entry (entry.path)}
							{@const Icon = iconFor(entry)}
							<tr>
								<td>
									{#if entry.is_dir}
										<button class="name" onclick={() => load(entry.path)}><Icon size={17} class="folder" /> {entry.name}</button>
									{:else}
										<button class="name" onclick={() => api.download(`/api/workspace/file?path=${encodeURIComponent(entry.path)}`, entry.name)}><Icon size={17} /> {entry.name}</button>
									{/if}
								</td>
								<td class="small muted">{entry.is_dir ? '—' : formatSize(entry.size)}</td>
								<td class="small muted">{new Date(entry.modified).toLocaleString()}</td>
								<td class="actions">
									{#if !entry.is_dir}<button class="icon" title={t('Download')} onclick={() => api.download(`/api/workspace/file?path=${encodeURIComponent(entry.path)}`, entry.name)}><Download size={15} /></button>{/if}
									<button class="icon" title={t('Delete')} onclick={() => remove(entry)}><Trash2 size={15} /></button>
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			{:else}
				<div class="empty-files">
					<Folder size={36} />
					<p>{t('This folder is empty.')}</p>
					<p class="small muted">{t('Drop files here, or ask the assistant to work with files. Results it creates appear here.')}</p>
				</div>
			{/if}
		</div>

		{#if showTerminal && info.terminal}
			<div class="terminal card"><Terminal onchange={() => load()} /></div>
		{/if}
	{/if}
</div>

<style>
	.page-head .row button.active { background: var(--surface-2); }
	.empty { color: var(--muted); }
	.files { padding: 0; overflow: hidden; position: relative; }
	.files.dragging { outline: 2px dashed var(--primary); outline-offset: -4px; }
	.toolbar { display: flex; align-items: center; gap: 0.4rem; padding: 0.5rem 0.75rem; border-bottom: 1px solid var(--border); }
	.crumbs { display: flex; align-items: center; gap: 0.1rem; color: var(--muted); flex-wrap: wrap; }
	.crumbs button { padding: 0.25rem 0.45rem; }
	.quota { height: 3px; background: var(--surface); }
	.quota span { display: block; height: 100%; background: var(--primary); }
	table td:first-child, table th:first-child { padding-left: 1rem; }
	.name { border: none; background: transparent !important; padding: 0; gap: 0.55rem; font-weight: 450; color: var(--text); }
	.name:hover { color: var(--primary); }
	.name :global(.folder) { color: var(--primary); }
	.actions { text-align: right; white-space: nowrap; }
	.empty-files { padding: 3rem 1rem; text-align: center; color: var(--muted); }
	.empty-files p { margin: 0.4rem 0 0; }
	.terminal { margin-top: 1rem; padding: 0; overflow: hidden; }
</style>
