export async function apiRequest(path, options = {}) {
  // Keep the FastAPI session cookie on requests sent through Vite's /api proxy.
  const response = await fetch(`/api${path}`, {
    ...options,
    credentials: "include",
  });

  const result = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(result?.detail || `Request failed (${response.status})`);
  }

  return result;
}

export function getErrorMessage(error) {
  return error instanceof Error ? error.message : "Something went wrong";
}
