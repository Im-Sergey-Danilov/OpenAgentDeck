// Types and helpers shared by the integration admin screens.

export interface Field { key: string; label: string; secret: boolean; required: boolean; help: string; default: string; }
export interface Kind { kind: string; title: string; description: string; base_url_help: string; option_fields: Field[]; credential_fields: Field[]; custom: boolean; }
export interface Param { name: string; in: 'path' | 'query' | 'body'; type: string; description: string; required: boolean; }
export interface Operation { name: string; description: string; method: string; path: string; params: Param[]; writes: boolean; enabled: boolean; }
export interface Instance {
	id?: string; kind: string; name: string; base_url: string; options: Record<string, unknown>; enabled: boolean;
	for_everyone: boolean; group_ids: string[]; description: string; credential_mode: 'user' | 'shared';
	has_shared_credentials?: boolean; shared_credentials?: Record<string, string>;
}

const f = (key: string, label: string, secret = false): Field => ({ key, label, secret, required: true, help: '', default: '' });

export const CUSTOM_AUTH: Record<string, { label: string; fields: Field[] }> = {
	none: { label: 'No authentication', fields: [] },
	bearer: { label: 'Bearer token', fields: [f('token', 'Access token', true)] },
	header: { label: 'API key in a header', fields: [f('api_key', 'API key', true)] },
	query: { label: 'API key in the URL', fields: [f('api_key', 'API key', true)] },
	basic: { label: 'Username and password', fields: [f('username', 'Username'), f('password', 'Password', true)] }
};

export function credentialFields(kind: Kind | undefined, options: Record<string, unknown>): Field[] {
	if (!kind) return [];
	if (kind.custom) return CUSTOM_AUTH[(options.auth_type as string) || 'none']?.fields ?? [];
	if (kind.kind === 'mcp' && String(options.auth ?? 'token').trim().toLowerCase() === 'none') return [];
	return kind.credential_fields;
}

export interface AiProposal {
	source: string; model: string; warnings: string[]; test: { ok: boolean; detail: string } | null;
	name: string; description: string; base_url: string; credential_mode: 'user' | 'shared';
	options: Record<string, unknown>; enabled_count: number; total_count: number; report: ValidationReport | null;
	}

export interface CheckIssue { level: 'error' | 'warning' | 'fixed'; message: string; operation: string | null; }
export interface ValidationReport {
	ok: boolean;
	issues: CheckIssue[];
	model: { ok: boolean; model: string; detail: string } | null;
	connection: { ok: boolean; detail: string } | null;
	smoke: { operation: string; name: string; ok: boolean; detail: string }[];
	options: Record<string, unknown>;
}
