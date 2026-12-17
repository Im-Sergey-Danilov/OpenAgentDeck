<!-- Empty-chat screen: branded greeting, chat/creative mode switch and prompt suggestions. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { MessageSquare, Sparkles } from '@lucide/svelte';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { renderPlaceholders } from '$lib/utils/placeholders';

	let { creative = $bindable(false), onsuggest }: { creative: boolean; onsuggest: (text: string) => void } = $props();
	const branding = $derived(appConfig.config?.branding);
	const fill = (text: string | undefined) => renderPlaceholders(text ? t(text) : text, session.user, appConfig.appName, appConfig.assistantName);
</script>

<div class="welcome fade-in">
	{#if appConfig.logo}<img class="logo" src={appConfig.logo} alt="" />{:else}<div class="mark"><Sparkles size={26} /></div>{/if}
	<h1>{creative ? t('What should I work on?') : fill(branding?.welcome_title || 'Hello, {first_name}')}</h1>
	<p class="muted">{creative
		? t('Describe one concrete task. I will ask a few questions, then do the work in the background and notify you.')
		: fill(branding?.welcome_subtitle || 'How can I help you today?')}</p>
	{#if appConfig.config?.features.creative}
		<div class="modes">
			<button class:active={!creative} onclick={() => (creative = false)}><MessageSquare size={15} /> {t('Chat')}</button>
			<button class:active={creative} onclick={() => (creative = true)}><Sparkles size={15} /> {t('Creative task')}</button>
		</div>
	{/if}
</div>


{#if !creative && appConfig.config?.general.suggestions?.length}
	<div class="suggestions">
		{#each appConfig.config.general.suggestions.slice(0, 4) as suggestion (suggestion)}
			<button onclick={() => onsuggest(t(suggestion))}>{t(suggestion)}</button>
		{/each}
	</div>
{/if}

<style>
	.welcome { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 0.35rem; }
	.logo { height: 52px; max-width: 220px; object-fit: contain; margin-bottom: 0.5rem; }
	.mark { width: 52px; height: 52px; border-radius: 16px; display: grid; place-items: center; color: #fff; background: linear-gradient(135deg, var(--primary), color-mix(in srgb, var(--primary) 55%, #a855f7)); margin-bottom: 0.5rem; box-shadow: var(--shadow); }
	h1 { font-size: 1.9rem; font-weight: 650; margin: 0; }
	p { margin: 0; max-width: 520px; }
	.modes { display: inline-flex; padding: 3px; gap: 2px; background: var(--surface); border-radius: 12px; margin-top: 0.9rem; }
	.modes button { border: none; background: transparent; padding: 0.35rem 0.8rem; font-size: 0.85rem; color: var(--muted); border-radius: 9px; }
	.modes button.active { background: var(--background); color: var(--text); box-shadow: var(--shadow-sm); }
	.suggestions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.5rem; width: 100%; }
	.suggestions button { justify-content: flex-start; text-align: left; font-weight: 450; padding: 0.7rem 0.9rem; border-radius: 14px; color: var(--muted); font-size: 0.87rem; line-height: 1.35; }
	.suggestions button:hover { color: var(--text); }
	@media (max-width: 640px) { .suggestions { grid-template-columns: 1fr; } }
</style>
