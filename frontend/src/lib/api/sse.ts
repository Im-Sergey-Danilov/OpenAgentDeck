// Server-sent events over fetch (so the auth header can be sent), with resume by last event id.

export interface SseHandle {
	close(): void;
}

export interface SseOptions<T> {
	url: string | (() => string);
	headers: () => Record<string, string>;
	onEvent: (event: T, id: string | null) => void;
	onEnd?: () => void;
	reconnect?: boolean;
}

export class SseStream<T> implements SseHandle {
	private controller = new AbortController();
	private closed = false;

	constructor(private options: SseOptions<T>) {
		this.loop();
	}

	close() {
		this.closed = true;
		this.controller.abort();
	}

	private async loop() {
		while (!this.closed) {
			try {
				await this.consume();
				if (!this.options.reconnect) break;
			} catch {
				if (this.closed) return;
			}
			if (!this.closed) await new Promise((r) => setTimeout(r, 2000));
		}
		if (!this.closed) this.options.onEnd?.();
	}

	private async consume() {
		const url = typeof this.options.url === 'function' ? this.options.url() : this.options.url;
		const response = await fetch(url, { headers: this.options.headers(), signal: this.controller.signal });
		if (!response.ok || !response.body) throw new Error(`SSE ${response.status}`);
		const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
		let buffer = '';
		for (;;) {
			const { value, done } = await reader.read();
			if (done) return;
			buffer += value;
			let boundary: number;
			while ((boundary = buffer.indexOf('\n\n')) >= 0) {
				this.dispatch(buffer.slice(0, boundary));
				buffer = buffer.slice(boundary + 2);
			}
		}
	}

	private dispatch(block: string) {
		let id: string | null = null;
		const data: string[] = [];
		for (const line of block.split('\n')) {
			if (line.startsWith('id:')) id = line.slice(3).trim();
			else if (line.startsWith('data:')) data.push(line.slice(5).trimStart());
		}
		if (!data.length) return;
		try {
			this.options.onEvent(JSON.parse(data.join('\n')) as T, id);
		} catch {
			/* malformed event */
		}
	}
}
