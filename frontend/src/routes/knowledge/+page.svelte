<!-- Knowledge bases: collections of documents the assistant searches, with upload, indexing status and test search. -->
<script lang="ts">
	import { onDestroy, onMount } from 'svelte';
	import { BookOpen, FileText, Globe, Lock, Plus, RefreshCw, Search, Trash2, Upload, UsersRound } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { t } from '$lib/i18n/i18n.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface Base { id: string; name: string; description: string; visibility: string; group_ids: string[]; files: number; mine: boolean; can_edit: boolean; }
	interface KFile { id: string; filename: string; status: string; error: string; chunks: number; created_at: string; }
	interface Hit { base: string; file: string; part: number; text: string; }

	let info = $state<{ enabled: boolean; can_create: boolean; semantic: boolean; bases: Base[] } | null>(null);
	let groups = $state<{ id: string; name: string }[]>([]);
	let selectedId = $state<string | null>(null);
	let files = $state<KFile[]>([]);
	let draft = $state<Base | null>(null);
	let query = $state('');
	let hits = $state<Hit[] | null>(null);
	let uploading = $state(0);
	let dragging = $state(false);
	let input = $state<HTMLInputElement>();
	let poll: ReturnType<typeof setInterval> | null = null;

	const selected = $derived(info?.bases.find((b) => b.id === selectedId) ?? null);
	const canShare = $derived(session.user?.role === 'admin' || session.user?.role === 'power_user' || !!session.user?.is_superadmin);

	async function load() {
		info = await api.get('/api/knowledge');
		if (!selectedId && info?.bases.length) select(info.bases[0]);
	}

	async function loadFiles() {
		if (!selectedId) return;
		files = await api.get<KFile[]>(`/api/knowledge/${selectedId}/files`);
		const busy = files.some((f) => f.status === 'indexing');
		if (busy && !poll) poll = setInterval(loadFiles, 1500);
		if (!busy && poll) {
			clearInterval(poll);
			poll = null;
			load();
		}
	}

	function select(base: Base) {
		selectedId = base.id;
		draft = { ...base, group_ids: [...base.group_ids] };
		hits = null;
		query = '';
		loadFiles();
	}

	onMount(async () => {
		await load();
		groups = await api.get<{ id: string; name: string }[]>('/api/knowledge/groups').catch(() => []);
	});
	onDestroy(() => poll && clearInterval(poll));

	async function run<T>(action: () => Promise<T>): Promise<T | undefined> {
		try {
			return await action();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function create() {
		const base = await run(() => api.post<Base>('/api/knowledge', { name: t('New knowledge base'), description: '' }));
		if (!base) return;
		await load();
		select({ ...base, files: 0 });
	}

	async function save() {
		if (!draft) return;
		const { name, description, visibility, group_ids } = draft;
		if (await run(() => api.patch(`/api/knowledge/${draft!.id}`, { name, description, visibility, group_ids }))) {
			toasts.push(t('Saved'), 'success');
			await load();
		}
	}

	async function remove() {
		if (!selected || !confirm(t('Delete “{name}” and all its files?', { name: selected.name }))) return;
		await run(() => api.delete(`/api/knowledge/${selected!.id}`));
		selectedId = null;
		draft = null;
		files = [];
		await load();
	}

	async function upload(list: FileList | File[]) {
		if (!selectedId) return;
		for (const file of Array.from(list)) {
			uploading++;
			const form = new FormData();
			form.append('file', file);
			await run(() => api.upload(`/api/knowledge/${selectedId}/files`, form));
			uploading--;
			await loadFiles();
		}
	}

	async function removeFile(file: KFile) {
		await run(() => api.delete(`/api/knowledge/${selectedId}/files/${file.id}`));
		await loadFiles();
		await load();
	}

	async function reindex() {
		await run(() => api.post(`/api/knowledge/${selectedId}/reindex`));
		await loadFiles();
	}

	async function search() {
		if (!query.trim()) return;
		hits = (await run(() => api.get<Hit[]>(`/api/knowledge/${selectedId}/search?q=${encodeURIComponent(query)}`))) ?? [];
	}

	function onDrop(e: DragEvent) {
		e.preventDefault();
		dragging = false;
		if (e.dataTransfer?.files.length) upload(e.dataTransfer.files);
	}
</script>

<div class="page-shell">
	<div class="page-head">
		<div>
			<h2>{t('Knowledge')}</h2>
			<p>{t('Document collections the assistant searches when it answers. Upload manuals, policies, product sheets…')}</p>
		</div>
		{#if info?.can_create}<button class="primary" onclick={create}><Plus size={16} /> {t('New knowledge base')}</button>{/if}
	</div>

	{#if info && !info.enabled}
		<p class="muted">{t('Knowledge bases are disabled by your administrator.')}</p>
	{:else if info}
		<div class="layout">
			<nav class="bases">
				{#each info.bases as base (base.id)}
					<button class="base" class:active={base.id === selectedId} onclick={() => select(base)}>
						<BookOpen size={16} />
						<span class="grow">
							<span class="name">{base.name}</span>
							<span class="small muted">{t('{n} files', { n: base.files })}</span>
						</span>
						{#if base.visibility === 'public'}<Globe size={14} />{:else if base.visibility === 'groups'}<UsersRound size={14} />{:else}<Lock size={14} />{/if}
					</button>
				{:else}
					<p class="small muted">{t('No knowledge bases yet.')}</p>
				{/each}
			</nav>

			{#if selected && draft}
				<section class="grow stack">
					{#if selected.can_edit}
						<div class="card stack">
							<label class="field">{t('Name')}<input bind:value={draft.name} /></label>
							<label class="field">{t('What is in it (helps the assistant decide when to search)')}
								<textarea rows="2" bind:value={draft.description} placeholder={t('e.g. HR policies, travel rules and holiday calendar')}></textarea>
							</label>
							<label class="field">{t('Who can use it')}
								<select bind:value={draft.visibility} disabled={!canShare}>
									<option value="private">{t('Only me')}</option>
									<option value="groups">{t('Selected groups')}</option>
									<option value="public">{t('Everyone')}</option>
								</select>
							</label>
							{#if draft.visibility === 'groups'}
								<div class="row wrap">
									{#each groups as group (group.id)}
										<label class="check"><input type="checkbox" checked={draft.group_ids.includes(group.id)}
											onchange={(e) => { const on = (e.target as HTMLInputElement).checked; draft!.group_ids = on ? [...draft!.group_ids, group.id] : draft!.group_ids.filter((g) => g !== group.id); }} /> {group.name}</label>
									{:else}<span class="small muted">{t('You are not in any group.')}</span>{/each}
								</div>
							{/if}
							<div class="row">
								<button class="primary" onclick={save}>{t('Save')}</button>
								<span class="grow"></span>
								<button class="danger" onclick={remove}><Trash2 size={15} /> {t('Delete')}</button>
							</div>
						</div>

						<div class="drop" class:dragging role="button" tabindex="0"
							ondragover={(e) => { e.preventDefault(); dragging = true; }} ondragleave={() => (dragging = false)} ondrop={onDrop}
							onclick={() => input?.click()} onkeydown={(e) => e.key === 'Enter' && input?.click()}>
							<Upload size={20} />
							<span>{uploading ? t('Uploading {n} file(s)…', { n: uploading }) : t('Drop files here or click to upload (PDF, Word, Excel, PowerPoint, text…)')}</span>
							<input type="file" multiple hidden bind:this={input} onchange={(e) => { const el = e.target as HTMLInputElement; if (el.files) upload(el.files); el.value = ''; }} />
						</div>
					{:else}
						<div class="card"><strong>{selected.name}</strong><p class="small muted">{selected.description}</p></div>
					{/if}

					<div class="row between">
						<span class="small muted">{info.semantic ? t('Search by meaning (embeddings) is on.') : t('Search by words. An admin can set an embedding model for search by meaning.')}</span>
						{#if selected.can_edit && files.length}<button class="small" onclick={reindex}><RefreshCw size={14} /> {t('Re-index')}</button>{/if}
					</div>
					<ul class="files">
						{#each files as file (file.id)}
							<li>
								<FileText size={16} />
								<span class="grow">{file.filename}</span>
								{#if file.status === 'ready'}<span class="badge ok">{t('{n} passages', { n: file.chunks })}</span>
								{:else if file.status === 'error'}<span class="badge warn" title={file.error}>{t('Failed')}</span>
								{:else}<span class="badge accent">{t('Indexing…')}</span>{/if}
								{#if selected.can_edit}<button class="icon" title={t('Remove')} onclick={() => removeFile(file)}><Trash2 size={14} /></button>{/if}
							</li>
						{:else}
							<li class="muted small">{t('No files yet.')}</li>
						{/each}
					</ul>

					<div class="row">
						<input class="grow" placeholder={t('Try a question to see what the assistant would find')} bind:value={query} onkeydown={(e) => e.key === 'Enter' && search()} />
						<button onclick={search}><Search size={15} /> {t('Search')}</button>
					</div>
					{#if hits}
						{#each hits as hit, i (i)}
							<div class="hit card"><div class="small muted">{hit.file} · {t('part {n}', { n: hit.part })}</div><div class="text">{hit.text}</div></div>
						{:else}<p class="small muted">{t('Nothing found.')}</p>{/each}
					{/if}
				</section>
			{/if}
		</div>
	{/if}
</div>

<style>
	.layout { display: flex; gap: 2rem; align-items: flex-start; }
	.bases { width: 240px; flex-shrink: 0; display: flex; flex-direction: column; gap: 0.25rem; }
	.base { display: flex; align-items: center; gap: 0.6rem; text-align: left; border: none; background: none; padding: 0.55rem 0.65rem; border-radius: 10px; color: var(--text); }
	.base:hover, .base.active { background: var(--surface-2); }
	.base .grow { display: flex; flex-direction: column; min-width: 0; }
	.name { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.grow { flex: 1; min-width: 0; }
	.between { justify-content: space-between; }
	.wrap { flex-wrap: wrap; }
	.check { display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.9rem; }
	.drop { display: flex; align-items: center; justify-content: center; gap: 0.6rem; padding: 1.3rem; border: 1.5px dashed var(--border); border-radius: 14px; color: var(--muted); cursor: pointer; }
	.drop.dragging, .drop:hover { border-color: var(--primary); color: var(--primary); }
	.files { list-style: none; margin: 0; padding: 0; border: 1px solid var(--border); border-radius: 12px; }
	.files li { display: flex; align-items: center; gap: 0.6rem; padding: 0.55rem 0.8rem; border-top: 1px solid var(--border); }
	.files li:first-child { border-top: none; }
	.hit .text { white-space: pre-wrap; font-size: 0.88rem; max-height: 9rem; overflow: auto; margin-top: 0.3rem; }
	@media (max-width: 760px) { .layout { flex-direction: column; } .bases { width: 100%; } }
</style>
