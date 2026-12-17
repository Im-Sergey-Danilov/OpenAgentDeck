<!-- Admin: token usage per user. -->
<script lang="ts">
	import { api } from '$lib/api/client';

	interface Row { user_id: string; email: string; name: string; role: string; prompt_tokens: number; completion_tokens: number; calls: number; }
	let days = $state(30);
	let rows = $state<Row[]>([]);

	$effect(() => {
		api.get<Row[]>(`/api/admin/usage?days=${days}`).then((r) => (rows = r));
	});
</script>

<div class="stack">
	<label class="field" style="max-width: 200px">Period
		<select bind:value={days}><option value={1}>Today</option><option value={7}>7 days</option><option value={30}>30 days</option><option value={365}>Year</option></select>
	</label>
	<table>
		<thead><tr><th>User</th><th>Role</th><th>Calls</th><th>Prompt</th><th>Completion</th><th>Total</th></tr></thead>
		<tbody>
			{#each rows as row (row.user_id)}
				<tr>
					<td>{row.name} <span class="small muted">{row.email}</span></td><td><span class="badge">{row.role}</span></td>
					<td>{row.calls}</td><td>{row.prompt_tokens.toLocaleString()}</td><td>{row.completion_tokens.toLocaleString()}</td>
					<td><strong>{(row.prompt_tokens + row.completion_tokens).toLocaleString()}</strong></td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
