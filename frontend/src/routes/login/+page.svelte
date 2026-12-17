<!-- Branded sign-in and sign-up; SSO button when configured; the very first account becomes the superadmin. -->
<script lang="ts">
	import { t } from '$lib/i18n/i18n.svelte';
	import { goto } from '$app/navigation';
	import { KeyRound, Sparkles } from '@lucide/svelte';
	import { appConfig } from '$lib/stores/appconfig.svelte';
	import { session } from '$lib/stores/session.svelte';
	import { renderPlaceholders } from '$lib/utils/placeholders';

	let mode = $state<'login' | 'register'>('login');
	let email = $state('');
	let name = $state('');
	let password = $state('');
	let error = $state('');
	let busy = $state(false);

	$effect(() => {
		if (appConfig.config?.first_run) mode = 'register';
	});

	$effect(() => {
		const hash = new URLSearchParams(location.hash.slice(1));
		history.replaceState(null, '', location.pathname);
		if (hash.get('error')) error = hash.get('error')!;
		const token = hash.get('token');
		if (token) session.acceptToken(token).then(() => goto('/')).catch((e) => (error = e.message));
	});

	const branding = $derived(appConfig.config?.branding);
	const fill = (text: string | undefined) => renderPlaceholders(text ? t(text) : text, null, appConfig.appName, appConfig.assistantName);
	const passwordAllowed = $derived(appConfig.config?.auth.password_login !== false || appConfig.config?.first_run);
	const sso = $derived(appConfig.config?.auth.oidc_enabled && !appConfig.config.first_run);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		busy = true;
		try {
			if (mode === 'login') await session.login(email, password);
			else await session.register(email, name, password);
			await appConfig.load();
			goto('/');
		} catch (e) {
			error = (e as Error).message;
		} finally {
			busy = false;
		}
	}
</script>

<div class="page" class:with-image={!!branding?.login_image_url}>
	<div class="form-side">
		<form class="stack" onsubmit={submit}>
			<div class="brand">
				{#if appConfig.logo}<img src={appConfig.logo} alt="" />{:else}<span class="mark"><Sparkles size={20} /></span>{/if}
			</div>
			<div>
				<h1>{appConfig.config?.first_run ? t('Set up {app}', { app: appConfig.appName }) : fill(branding?.login_title || 'Welcome to {app}')}</h1>
				<p class="muted sub">{appConfig.config?.first_run
					? t('No accounts yet. This first account becomes the super administrator.')
					: fill(branding?.login_subtitle || 'Sign in to continue')}</p>
			</div>
			{#if sso}
				<a class="sso" href="/api/auth/oidc/login"><KeyRound size={17} /> {t('Continue with {name}', { name: appConfig.config?.auth.oidc_name ?? '' })}</a>
				{#if passwordAllowed}<div class="or"><span>{t('or')}</span></div>{/if}
			{/if}
			{#if passwordAllowed}
				{#if mode === 'register'}
					<label class="field">{t('Name')}<input bind:value={name} required autocomplete="name" /></label>
				{/if}
				<label class="field">{t('Email')}<input type="email" bind:value={email} required autocomplete="email" /></label>
				<label class="field">{t('Password')}<input type="password" bind:value={password} required minlength="8"
					autocomplete={mode === 'login' ? 'current-password' : 'new-password'} /></label>
				{#if error}<p class="error">{error}</p>{/if}
				<button class="primary big" disabled={busy}>{mode === 'login' ? 'Sign in' : 'Create account'}</button>
				{#if appConfig.config?.general.signup_enabled && !appConfig.config.first_run}
					<p class="switch small muted">
						{mode === 'login' ? 'No account yet?' : 'Already have an account?'}
						<button type="button" class="link" onclick={() => (mode = mode === 'login' ? 'register' : 'login')}>
							{mode === 'login' ? 'Sign up' : 'Sign in'}</button>
					</p>
				{/if}
			{:else}
				{#if error}<p class="error">{error}</p>{/if}
				<details class="small muted"><summary>{t('Administrator login')}</summary>
					<div class="stack" style="margin-top: 0.6rem">
						<input type="email" placeholder={t('Email')} bind:value={email} />
						<input type="password" placeholder={t('Password')} bind:value={password} />
						<button class="primary" disabled={busy}>{t('Sign in')}</button>
					</div>
				</details>
			{/if}
			{#if branding?.footer_text}<p class="footer small muted">{branding.footer_text}</p>{/if}
		</form>
	</div>
	{#if branding?.login_image_url}
		<div class="image-side" style:background-image="url('{branding.login_image_url}')">
			{#if branding.tagline}<p class="tagline">{branding.tagline}</p>{/if}
		</div>
	{/if}
</div>

<style>
	.page { min-height: 100vh; display: grid; grid-template-columns: 1fr; background: radial-gradient(1200px 600px at 20% -10%, color-mix(in srgb, var(--primary) 12%, transparent), transparent), var(--background); }
	.page.with-image { grid-template-columns: minmax(380px, 1fr) 1.1fr; }
	.form-side { display: grid; place-items: center; padding: 2rem; }
	form { width: 100%; max-width: 380px; gap: 1rem; }
	.brand img { height: 44px; max-width: 200px; object-fit: contain; }
	.mark { width: 44px; height: 44px; border-radius: 14px; display: grid; place-items: center; color: #fff; background: linear-gradient(135deg, var(--primary), color-mix(in srgb, var(--primary) 55%, #a855f7)); box-shadow: var(--shadow); }
	h1 { font-size: 1.65rem; margin: 0.4rem 0 0.25rem; font-weight: 650; }
	.sub { margin: 0; }
	.big { padding: 0.7rem; font-size: 0.95rem; }
	.sso { display: flex; align-items: center; justify-content: center; gap: 0.5rem; padding: 0.7rem; border-radius: 10px; border: 1px solid var(--border); color: var(--text); font-weight: 500; text-decoration: none; background: var(--background); }
	.sso:hover { background: var(--surface); text-decoration: none; }
	.or { display: flex; align-items: center; gap: 0.75rem; color: var(--muted); font-size: 0.8rem; }
	.or::before, .or::after { content: ''; flex: 1; height: 1px; background: var(--border); }
	.error { color: var(--danger); margin: 0; font-size: 0.88rem; }
	.switch { text-align: center; margin: 0; }
	.link { border: none; background: transparent !important; color: var(--primary); padding: 0; font-weight: 500; }
	.footer { text-align: center; }
	.image-side { background-size: cover; background-position: center; display: flex; align-items: flex-end; padding: 3rem; }
	.tagline { color: #fff; font-size: 1.6rem; font-weight: 600; text-shadow: 0 2px 16px rgb(0 0 0 / 0.5); margin: 0; max-width: 520px; }
	@media (max-width: 860px) { .page.with-image { grid-template-columns: 1fr; } .image-side { display: none; } }
</style>
