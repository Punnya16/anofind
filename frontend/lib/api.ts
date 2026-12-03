const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api';

export async function api<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  const response = await fetch(`${API}${path}`, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(body.detail || 'Request failed');
  }
  const type = response.headers.get('content-type') || '';
  return (type.includes('application/json') ? response.json() : response.blob()) as Promise<T>;
}
