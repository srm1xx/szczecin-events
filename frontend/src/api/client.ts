export type Health = {
  status: "ok" | "degraded";
  database: "ok" | "unavailable";
  pgvector: string | null;
};

export async function getHealth(): Promise<Health> {
  const response = await fetch("/api/health");
  if (!response.ok && response.status !== 503) {
    throw new Error(`Health check failed: ${response.status}`);
  }
  return response.json();
}
