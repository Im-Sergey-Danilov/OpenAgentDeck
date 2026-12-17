// Groups items by recency (Today, Yesterday, Previous 7 days, ...) for the chat list.

export function groupByRecency<T>(items: T[], date: (item: T) => string): { label: string; items: T[] }[] {
	const startOfDay = new Date();
	startOfDay.setHours(0, 0, 0, 0);
	const day = 86400000;
	const buckets: [string, number][] = [
		['Today', startOfDay.getTime()],
		['Yesterday', startOfDay.getTime() - day],
		['Previous 7 days', startOfDay.getTime() - 7 * day],
		['Previous 30 days', startOfDay.getTime() - 30 * day]
	];
	const groups = new Map<string, T[]>();
	for (const item of items) {
		const time = new Date(date(item)).getTime();
		const bucket = buckets.find(([, from]) => time >= from);
		const label = bucket ? bucket[0] : new Date(time).toLocaleDateString([], { month: 'long', year: 'numeric' });
		if (!groups.has(label)) groups.set(label, []);
		groups.get(label)!.push(item);
	}
	return [...groups.entries()].map(([label, items]) => ({ label, items }));
}

export function formatSize(bytes: number | null | undefined): string {
	if (bytes == null) return '';
	if (bytes < 1024) return `${bytes} B`;
	if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
	return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
