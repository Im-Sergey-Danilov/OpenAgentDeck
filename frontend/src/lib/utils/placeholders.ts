// Fills {placeholders} in admin-written branding texts with the current user and app values.
import type { User } from '$lib/api/types';

export function renderPlaceholders(text: string | undefined, user: User | null, app: string, assistant: string): string {
	const now = new Date();
	const values: Record<string, string> = {
		name: user?.name ?? '',
		first_name: user?.name?.split(' ')[0] ?? '',
		email: user?.email ?? '',
		role: user?.role ?? '',
		app,
		assistant,
		date: now.toLocaleDateString(),
		time: now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
		weekday: now.toLocaleDateString([], { weekday: 'long' })
	};
	return (text ?? '').replace(/\{(name|first_name|email|role|app|assistant|date|time|weekday)\}/g, (_, key) => values[key]);
}
