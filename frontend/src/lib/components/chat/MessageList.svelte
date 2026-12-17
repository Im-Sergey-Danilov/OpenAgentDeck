<!-- Groups messages into user and assistant turns and renders them; used by chats and the admin viewer. -->
<script lang="ts">
	import type { ApprovalRequest, DocumentInfo, FileInfo, Member, Message } from '$lib/api/types';
	import AssistantTurn from './AssistantTurn.svelte';
	import UserMessage from './UserMessage.svelte';

	let {
		messages, members = [], files = [], documents = [], live = false, status = null, statusSince = 0,
		startedCalls = {}, approvals = [], canRegenerate = false, onregenerate = () => {}, onopendocument = () => {}
	}: {
		messages: Message[];
		members?: Member[];
		files?: FileInfo[];
		documents?: DocumentInfo[];
		live?: boolean;
		status?: string | null;
		statusSince?: number;
		startedCalls?: Record<string, string>;
		approvals?: ApprovalRequest[];
		canRegenerate?: boolean;
		onregenerate?: () => void;
		onopendocument?: (id: string) => void;
	} = $props();

	type Turn = { kind: 'user'; message: Message } | { kind: 'assistant'; key: string; messages: Message[] };

	const turns = $derived.by(() => {
		const result: Turn[] = [];
		for (const message of messages) {
			if (message.role === 'system') continue;
			if (message.role === 'user') result.push({ kind: 'user', message });
			else {
				const last = result.at(-1);
				if (last?.kind === 'assistant') last.messages.push(message);
				else result.push({ kind: 'assistant', key: message.id, messages: [message] });
			}
		}
		return result;
	});
	const team = $derived(members.length > 1);
</script>

{#each turns as turn, i (turn.kind === 'user' ? turn.message.id : turn.key)}
	{#if turn.kind === 'user'}
		<UserMessage message={turn.message} {files} author={team ? (members.find((m) => m.id === turn.message.author_id)?.name ?? '') : ''} />
	{:else}
		<AssistantTurn messages={turn.messages} live={live && i === turns.length - 1} {status} {statusSince} {startedCalls}
			{approvals} {documents} canRegenerate={canRegenerate && i === turns.length - 1} {onregenerate} {onopendocument} />
	{/if}
{/each}
