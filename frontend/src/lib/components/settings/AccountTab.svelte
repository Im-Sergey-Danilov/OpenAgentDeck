<!-- User profile: name and password. -->
<script lang="ts">
	import { LANGUAGES, t } from '$lib/i18n/i18n.svelte';
	import { api } from '$lib/api/client';
	import { session } from '$lib/stores/session.svelte';
	import { models } from '$lib/stores/models.svelte';
	import { toasts } from '$lib/stores/toasts.svelte';

	let name = $state(session.user?.name ?? '');
	let password = $state('');

	async function setLanguage(language: string) {
		try {
			session.user = await api.patch('/api/auth/me', { language: language || null });
			toasts.push(t('Language saved'), 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}

	async function save() {
		try {
			session.user = await api.patch('/api/auth/me', { name, password: password || null });
			password = '';
			toasts.push(t('Saved'), 'success');
		} catch (e) {
			toasts.push((e as Error).message, 'error');
		}
	}
</script>

<div class="stack" style="max-width: 420px">
	<label class="field">{t('Email')}<input value={session.user?.email} disabled /></label>
	<label class="field">{t('Name')}<input bind:value={name} /></label>
	{#if !models.locked}
		<label class="field">{t('My default model')}
			<select value={models.personalDefault ?? ''} onchange={(e) => models.setPersonalDefault((e.target as HTMLSelectElement).value || null).then(() => toasts.push(t('Default model saved'), 'success'))}>
				<option value="">{t('Organisation default ({name})', { name: models.nameOf(models.orgDefault) || t('not set') })}</option>
				{#each models.items as model (model.id)}<option value={model.id}>{model.name}</option>{/each}
			</select>
		</label>
	{/if}
	<label class="field">{t('Language')}
		<select value={session.user?.preferences?.language ?? ''} onchange={(e) => setLanguage((e.target as HTMLSelectElement).value)}>
			<option value="">{t('Organisation default')}</option>
			{#each LANGUAGES as language (language.id)}<option value={language.id}>{language.label}</option>{/each}
		</select>
	</label>
	<label class="field">{t('New password')}<input type="password" bind:value={password} minlength="8" placeholder={t('Leave empty to keep')} /></label>
	<div class="row"><span class="badge">{session.user?.is_superadmin ? 'superadmin' : session.user?.role}</span></div>
	<div><button class="primary" onclick={save}>{t('Save')}</button></div>
</div>
