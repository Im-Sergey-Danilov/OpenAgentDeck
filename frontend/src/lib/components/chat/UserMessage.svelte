<!-- A user's message bubble with author (team chats), attachments and copy action. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { Copy, Paperclip } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import type { FileInfo, Message } from '$lib/api/types';
	import { formatSize } from '$lib/utils/dates';

	let { message, author = '', files = [] }: { message: Message; author?: string; files?: FileInfo[] } = $props();
	const attached = $derived((message.attachments ?? []).map((id) => files.find((f) => f.id === id) ?? { id, filename: 'file', size: 0 }));
</script>

<div class="user-msg fade-in">
	{#if author}<span class="author">{author}</span>{/if}
	{#if attached.length}
		<div class="files">
			{#each attached as file (file.id)}
				<button class="file" onclick={() => api.download(`/api/files/${file.id}/content`, file.filename).catch(() => {})}>
					<Paperclip size={14} /><span>{file.filename}</span><span class="muted">{formatSize(file.size)}</span>
				</button>
			{/each}
		</div>
	{/if}
	{#if message.content}<div class="bubble">{message.content}</div>{/if}
	<div class="actions"><button class="icon" title={t('Copy')} onclick={() => navigator.clipboard.writeText(message.content)}><Copy size={14} /></button></div>
</div>

<style>
	.user-msg { display: flex; flex-direction: column; align-items: flex-end; gap: 0.3rem; }
	.author { font-size: 0.78rem; font-weight: 600; color: var(--muted); margin-right: 0.4rem; }
	.bubble { background: var(--surface); padding: 0.65rem 1.05rem; border-radius: 20px 20px 6px 20px; max-width: min(80%, 640px); white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; }
	.files { display: flex; flex-wrap: wrap; gap: 0.35rem; justify-content: flex-end; }
	.file { border-radius: 12px; font-size: 0.82rem; padding: 0.4rem 0.7rem; gap: 0.4rem; font-weight: 450; }
	.actions { opacity: 0; transition: opacity 0.15s; }
	.user-msg:hover .actions { opacity: 1; }
</style>
