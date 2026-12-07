export const DAILY_CAP = 9000;     // free allowance is 10,000 Neurons/day; 1,000 kept as margin for estimate error
const key = (now: Date) => `neurons:${now.toISOString().slice(0, 10)}`;

export async function spent(kv: KVNamespace, now: Date): Promise<number> {
  return Number((await kv.get(key(now))) ?? "0");
}

export async function addSpend(kv: KVNamespace, n: number, now: Date): Promise<void> {
  const k = key(now);
  await kv.put(k, String(Number((await kv.get(k)) ?? "0") + n), { expirationTtl: 2 * 86400 });
}
