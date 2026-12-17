<!-- Admin: users, roles and deletion; the superadmin can also create users and set passwords. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { Dices, UserPlus } from '@lucide/svelte';
	import Dialog from '../ui/Dialog.svelte';
	import { api } from '$lib/api/client';
	import type { User } from '$lib/api/types';
	import { session } from '$lib/stores/session.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';

	let { onviewchats }: { onviewchats: (user: User) => void } = $props();
	let users = $state<User[]>([]);
	const roles = ['pending', 'user', 'power_user', 'admin'];

	const blank = () => ({ email: '', name: '', password: '', role: 'user' });
	let creating = $state<ReturnType<typeof blank> | null>(null);
	let passwordFor = $state<User | null>(null);
	let newPassword = $state('');
	let busy = $state(false);

	function generate() {
		const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789';
		return Array.from(crypto.getRandomValues(new Uint32Array(14)), (n) => chars[n % chars.length]).join('');
	}

	async function create() {
		if (!creating) return;
		busy = true;
		try {
			const user = await api.post<User>('/api/admin/users', { ...creating, email: creating.email.trim() });
			navigator.clipboard?.writeText(`${user.email}\n${creating.password}`).catch(() => {});
			toasts.push(`${user.email} created. Email and password copied to the clipboard.`, 'success');
			creating = null;
			await load();
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			busy = false;
		}
	}

	async function setPassword() {
		if (!passwordFor) return;
		busy = true;
		try {
			await api.patch(`/api/admin/users/${passwordFor.id}`, { password: newPassword });
			navigator.clipboard?.writeText(newPassword).catch(() => {});
			toasts.push(`New password set for ${passwordFor.email} and copied to the clipboard`, 'success');
			passwordFor = null;
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			busy = false;
		}
	}

	async function load() {
		users = await api.get<User[]>('/api/admin/users');
	}
	onMount(load);

	async function setRole(user: User, role: string) {
		try {
			await api.patch(`/api/admin/users/${user.id}`, { role });
			toasts.push(`${user.email} is now ${role}`, 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
		await load();
	}

	async function remove(user: User) {
		if (!confirm(`Delete ${user.email} and all their data?`)) return;
		try {
			await api.delete(`/api/admin/users/${user.id}`);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
		await load();
	}
</script>

{#if session.user?.is_superadmin}
	<div class="row toolbar"><button class="primary" onclick={() => (creating = { ...blank(), password: generate() })}><UserPlus size={15} /> Create user</button></div>
{/if}

<table>
	<thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Last seen</th><th></th></tr></thead>
	<tbody>
		{#each users as user (user.id)}
			<tr>
				<td>{user.name}</td>
				<td>{user.email}</td>
				<td>
					{#if user.is_superadmin}
						<span class="badge">superadmin</span>
					{:else}
						<select value={user.role} onchange={(e) => setRole(user, (e.target as HTMLSelectElement).value)}
							disabled={user.role === 'admin' && !session.user?.is_superadmin}>
							{#each roles as role (role)}
								<option value={role} disabled={role === 'admin' && !session.user?.is_superadmin}>{role}</option>
							{/each}
						</select>
					{/if}
				</td>
				<td class="small muted">{user.last_seen_at ? new Date(user.last_seen_at).toLocaleString() : '—'}</td>
				<td class="row">
					<button class="small" onclick={() => onviewchats(user)}>Chats</button>
					{#if session.user?.is_superadmin && (!user.is_superadmin || user.id === session.user.id)}
						<button class="small" onclick={() => { passwordFor = user; newPassword = generate(); }}>Set password</button>
					{/if}
					{#if !user.is_superadmin}<button class="small danger" onclick={() => remove(user)}>Delete</button>{/if}
				</td>
			</tr>
		{/each}
	</tbody>
</table>

{#if creating}
	<Dialog title="Create user" onclose={() => (creating = null)} width="440px">
		<form class="stack" onsubmit={(e) => { e.preventDefault(); create(); }}>
			<label class="field">Email<input type="email" required bind:value={creating.email} autocomplete="off" /></label>
			<label class="field">Name<input bind:value={creating.name} placeholder="Optional" /></label>
			<label class="field">Password
				<div class="row">
					<input class="grow mono" required minlength="8" bind:value={creating.password} autocomplete="new-password" />
					<button type="button" class="icon" title="Generate a new password" onclick={() => creating && (creating.password = generate())}><Dices size={16} /></button>
				</div>
			</label>
			<label class="field">Role
				<select bind:value={creating.role}>{#each roles as role (role)}<option value={role}>{role}</option>{/each}</select>
			</label>
			<p class="small muted">The user can sign in right away and change the password in Settings → Account.</p>
			<div class="row end">
				<button type="button" onclick={() => (creating = null)}>Cancel</button>
				<button class="primary" type="submit" disabled={busy || creating.password.length < 8}>Create</button>
			</div>
		</form>
	</Dialog>
{/if}

{#if passwordFor}
	<Dialog title="Set password for {passwordFor.name}" onclose={() => (passwordFor = null)} width="440px">
		<form class="stack" onsubmit={(e) => { e.preventDefault(); setPassword(); }}>
			<div class="row">
				<input class="grow mono" required minlength="8" bind:value={newPassword} autocomplete="new-password" />
				<button type="button" class="icon" title="Generate a new password" onclick={() => (newPassword = generate())}><Dices size={16} /></button>
			</div>
			<p class="small muted">The old password stops working immediately.</p>
			<div class="row end">
				<button type="button" onclick={() => (passwordFor = null)}>Cancel</button>
				<button class="primary" type="submit" disabled={busy || newPassword.length < 8}>Set password</button>
			</div>
		</form>
	</Dialog>
{/if}

<style>
	.toolbar { justify-content: flex-end; margin-bottom: 0.75rem; }
	.grow { flex: 1; min-width: 0; }
	.end { justify-content: flex-end; }
	.mono { font-family: var(--font-mono, monospace); }
</style>
