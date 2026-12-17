// Authenticated session: token persistence, current user and sign-in/out.
import { api } from '$lib/api/client';
import type { User } from '$lib/api/types';

const STORAGE_KEY = 'aui.token';

class Session {
	user = $state<User | null>(null);
	ready = $state(false);
	token: string | null = null;

	get isAdmin() {
		return !!this.user && (this.user.role === 'admin' || this.user.is_superadmin);
	}

	get isPending() {
		return this.user?.role === 'pending';
	}

	async init() {
		this.token = localStorage.getItem(STORAGE_KEY);
		api.setToken(this.token);
		api.onUnauthorized = () => this.logout();
		if (this.token) {
			try {
				this.user = await api.get<User>('/api/auth/me');
			} catch {
				this.logout();
			}
		}
		this.ready = true;
	}

	private accept(result: { token: string; user: User }) {
		this.token = result.token;
		localStorage.setItem(STORAGE_KEY, result.token);
		api.setToken(result.token);
		this.user = result.user;
	}

	async login(email: string, password: string) {
		this.accept(await api.post('/api/auth/login', { email, password }));
	}

	async acceptToken(token: string) {
		this.token = token;
		localStorage.setItem(STORAGE_KEY, token);
		api.setToken(token);
		this.user = await api.get<User>('/api/auth/me');
	}

	async register(email: string, name: string, password: string) {
		this.accept(await api.post('/api/auth/register', { email, name, password }));
	}

	async refresh() {
		this.user = await api.get<User>('/api/auth/me');
	}

	logout() {
		this.token = null;
		this.user = null;
		localStorage.removeItem(STORAGE_KEY);
		api.setToken(null);
	}
}

export const session = new Session();
