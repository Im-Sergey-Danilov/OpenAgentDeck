<!-- Admin: branding — names, logos, texts with placeholders, colour presets — with a live preview. -->
<script lang="ts">
	import { onMount } from 'svelte';
	import { RotateCcw, Sparkles } from '@lucide/svelte';
	import { api } from '$lib/api/client';
	import type { Branding } from '$lib/api/types';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';
	import { renderPlaceholders } from '$lib/utils/placeholders';
	import ImageField from './ImageField.svelte';

	const PRESETS: [string, string][] = [
		['Blue', '#2563eb'], ['Indigo', '#4f46e5'], ['Violet', '#7c3aed'], ['Emerald', '#059669'], ['Teal', '#0d9488'],
		['Rose', '#e11d48'], ['Orange', '#ea580c'], ['Amber', '#d97706'], ['Slate', '#334155'], ['Black', '#18181b']
	];

	let branding = $state<Branding | null>(null);
	let appName = $state('');
	let primary = $state('#2563eb');
	let saving = $state(false);

	onMount(async () => {
		const all = await api.get<Record<string, Record<string, unknown>>>('/api/admin/settings');
		branding = all.branding as unknown as Branding;
		appName = all.general.app_name as string;
		primary = all.theme.primary as string;
	});

	async function save() {
		if (!branding) return;
		saving = true;
		try {
			await api.put('/api/admin/settings/branding', $state.snapshot(branding));
			await api.put('/api/admin/settings/general', { app_name: appName });
			await api.put('/api/admin/settings/theme', { primary });
			await appConfig.load();
			toasts.push('Branding saved — everyone sees it now', 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		} finally {
			saving = false;
		}
	}

	async function resetLook() {
		if (!confirm('Reset branding and theme (colours, fonts, custom CSS, logos, texts) to the original defaults? The application name stays.')) return;
		try {
			branding = await api.delete<Branding>('/api/admin/settings/branding');
			const theme = await api.delete<Record<string, string>>('/api/admin/settings/theme');
			primary = theme.primary;
			await appConfig.load();
			toasts.push('Look reset to defaults', 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	const fill = (text: string) => renderPlaceholders(text, session.user, appName, branding?.assistant_name || 'Assistant');
</script>

{#if branding}
	<div class="layout">
		<div class="stack form">
			<div class="card stack">
				<h4>Identity</h4>
				<div class="grid">
					<label class="field">Application name<input bind:value={appName} /></label>
					<label class="field">Assistant name<input bind:value={branding.assistant_name} /></label>
				</div>
				<label class="field">Tagline<input bind:value={branding.tagline} /></label>
				<ImageField label="Logo" bind:value={branding.logo_url} hint="Shown in the sidebar, login and empty chat. SVG or PNG with transparency works best." />
				<ImageField label="Logo for dark mode (optional)" bind:value={branding.logo_dark_url} dark />
				<ImageField label="Favicon" bind:value={branding.favicon_url} hint="Square PNG, SVG or ICO." />
				<ImageField label="Assistant avatar" bind:value={branding.assistant_avatar_url} />
			</div>

			<div class="card stack">
				<h4>Colour</h4>
				<div class="presets">
					{#each PRESETS as [name, color] (name)}
						<button class="swatch" class:active={primary.toLowerCase() === color} style:--c={color} title={name} onclick={() => (primary = color)}></button>
					{/each}
					<input type="color" bind:value={primary} title="Custom colour" />
				</div>
				<p class="small muted" style="margin:0">More colours, fonts and custom CSS are under Theme.</p>
			</div>

			<div class="card stack">
				<h4>Texts</h4>
				<p class="small muted placeholders">Placeholders: <code>{'{first_name}'}</code> <code>{'{name}'}</code> <code>{'{app}'}</code>
					<code>{'{assistant}'}</code> <code>{'{date}'}</code> <code>{'{weekday}'}</code></p>
				<div class="grid">
					<label class="field">Welcome title<input bind:value={branding.welcome_title} /></label>
					<label class="field">Welcome subtitle<input bind:value={branding.welcome_subtitle} /></label>
					<label class="field">Login title<input bind:value={branding.login_title} /></label>
					<label class="field">Login subtitle<input bind:value={branding.login_subtitle} /></label>
				</div>
				<label class="field">Disclaimer under the message field<input bind:value={branding.composer_disclaimer} /></label>
				<label class="field">Footer text (sidebar and login)<input bind:value={branding.footer_text} placeholder="© Company · Internal use only" /></label>
				<label class="field">Help & support link<input bind:value={branding.support_url} placeholder="https://intranet.example.com/help" /></label>
				<ImageField label="Login page image (optional)" bind:value={branding.login_image_url} hint="Shown next to the sign-in form with the tagline." />
			</div>
			<div class="row">
				<button class="primary" onclick={save} disabled={saving}>{saving ? 'Saving…' : 'Save and publish'}</button>
				<span class="grow"></span>
				<button class="ghost" onclick={resetLook} title="Restore the original logos, texts, colours and fonts">
					<RotateCcw size={15} /> Reset look to defaults</button>
			</div>
		</div>

		<aside class="preview-col">
			<div class="label small muted">Preview</div>
			<div class="preview card" style:--primary={primary}>
				<div class="p-side">
					<div class="p-brand">
						{#if branding.logo_url}<img src={branding.logo_url} alt="" />{:else}<span class="p-mark"><Sparkles size={13} /></span>{/if}
						<span>{appName}</span>
					</div>
					<div class="p-line"></div><div class="p-line short"></div><div class="p-line"></div>
				</div>
				<div class="p-main">
					<div class="p-welcome">
						<strong>{fill(branding.welcome_title)}</strong>
						<span>{fill(branding.welcome_subtitle)}</span>
					</div>
					<div class="p-composer"><span>Message {branding.assistant_name || 'Assistant'}</span><span class="p-send"></span></div>
					<span class="p-disc">{fill(branding.composer_disclaimer)}</span>
				</div>
			</div>
			<div class="preview card login" style:--primary={primary}>
				<strong>{fill(branding.login_title)}</strong>
				<span>{fill(branding.login_subtitle)}</span>
				<span class="p-button">Sign in</span>
			</div>
		</aside>
	</div>
{/if}

<style>
	.layout { display: grid; grid-template-columns: minmax(0, 1fr) 340px; gap: 1.5rem; align-items: start; }
	h4 { margin: 0; font-size: 0.95rem; }
	.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; }
	.placeholders { margin: 0; display: flex; flex-wrap: wrap; gap: 0.3rem; align-items: center; }
	.placeholders code { background: var(--surface); padding: 0.05rem 0.35rem; border-radius: 6px; }
	.presets { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
	.swatch { width: 30px; height: 30px; padding: 0; border-radius: 50%; background: var(--c) !important; border: 2px solid var(--background); box-shadow: 0 0 0 1px var(--border); }
	.swatch.active { box-shadow: 0 0 0 2px var(--c); }
	.presets input[type='color'] { width: 34px; height: 34px; padding: 2px; border-radius: 50%; }
	.preview-col { position: sticky; top: 1rem; display: flex; flex-direction: column; gap: 0.6rem; }
	.preview { padding: 0; display: flex; height: 230px; overflow: hidden; font-size: 0.7rem; }
	.p-side { width: 92px; background: var(--sidebar); border-right: 1px solid var(--border); padding: 0.5rem; display: flex; flex-direction: column; gap: 0.4rem; }
	.p-brand { display: flex; align-items: center; gap: 0.3rem; font-weight: 600; overflow: hidden; white-space: nowrap; }
	.p-brand img { height: 14px; }
	.p-mark { width: 16px; height: 16px; border-radius: 5px; background: var(--primary); color: #fff; display: grid; place-items: center; }
	.p-line { height: 6px; border-radius: 4px; background: var(--surface-2); }
	.p-line.short { width: 60%; }
	.p-main { flex: 1; display: flex; flex-direction: column; justify-content: center; align-items: center; gap: 0.6rem; padding: 0.75rem; }
	.p-welcome { text-align: center; display: flex; flex-direction: column; gap: 0.15rem; }
	.p-welcome strong { font-size: 0.95rem; }
	.p-welcome span, .p-disc { color: var(--muted); }
	.p-composer { width: 100%; border: 1px solid var(--border); border-radius: 14px; padding: 0.45rem 0.45rem 0.45rem 0.6rem; display: flex; justify-content: space-between; align-items: center; color: var(--muted); }
	.p-send { width: 14px; height: 14px; border-radius: 50%; background: var(--text); }
	.p-disc { font-size: 0.6rem; text-align: center; }
	.login { flex-direction: column; height: auto; padding: 1rem; gap: 0.3rem; align-items: flex-start; }
	.login span { color: var(--muted); }
	.p-button { margin-top: 0.4rem; background: var(--primary); color: #fff !important; padding: 0.3rem 0.8rem; border-radius: 8px; }
	@media (max-width: 1100px) { .layout { grid-template-columns: 1fr; } .preview-col { position: static; } }
</style>
