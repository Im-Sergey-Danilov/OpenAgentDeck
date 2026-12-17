// Navigation item type shared by settings and admin side navigation.
import type { Component } from 'svelte';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export interface NavItem { id: string; label: string; icon: Component<any>; }
