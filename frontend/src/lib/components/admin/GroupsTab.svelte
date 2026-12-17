<!-- Admin: groups and their members. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import type { User } from '$lib/api/types';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface Group { id?: string; name: string; description: string; member_ids: string[]; }

	let groups = $state<Group[]>([]);
	let users = $state<User[]>([]);
	let editing = $state<Group | null>(null);

	async function load() {
		[groups, users] = await Promise.all([api.get<Group[]>('/api/admin/groups'), api.get<User[]>('/api/admin/users')]);
	}
	onMount(load);

	async function save() {
		if (!editing) return;
		try {
			if (editing.id) await api.put(`/api/admin/groups/${editing.id}`, editing);
			else await api.post('/api/admin/groups', editing);
			editing = null;
			await load();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function remove(group: Group) {
		if (!confirm(`Delete group ${group.name}?`)) return;
		await api.delete(`/api/admin/groups/${group.id}`);
		await load();
	}

	function toggle(userId: string) {
		if (!editing) return;
		editing.member_ids = editing.member_ids.includes(userId)
			? editing.member_ids.filter((id) => id !== userId)
			: [...editing.member_ids, userId];
	}
</script>

<div class="stack">
	<div><button class="primary" onclick={() => (editing = { name: '', description: '', member_ids: [] })}>＋ Group</button></div>
	{#if editing}
		<div class="card stack">
			<label class="field">Name<input bind:value={editing.name} /></label>
			<label class="field">Description<input bind:value={editing.description} /></label>
			<div class="field small muted">Members</div>
			<div class="members">
				{#each users as user (user.id)}
					<label class="check small"><input type="checkbox" checked={editing.member_ids.includes(user.id)} onchange={() => toggle(user.id)} /> {user.name} <span class="muted">{user.email}</span></label>
				{/each}
			</div>
			<div class="row"><button class="primary" onclick={save}>Save</button><button onclick={() => (editing = null)}>Cancel</button></div>
		</div>
	{/if}
	<table>
		<thead><tr><th>Name</th><th>Description</th><th>Members</th><th></th></tr></thead>
		<tbody>
			{#each groups as group (group.id)}
				<tr>
					<td>{group.name}</td><td>{group.description}</td><td>{group.member_ids.length}</td>
					<td class="row"><button class="small" onclick={() => (editing = structuredClone($state.snapshot(group)))}>Edit</button><button class="small danger" onclick={() => remove(group)}>Delete</button></td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>

<style>
	.members { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 0.3rem; max-height: 240px; overflow: auto; }
</style>
