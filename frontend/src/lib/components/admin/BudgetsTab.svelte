<!-- Admin: per-role budgets and rate limits enforced by LiteLLM, user spend and reset. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import type { User } from '$lib/api/types';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface Limits { max_budget: number | null; budget_duration: string; tpm_limit: number | null; rpm_limit: number | null; }
	interface Budgets { enabled: boolean; provider_id: string; roles: Record<string, Limits>; }
	interface Provider { id: string; name: string; kind: string; }
	interface Spend { spend: number | null; max_budget?: number | null; budget_reset_at?: string | null; }

	let budgets = $state<Budgets | null>(null);
	let providers = $state<Provider[]>([]);
	let users = $state<User[]>([]);
	let spend = $state<Record<string, Spend | string>>({});

	onMount(async () => {
		const [all, p, u] = await Promise.all([
			api.get<Record<string, Budgets>>('/api/admin/settings'),
			api.get<Provider[]>('/api/admin/providers'),
			api.get<User[]>('/api/admin/users')
		]);
		budgets = all.budgets;
		providers = p;
		users = u.filter((x) => x.role !== 'pending');
	});

	async function save(sync: boolean) {
		if (!budgets) return;
		try {
			budgets = await api.put<Budgets>('/api/admin/settings/budgets', $state.snapshot(budgets));
			if (sync) {
				const result = await api.post<{ roles: string[]; users: number }>('/api/admin/budgets/sync');
				toasts.push(`Pushed ${result.roles.length} role budgets and ${result.users} users to LiteLLM`, 'success');
			} else toasts.push('Saved', 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function loadSpend(user: User) {
		try {
			spend[user.id] = await api.get<Spend>(`/api/admin/budgets/users/${user.id}`);
		} catch (e) {
			spend[user.id] = (e as Error).message;
		}
	}

	async function reset(user: User) {
		if (!confirm(`Reset LiteLLM spend of ${user.email}?`)) return;
		try {
			await api.post(`/api/admin/budgets/users/${user.id}/reset`);
			toasts.push('Spend reset', 'success');
			await loadSpend(user);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	const fmt = (s: Spend | string | undefined) =>
		s === undefined ? '' : typeof s === 'string' ? s : `$${(s.spend ?? 0).toFixed(4)}${s.max_budget ? ` / $${s.max_budget}` : ''}`;
</script>

{#if budgets}
	<div class="stack">
		<p class="small muted">Budgets are enforced by LiteLLM per user (the chat sends each user's id). Changing a user's role moves them to that role's budget automatically.</p>
		<label class="check"><input type="checkbox" bind:checked={budgets.enabled} /> Enforce budgets through LiteLLM</label>
		<label class="field" style="max-width: 360px">LiteLLM connection (its API key must be the master key)
			<select bind:value={budgets.provider_id}>
				<option value="">Select…</option>
				{#each providers as p (p.id)}<option value={p.id}>{p.name} ({p.kind})</option>{/each}
			</select>
		</label>
		<table>
			<thead><tr><th>Role</th><th>Max budget ($)</th><th>Period</th><th>Tokens / min</th><th>Requests / min</th></tr></thead>
			<tbody>
				{#each Object.entries(budgets.roles) as [role, limits] (role)}
					<tr>
						<td><span class="badge">{role}</span></td>
						<td><input type="number" step="0.01" bind:value={limits.max_budget} placeholder="unlimited" /></td>
						<td><select bind:value={limits.budget_duration}>{#each ['1d', '7d', '30d', '90d'] as d (d)}<option>{d}</option>{/each}</select></td>
						<td><input type="number" bind:value={limits.tpm_limit} placeholder="unlimited" /></td>
						<td><input type="number" bind:value={limits.rpm_limit} placeholder="unlimited" /></td>
					</tr>
				{/each}
			</tbody>
		</table>
		<div class="row"><button onclick={() => save(false)}>Save</button><button class="primary" onclick={() => save(true)} disabled={!budgets.enabled}>Save and push to LiteLLM</button></div>
		<h4>User spend</h4>
		<table>
			<thead><tr><th>User</th><th>Role</th><th>Spend</th><th></th></tr></thead>
			<tbody>
				{#each users as user (user.id)}
					<tr>
						<td>{user.name} <span class="small muted">{user.email}</span></td><td><span class="badge">{user.role}</span></td>
						<td class="small">{fmt(spend[user.id])}</td>
						<td class="row"><button class="small" onclick={() => loadSpend(user)}>Check</button><button class="small danger" onclick={() => reset(user)}>Reset</button></td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}
