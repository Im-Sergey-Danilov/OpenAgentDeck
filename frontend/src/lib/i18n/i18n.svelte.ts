// Interface language: picks English or German from the user's choice, the organisation default or the browser,
// and translates English source texts, filling {placeholders}.
import { de } from './de';

export type Language = 'en' | 'de';
export const LANGUAGES: { id: Language; label: string }[] = [
	{ id: 'en', label: 'English' },
	{ id: 'de', label: 'Deutsch' }
];

const DICTIONARIES: Record<Language, Record<string, string>> = { en: {}, de };

function browserLanguage(): Language {
	return typeof navigator !== 'undefined' && navigator.language?.toLowerCase().startsWith('de') ? 'de' : 'en';
}

class I18n {
	lang = $state<Language>(browserLanguage());

	resolve(personal: string | null | undefined, organisation: string | null | undefined) {
		const pick = [personal, organisation].find((v) => v === 'en' || v === 'de') as Language | undefined;
		this.lang = pick ?? browserLanguage();
		if (typeof document !== 'undefined') document.documentElement.lang = this.lang;
	}

	t(text: string, vars?: Record<string, string | number>): string {
		let out = DICTIONARIES[this.lang][text] ?? text;
		if (vars) for (const [key, value] of Object.entries(vars)) out = out.replaceAll(`{${key}}`, String(value));
		return out;
	}
}

export const i18n = new I18n();
export const t = (text: string, vars?: Record<string, string | number>) => i18n.t(text, vars);
