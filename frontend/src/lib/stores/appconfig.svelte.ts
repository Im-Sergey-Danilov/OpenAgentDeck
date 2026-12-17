// Public app configuration (branding, theme, features) and its application to the document.
import { api } from '$lib/api/client';
import type { PublicConfig, Theme } from '$lib/api/types';
import { themeMode } from './theme.svelte';

const LIGHT_VARIABLES: (keyof Theme)[] = ['background', 'surface', 'sidebar', 'text', 'muted', 'border'];

class AppConfig {
	config = $state<PublicConfig | null>(null);

	get appName() {
		return this.config?.general.app_name ?? 'Agentic UI';
	}

	get assistantName() {
		return this.config?.branding.assistant_name || 'Assistant';
	}

	get logo() {
		const branding = this.config?.branding;
		if (!branding) return '';
		if (themeMode.resolved === 'dark' && branding.logo_dark_url) return branding.logo_dark_url;
		return branding.logo_url || this.config?.theme.logo_url || '';
	}

	async load() {
		this.config = await api.get<PublicConfig>('/api/config');
		this.applyTheme(this.config.theme);
		themeMode.setDefault(this.config.theme.default_mode ?? 'system');
		document.title = this.appName;
		this.applyFavicon(this.config.branding.favicon_url);
	}

	private style(id: string): HTMLStyleElement {
		let style = document.getElementById(id) as HTMLStyleElement | null;
		if (!style) {
			style = document.createElement('style');
			style.id = id;
			document.head.appendChild(style);
		}
		return style;
	}

	applyTheme(theme: Theme) {
		const shared = [
			theme.primary && `--primary: ${theme.primary};`,
			theme.radius && `--radius: ${theme.radius};`,
			theme.font && `--font: ${theme.font};`
		].filter(Boolean).join(' ');
		const light = LIGHT_VARIABLES.filter((k) => theme[k]).map((k) => `--${k}: ${theme[k]};`).join(' ');
		this.style('aui-theme').textContent = `:root { ${shared} } :root:not([data-theme='dark']) { ${light} }`;
		this.style('aui-custom-css').textContent = theme.custom_css || '';
	}

	applyFavicon(url: string) {
		let link = document.querySelector<HTMLLinkElement>("link[rel='icon']");
		if (!url) {
			link?.remove();
			return;
		}
		if (!link) {
			link = document.createElement('link');
			link.rel = 'icon';
			document.head.appendChild(link);
		}
		link.href = url;
	}
}

export const appConfig = new AppConfig();
