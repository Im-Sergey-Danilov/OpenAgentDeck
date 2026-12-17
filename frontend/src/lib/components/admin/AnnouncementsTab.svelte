<!-- Admin: announcements shown to every user immediately. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import type { Announcement } from '$lib/api/types';

	type Draft = Omit<Announcement, 'id' | 'created_at'> & { id?: string };
	let items = $state<Announcement[]>([]);
	let editing = $state<Draft | null>(null);

	async function load() {
		items = await api.get<Announcement[]>('/api/admin/announcements');
	}
	onMount(load);

	async function save() {
		if (!editing) return;
		const body = { ...editing, expires_at: editing.expires_at || null };
		if (editing.id) await api.put(`/api/admin/announcements/${editing.id}`, body);
		else await api.post('/api/admin/announcements', body);
		editing = null;
		await load();
	}

	async function remove(item: Announcement) {
		await api.delete(`/api/admin/announcements/${item.id}`);
		await load();
	}
</script>

<div class="stack">
	<div><button class="primary" onclick={() => (editing = { title: '', body: '', level: 'info', active: true, expires_at: null })}>＋ Announcement</button></div>
	{#if editing}
		<div class="card stack">
			<label class="field">Title<input bind:value={editing.title} /></label>
			<label class="field">Message (markdown)<textarea rows="4" bind:value={editing.body}></textarea></label>
			<div class="row">
				<label class="field">Level
					<select bind:value={editing.level}>{#each ['info', 'success', 'warning', 'error'] as l (l)}<option>{l}</option>{/each}</select>
				</label>
				<label class="field">Expires<input type="datetime-local" bind:value={editing.expires_at} /></label>
			</div>
			<label class="check"><input type="checkbox" bind:checked={editing.active} /> Active</label>
			<div class="row"><button class="primary" onclick={save}>Publish</button><button onclick={() => (editing = null)}>Cancel</button></div>
		</div>
	{/if}
	<table>
		<thead><tr><th>Title</th><th>Level</th><th>Status</th><th>Created</th><th></th></tr></thead>
		<tbody>
			{#each items as item (item.id)}
				<tr>
					<td>{item.title}</td><td><span class="badge">{item.level}</span></td><td>{item.active ? 'active' : 'hidden'}</td>
					<td class="small">{new Date(item.created_at).toLocaleString()}</td>
					<td class="row">
						<button class="small" onclick={() => (editing = { ...$state.snapshot(item), expires_at: item.expires_at?.slice(0, 16) ?? null })}>Edit</button>
						<button class="small danger" onclick={() => remove(item)}>Delete</button>
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
