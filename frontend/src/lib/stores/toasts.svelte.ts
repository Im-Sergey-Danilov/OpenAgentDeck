// Transient toast notifications.

export interface Toast {
	id: number;
	text: string;
	level: 'info' | 'success' | 'error';
	href?: string;
}

class Toasts {
	items = $state<Toast[]>([]);
	private counter = 0;

	push(text: string, level: Toast['level'] = 'info', href?: string) {
		const id = ++this.counter;
		this.items = [...this.items, { id, text, level, href }];
		setTimeout(() => this.dismiss(id), 6000);
	}

	dismiss(id: number) {
		this.items = this.items.filter((t) => t.id !== id);
	}
}

export const toasts = new Toasts();
