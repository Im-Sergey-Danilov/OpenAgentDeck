<!-- Admin: read-only browser of a user's chats. -->
<script lang="ts">
	import { api } from '$lib/api/client';
	import type { Chat, Message, User } from '$lib/api/types';
	import { toasts } from '$lib/stores/toasts.svelte';
	import MessageList from '../chat/MessageList.svelte';

	let { user }: { user: User | null } = $props();
	let users = $state<User[]>([]);
	let selectedUser = $state<string>('');
	let userChats = $state<Chat[]>([]);
	let selectedChat = $state<Chat | null>(null);
	let messages = $state<Message[]>([]);

	$effect(() => {
		api.get<User[]>('/api/admin/users').then((u) => (users = u));
		if (user) selectedUser = user.id;
	});

	$effect(() => {
		if (!selectedUser) return;
		selectedChat = null;
		api.get<Chat[]>(`/api/admin/users/${selectedUser}/chats`).then((c) => (userChats = c)).catch((e) => toasts.push(e.message, 'error'));
	});

	async function open(chat: Chat) {
		selectedChat = chat;
		messages = await api.get<Message[]>(`/api/admin/chats/${chat.id}/messages`);
	}
</script>

<div class="stack">
	<label class="field" style="max-width: 360px">User
		<select bind:value={selectedUser}>
			<option value="">Select a user</option>
			{#each users as u (u.id)}<option value={u.id}>{u.name} ({u.email})</option>{/each}
		</select>
	</label>
	<div class="row split">
		<div class="list">
			{#each userChats as chat (chat.id)}
				<button class="ghost" class:active={selectedChat?.id === chat.id} onclick={() => open(chat)}>
					{chat.title}<br /><span class="small muted">{new Date(chat.updated_at).toLocaleString()}</span>
				</button>
			{:else}{#if selectedUser}<span class="muted small">No chats.</span>{/if}{/each}
		</div>
		<div class="grow viewer stack">
			{#if selectedChat}
				<MessageList {messages} />
			{/if}
		</div>
	</div>
</div>

<style>
	.split { align-items: flex-start; gap: 1rem; }
	.list { width: 260px; display: flex; flex-direction: column; max-height: 70vh; overflow: auto; }
	.list button { text-align: left; }
	.list button.active { background: var(--surface); }
	.viewer { max-height: 70vh; overflow: auto; min-width: 0; }
</style>
