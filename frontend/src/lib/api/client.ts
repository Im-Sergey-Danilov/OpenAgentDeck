// HTTP client for the backend API: attaches the session token and normalises errors.

export class ApiError extends Error {
	constructor(
		public status: number,
		message: string
	) {
		super(message);
	}
}

export class ApiClient {
	private token: string | null = null;
	onUnauthorized: () => void = () => {};

	setToken(token: string | null) {
		this.token = token;
	}

	headers(): Record<string, string> {
		const headers: Record<string, string> = { 'Content-Type': 'application/json' };
		if (this.token) headers.Authorization = `Bearer ${this.token}`;
		return headers;
	}

	async request<T>(method: string, path: string, body?: unknown): Promise<T> {
		const response = await fetch(path, {
			method,
			headers: this.headers(),
			body: body === undefined ? undefined : JSON.stringify(body)
		});
		if (response.status === 401 && this.token) this.onUnauthorized();
		if (!response.ok) {
			let detail = response.statusText;
			try {
				const data = await response.json();
				detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
			} catch {
				/* not json */
			}
			throw new ApiError(response.status, detail);
		}
		return response.json() as Promise<T>;
	}

	async upload<T>(path: string, form: FormData): Promise<T> {
		const headers: Record<string, string> = {};
		if (this.token) headers.Authorization = `Bearer ${this.token}`;
		const response = await fetch(path, { method: 'POST', headers, body: form });
		if (!response.ok) {
			const data = await response.json().catch(() => ({ detail: response.statusText }));
			throw new ApiError(response.status, typeof data.detail === 'string' ? data.detail : 'Upload failed');
		}
		return response.json() as Promise<T>;
	}

	async download(path: string, fallbackName = 'download') {
		const response = await fetch(path, { headers: this.token ? { Authorization: `Bearer ${this.token}` } : {} });
		if (!response.ok) {
			const data = await response.json().catch(() => ({ detail: response.statusText }));
			throw new ApiError(response.status, data.detail ?? 'Download failed');
		}
		const disposition = response.headers.get('Content-Disposition') ?? '';
		const match = disposition.match(/filename\*=UTF-8''([^;]+)/);
		const name = match ? decodeURIComponent(match[1]) : fallbackName;
		const url = URL.createObjectURL(await response.blob());
		const link = document.createElement('a');
		link.href = url;
		link.download = name;
		link.click();
		setTimeout(() => URL.revokeObjectURL(url), 1000);
	}

	get<T>(path: string) {
		return this.request<T>('GET', path);
	}
	post<T>(path: string, body: unknown = {}) {
		return this.request<T>('POST', path, body);
	}
	put<T>(path: string, body: unknown) {
		return this.request<T>('PUT', path, body);
	}
	patch<T>(path: string, body: unknown) {
		return this.request<T>('PATCH', path, body);
	}
	delete<T>(path: string) {
		return this.request<T>('DELETE', path);
	}
}

export const api = new ApiClient();
