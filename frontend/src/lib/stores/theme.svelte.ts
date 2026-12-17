// Light/dark/system colour mode per browser, applied as data-theme on <html>.

export type Mode = 'system' | 'light' | 'dark';
const KEY = 'aui.mode';

class ThemeMode {
	mode = $state<Mode>((localStorage.getItem(KEY) as Mode) || 'system');
	defaultMode: Mode = 'system';
	private media = window.matchMedia('(prefers-color-scheme: dark)');

	constructor() {
		this.media.addEventListener('change', () => this.apply());
	}

	get resolved(): 'light' | 'dark' {
		const mode = localStorage.getItem(KEY) ? this.mode : this.defaultMode;
		if (mode === 'system') return this.media.matches ? 'dark' : 'light';
		return mode;
	}

	setDefault(mode: Mode) {
		this.defaultMode = mode;
		if (!localStorage.getItem(KEY)) this.mode = mode;
		this.apply();
	}

	set(mode: Mode) {
		this.mode = mode;
		localStorage.setItem(KEY, mode);
		this.apply();
	}

	apply() {
		document.documentElement.dataset.theme = this.resolved;
	}
}

export const themeMode = new ThemeMode();
