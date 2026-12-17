<!-- Link the account to Telegram to chat with the assistant and receive notifications there. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { toasts } from '$lib/stores/toasts.svelte';

	interface Status { available: boolean; bot_username: string; linked: boolean; username: string | null; notify: boolean; error: string; }
	let status = $state<Status | null>(null);
	let link = $state<{ code: string; url: string } | null>(null);

	async function load() {
		status = await api.get<Status>('/api/me/telegram');
		if (status.linked) link = null;
	}
	onMount(load);

	async function connect() {
		try {
			link = await api.post('/api/me/telegram/link');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function setNotify(value: boolean) {
		await api.patch('/api/me/telegram', { notify: value });
		await load();
	}

	async function unlink() {
		await api.delete('/api/me/telegram');
		await load();
	}
</script>

{#if status}
	<div class="stack" style="max-width: 560px">
		{#if !status.available}
			<p class="muted">{t('Telegram is not set up by your administrator.')}</p>
		{:else if !status.bot_username}
			<div class="card problem">
				<strong>{t('The Telegram bot is not working yet.')}</strong>
				<p class="small">{status.error && status.error !== 'unavailable' ? status.error : 'Please tell your administrator.'}</p>
				<div><button class="small" onclick={load}>{t('Check again')}</button></div>
			</div>
		{:else if status.linked}
			<p>Linked to Telegram {status.username ? `@${status.username}` : ''} via <strong>@{status.bot_username}</strong>.</p>
			<label class="check"><input type="checkbox" checked={status.notify} onchange={(e) => setNotify((e.target as HTMLInputElement).checked)} />
				{t('Send me notifications (finished tasks, approvals needed)')}</label>
			<p class="small muted">{t('Write to the bot to chat with the assistant.')} <code>/new</code> {t('starts a new conversation.')}</p>
			<div><button class="danger" onclick={unlink}>{t('Unlink')}</button></div>
		{:else}
			<p>{t('Connect Telegram to chat with the assistant from your phone and get notified when background work finishes.')}</p>
			{#if link}
				<div class="card stack">
					<a class="primary-link" href={link.url} target="_blank" rel="noreferrer">Open @{status.bot_username} in Telegram</a>
					<p class="small muted">{t('Or send')} <code>/start {link.code}</code> {t('to the bot. The code is valid for 15 minutes.')}</p>
					<button onclick={load}>{t('I have pressed Start')}</button>
				</div>
			{:else}
				<div><button class="primary" onclick={connect}>{t('Connect Telegram')}</button></div>
			{/if}
		{/if}
	</div>
{/if}

<style>
	.problem { border-color: color-mix(in srgb, var(--danger) 40%, var(--border)); }
	.problem p { margin: 0.35rem 0 0.6rem; }
	.primary-link { font-weight: 600; }
</style>
