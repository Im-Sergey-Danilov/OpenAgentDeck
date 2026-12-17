<!-- One assistant turn: avatar and name, then thinking, activity steps, answers and documents in order,
     with a live status while the run works, and actions when it is finished. -->
<script lang="ts">
	import { i18n, t } from '$lib/i18n/i18n.svelte';
	import { BookmarkPlus, Check, Copy, LoaderCircle, RefreshCw, Sparkles } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';
	import type { ApprovalRequest, DocumentInfo, Message } from '$lib/api/types';
	import { toolLabel } from '$lib/chat/activity';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { splitThinking } from '$lib/utils/think';
	import Markdown from '../Markdown.svelte';
	import DocumentCard from './DocumentCard.svelte';
	import StatusLine from './StatusLine.svelte';
	import ThinkingBlock from './ThinkingBlock.svelte';
	import ToolStep from './ToolStep.svelte';

	let { messages, live, status, statusSince, startedCalls, approvals, documents, canRegenerate, onregenerate, onopendocument }: {
		messages: Message[];
		live: boolean;
		status: string | null;
		statusSince: number;
		startedCalls: Record<string, string>;
		approvals: ApprovalRequest[];
		documents: DocumentInfo[];
		canRegenerate: boolean;
		onregenerate: () => void;
		onopendocument: (id: string) => void;
	} = $props();

	let copied = $state(false);
	let remembering = $state(false);
	const assistantMessages = $derived(messages.filter((m) => m.role === 'assistant'));
	const results = $derived(new Map(messages.filter((m) => m.role === 'tool').map((m) => [m.tool_call_id, m])));
	const finalText = $derived(assistantMessages.map((m) => splitThinking(m.content).answer).filter(Boolean).at(-1) ?? '');
	const tokens = $derived(assistantMessages.reduce((s, m) => s + m.prompt_tokens + m.completion_tokens, 0));
	const model = $derived(assistantMessages.at(-1)?.model);
	const last = $derived(assistantMessages.at(-1));
	const busyInTool = $derived(live && assistantMessages.some((m) => (m.tool_calls ?? []).some((c) => !results.has(c.id))));
	const showStatus = $derived(live && !!last && last.status === 'running' && !splitThinking(last.content).answer && !last.reasoning && !busyInTool);

	function stateOf(callId: string): 'running' | 'waiting' | 'done' | 'denied' | 'error' | 'queued' {
		const result = results.get(callId);
		if (result) {
			if (result.content.startsWith('The user denied')) return 'denied';
			if (result.content.startsWith('Error')) return 'error';
			return 'done';
		}
		if (approvals.some((a) => a.call_id === callId)) return 'waiting';
		if (startedCalls[callId] !== undefined) return 'running';
		return live ? 'queued' : 'error';
	}

	function documentFor(callId: string) {
		const id = results.get(callId)?.content.match(/document ([0-9a-f]{32})/)?.[1];
		return id ? documents.find((d) => d.id === id) : undefined;
	}

	async function remember() {
		const target = assistantMessages.findLast((m) => splitThinking(m.content).answer);
		if (!target || remembering) return;
		remembering = true;
		try {
			const added = await api.post<unknown[]>('/api/me/notes/from-message', { message_id: target.id });
			if (!added.length) toasts.push(t('Nothing new to remember here'), 'info');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			remembering = false;
		}
	}

	function copy() {
		navigator.clipboard.writeText(finalText);
		copied = true;
		setTimeout(() => (copied = false), 1500);
	}
</script>

<div class="turn fade-in">
	<div class="avatar">
		{#if appConfig.config?.branding.assistant_avatar_url}<img src={appConfig.config.branding.assistant_avatar_url} alt="" />
		{:else}<Sparkles size={16} />{/if}
	</div>
	<div class="body">
		<div class="name">{appConfig.assistantName}{#if model}<span class="model">{model}</span>{/if}</div>
		{#each assistantMessages as message (message.id)}
			{@const split = splitThinking(message.content)}
			{@const thinking = [message.reasoning, split.thinking].filter(Boolean).join('\n')}
			{#if thinking}<ThinkingBlock text={thinking} live={message.status === 'running' && !split.answer} />{/if}
			{#if split.answer}<Markdown source={split.answer} />{/if}
			{#each message.tool_calls ?? [] as call (call.id)}
				{@const callState = stateOf(call.id)}
				<ToolStep name={call.function.name} phase={callState} output={results.get(call.id)?.content}
					label={callState === 'running' && startedCalls[call.id] && i18n.lang === 'en' ? startedCalls[call.id] : toolLabel(call.function.name, call.function.arguments)} />
				{@const doc = documentFor(call.id)}
				{#if doc}<DocumentCard document={doc} onopen={() => onopendocument(doc.id)} />{/if}
			{/each}
			{#if message.status === 'error'}<div class="note error">{t('Something went wrong while generating this answer.')}</div>{/if}
			{#if message.status === 'cancelled'}<div class="note">{t('Stopped')}</div>{/if}
		{/each}
		{#if showStatus}<StatusLine text={status ?? 'Thinking'} since={statusSince} />{/if}
		{#if !live && finalText}
			<div class="actions">
				<button class="icon" title={t('Copy')} onclick={copy}>{#if copied}<Check size={15} />{:else}<Copy size={15} />{/if}</button>
				<button class="icon" title={t('Remember this')} onclick={remember} disabled={remembering}>
					{#if remembering}<LoaderCircle size={15} class="spin" />{:else}<BookmarkPlus size={15} />{/if}
				</button>
				{#if canRegenerate}<button class="icon" title={t('Regenerate')} onclick={onregenerate}><RefreshCw size={15} /></button>{/if}
				{#if tokens}<span class="small muted" title={t('Tokens used for this answer')}>{tokens.toLocaleString()} tokens</span>{/if}
			</div>
		{/if}
	</div>
</div>

<style>
	.turn { display: flex; gap: 0.85rem; align-items: flex-start; }
	.avatar { width: 30px; height: 30px; border-radius: 50%; flex-shrink: 0; display: grid; place-items: center; color: #fff; background: linear-gradient(135deg, var(--primary), color-mix(in srgb, var(--primary) 55%, #a855f7)); overflow: hidden; margin-top: 1px; }
	.avatar img { width: 100%; height: 100%; object-fit: cover; }
	.body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.45rem; }
	.name { font-weight: 600; font-size: 0.9rem; display: flex; align-items: baseline; gap: 0.5rem; }
	.model { font-weight: 400; font-size: 0.75rem; color: var(--muted); }
	.note { font-size: 0.85rem; color: var(--muted); }
	.note.error { color: var(--danger); }
	.actions { display: flex; align-items: center; gap: 0.15rem; margin-left: -0.4rem; opacity: 0.55; transition: opacity 0.15s; }
	.turn:hover .actions { opacity: 1; }
</style>
