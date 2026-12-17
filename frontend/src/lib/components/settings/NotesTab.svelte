<!-- The user's notes: what the assistant remembers about them, with automatic learning, add, edit and delete. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { onDestroy, onMount } from 'svelte';
	import { Bot, Pencil, Sparkles, Trash2, UserRound } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { live } from '$lib/stores/live.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import Switch from '../ui/Switch.svelte';

	interface Note { id: string; content: string; origin: string; chat_id: string | null; chat_title: string | null; created_at: string; }
	interface Notes { enabled: boolean; auto_available: boolean; auto: boolean; max_notes: number; notes: Note[]; }

	let data = $state<Notes | null>(null);
	let draft = $state('');
	let editing = $state<string | null>(null);
	let editText = $state('');
	let filter = $state('');

	const shown = $derived((data?.notes ?? []).filter((n) => n.content.toLowerCase().includes(filter.toLowerCase())));
	const ORIGIN: Record<string, string> = { user: 'Written by you', agent: 'Saved by the assistant', auto: 'Picked up from a chat' };

	async function load() {
		data = await api.get<Notes>('/api/me/notes');
	}

	const onLive = (event: { type: string }) => { if (event.type === 'notes_added') load(); };
	onMount(() => { load(); live.listeners.add(onLive); });
	onDestroy(() => live.listeners.delete(onLive));

	async function run(action: () => Promise<unknown>) {
		try {
			await action();
			await load();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	const add = () => run(async () => {
		if (!draft.trim()) return;
		await api.post('/api/me/notes', { content: draft.trim() });
		draft = '';
	});
	const save = (id: string) => run(async () => {
		await api.patch(`/api/me/notes/${id}`, { content: editText.trim() });
		editing = null;
	});
	const remove = (id: string) => run(() => api.delete(`/api/me/notes/${id}`));
	const clear = () => run(async () => {
		if (confirm(t('Delete all notes? The assistant will forget everything it noted about you.'))) await api.delete('/api/me/notes');
	});
	const setAuto = (auto: boolean) => run(() => api.put('/api/me/notes/preferences', { auto }));

	function startEdit(note: Note) {
		editing = note.id;
		editText = note.content;
	}
</script>

{#if data}
	<div class="stack">
		{#if !data.enabled}<p class="muted">{t('Notes are disabled by your administrator.')}</p>{/if}
		<p class="small muted">{t('The assistant reads these notes at the start of every chat, so it knows your role, projects and preferences without being told again. Team chats never use them. Only you can see them.')}</p>

		{#if data.auto_available}
			<div class="card toggle">
				<div>
					<strong>{t('Learn from my chats')}</strong>
					<div class="small muted">{t('After each answer, important facts are noted automatically. Use “Remember this” under an answer to save it on purpose.')}</div>
				</div>
				<Switch checked={data.auto} label={t('Learn from my chats')} onchange={setAuto} />
			</div>
		{/if}

		<div class="row">
			<input class="grow" placeholder={t('Add a note, e.g. “I lead the payments team; answer briefly”')} bind:value={draft}
				onkeydown={(e) => e.key === 'Enter' && add()} maxlength="500" />
			<button class="primary" onclick={add} disabled={!draft.trim()}>{t('Add')}</button>
		</div>

		<div class="row between">
			<span class="small muted">{data.notes.length} of {data.max_notes} notes</span>
			<div class="row">
				{#if data.notes.length > 5}<input placeholder={t('Filter')} bind:value={filter} />{/if}
				{#if data.notes.length}<button class="danger" onclick={clear}>{t('Delete all')}</button>{/if}
			</div>
		</div>

		<ul class="notes">
			{#each shown as note (note.id)}
				<li>
					<span class="origin" title={t(ORIGIN[note.origin] ?? note.origin)}>
						{#if note.origin === 'user'}<UserRound size={14} />{:else if note.origin === 'agent'}<Bot size={14} />{:else}<Sparkles size={14} />{/if}
					</span>
					<div class="grow">
						{#if editing === note.id}
							<input class="edit" bind:value={editText} maxlength="500"
								onkeydown={(e) => { if (e.key === 'Enter') save(note.id); if (e.key === 'Escape') editing = null; }} />
						{:else}
							<div>{note.content}</div>
							<div class="small muted">
								{new Date(note.created_at).toLocaleDateString()}
								{#if note.chat_id}· <a href="/c/{note.chat_id}">{note.chat_title ?? 'chat'}</a>{/if}
							</div>
						{/if}
					</div>
					{#if editing === note.id}
						<button onclick={() => save(note.id)}>{t('Save')}</button>
						<button onclick={() => (editing = null)}>{t('Cancel')}</button>
					{:else}
						<button class="icon" title={t('Edit')} onclick={() => startEdit(note)}><Pencil size={14} /></button>
						<button class="icon" title={t('Delete')} onclick={() => remove(note.id)}><Trash2 size={14} /></button>
					{/if}
				</li>
			{:else}
				<li class="empty muted small">{t('No notes yet. Tell the assistant something about yourself, or add a note here.')}</li>
			{/each}
		</ul>
	</div>
{/if}

<style>
	.toggle { display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
	.between { justify-content: space-between; }
	.grow { flex: 1; min-width: 0; }
	.notes { list-style: none; margin: 0; padding: 0; border: 1px solid var(--border); border-radius: var(--radius, 10px); }
	.notes li { display: flex; align-items: flex-start; gap: 0.65rem; padding: 0.65rem 0.8rem; border-top: 1px solid var(--border); }
	.notes li:first-child { border-top: none; }
	.notes li .icon { opacity: 0; transition: opacity 0.15s; }
	.notes li:hover .icon, .notes li .icon:focus-visible { opacity: 1; }
	.origin { color: var(--muted); margin-top: 0.15rem; }
	.edit { width: 100%; }
	.empty { justify-content: center; padding: 1.5rem; }
</style>
