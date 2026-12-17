<!-- Asks the user to approve, deny or always allow a tool call that changes data. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { ShieldAlert } from '@lucide/svelte';
	import type { ApprovalRequest } from '$lib/api/types';
	import { toolLabel } from '$lib/chat/activity';

	let { request, ondecide }: { request: ApprovalRequest; ondecide: (d: 'approve' | 'deny' | 'always') => void } = $props();
	let showDetails = $state(false);

	const pretty = $derived.by(() => {
		try {
			return JSON.stringify(JSON.parse(request.arguments || '{}'), null, 2);
		} catch {
			return request.arguments;
		}
	});
</script>

<div class="approval fade-in">
	<div class="row head">
		<span class="icon-wrap"><ShieldAlert size={18} /></span>
		<div class="grow">
			<strong>{t('Allow this action?')}</strong>
			<div class="small muted">{toolLabel(request.tool, request.arguments)} · {request.source}</div>
		</div>
	</div>
	<button class="ghost small details" onclick={() => (showDetails = !showDetails)}>{showDetails ? 'Hide' : 'Show'} details</button>
	{#if showDetails}<pre>{pretty}</pre>{/if}
	<div class="row">
		<button class="primary" onclick={() => ondecide('approve')}>{t('Allow once')}</button>
		<button onclick={() => ondecide('always')} title={t('Allow this and all future actions in this chat')}>{t('Always allow in this chat')}</button>
		<span class="grow"></span>
		<button class="ghost danger" onclick={() => ondecide('deny')}>{t('Deny')}</button>
	</div>
</div>

<style>
	.approval { margin-left: 2.7rem; border: 1px solid color-mix(in srgb, var(--warning) 45%, var(--border)); background: color-mix(in srgb, var(--warning) 5%, var(--background)); border-radius: 16px; padding: 0.9rem 1rem; display: flex; flex-direction: column; gap: 0.55rem; }
	.head { align-items: flex-start; gap: 0.7rem; }
	.icon-wrap { color: var(--warning); display: inline-flex; margin-top: 2px; }
	.details { align-self: flex-start; padding: 0.1rem 0.35rem; }
	pre { margin: 0; background: var(--code-bg); border: 1px solid var(--border); padding: 0.6rem; border-radius: 10px; font-size: 0.78rem; max-height: 240px; overflow: auto; white-space: pre-wrap; font-family: var(--mono); }
</style>
