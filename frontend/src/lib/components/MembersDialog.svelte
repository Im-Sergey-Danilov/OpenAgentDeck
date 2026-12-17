<!-- Team mode: invite colleagues into the chat or leave it; members share history, files and documents. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { api } from '$lib/api/client';
	import type { Chat, Member } from '$lib/api/types';
	import { session } from '$lib/stores/session.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import Dialog from './ui/Dialog.svelte';

	let { chat, members = $bindable(), onclose, onleft }: {
		chat: Chat;
		members: Member[];
		onclose: () => void;
		onleft: () => void;
	} = $props();

	let query = $state('');
	let results = $state<Member[]>([]);
	const isOwner = $derived(chat.owner_id === session.user?.id);

	$effect(() => {
		const q = query;
		const timer = setTimeout(async () => {
			results = (await api.get<Member[]>(`/api/directory?q=${encodeURIComponent(q)}`))
				.filter((u) => !members.some((m) => m.id === u.id));
		}, 200);
		return () => clearTimeout(timer);
	});

	async function invite(user: Member) {
		try {
			members = await api.post<Member[]>(`/api/chats/${chat.id}/members`, { user_ids: [user.id] });
			results = results.filter((r) => r.id !== user.id);
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function remove(member: Member) {
		await api.delete(`/api/chats/${chat.id}/members/${member.id}`);
		if (member.id === session.user?.id) onleft();
		else members = members.filter((m) => m.id !== member.id);
	}
</script>

<Dialog title={t('Team chat')} {onclose}>
	<div class="stack">
		<p class="small muted" style="margin:0">{t('Members see the whole conversation, all attachments and documents, and can write to the assistant. Each person\'s own integrations and keys stay private.')}</p>
		<div class="stack list">
			{#each members as member (member.id)}
				<div class="row member">
					<span class="avatar">{member.name.slice(0, 1).toUpperCase()}</span>
					<span class="grow">{member.name} <span class="small muted">{member.email}</span></span>
					{#if member.id === chat.owner_id}<span class="badge">{t('owner')}</span>
					{:else if isOwner || member.id === session.user?.id}
						<button class="small danger" onclick={() => remove(member)}>{member.id === session.user?.id ? 'Leave' : 'Remove'}</button>
					{/if}
				</div>
			{/each}
		</div>
		{#if isOwner}
			<input placeholder={t('Invite by name or email')} bind:value={query} />
			<div class="stack list">
				{#each results as user (user.id)}
					<div class="row member"><span class="avatar">{user.name.slice(0, 1).toUpperCase()}</span>
						<span class="grow">{user.name} <span class="small muted">{user.email}</span></span><button class="small" onclick={() => invite(user)}>{t('Invite')}</button></div>
				{/each}
			</div>
		{/if}
	</div>
</Dialog>

<style>
	.list { gap: 0.4rem; }
	.avatar { width: 28px; height: 28px; border-radius: 50%; background: var(--surface-2); display: grid; place-items: center; font-size: 0.8rem; font-weight: 600; }
</style>
