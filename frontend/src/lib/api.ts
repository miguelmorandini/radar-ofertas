import type {
  BasketItemInput,
  BasketOptimizeResponse,
  Offer,
  PipelineRun,
  ProductHistory,
  ProductSummary,
  ReviewQueueItem,
  Supermarket,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "/api/v1";

export const API_ROOT_URL = API_BASE_URL.endsWith("/api/v1")
  ? API_BASE_URL.slice(0, -"/api/v1".length)
  : API_BASE_URL;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    let message = `Erro ${res.status}`;
    try {
      const data = await res.json();
      if (data?.detail) message = String(data.detail);
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchSupermarkets(): Promise<Supermarket[]> {
  return request<Supermarket[]>("/supermarkets");
}

export async function fetchOffers(params?: {
  q?: string;
  category?: string;
  supermarket_id?: number;
  sort?: string;
  only_active?: boolean;
}): Promise<Offer[]> {
  const sp = new URLSearchParams();
  if (params?.q) sp.set("q", params.q);
  if (params?.category && params.category !== "all") sp.set("category", params.category);
  if (params?.supermarket_id) sp.set("supermarket_id", String(params.supermarket_id));
  if (params?.sort) sp.set("sort", params.sort);
  if (params?.only_active !== undefined) sp.set("only_active", String(params.only_active));
  const qs = sp.toString();
  return request<Offer[]>(`/offers${qs ? `?${qs}` : ""}`);
}

export async function fetchProducts(params?: {
  q?: string;
  category?: string;
}): Promise<ProductSummary[]> {
  const sp = new URLSearchParams();
  if (params?.q) sp.set("q", params.q);
  if (params?.category && params.category !== "all") sp.set("category", params.category);
  const qs = sp.toString();
  return request<ProductSummary[]>(`/products${qs ? `?${qs}` : ""}`);
}

export async function fetchProductHistory(productId: number): Promise<ProductHistory> {
  return request<ProductHistory>(`/products/${productId}/history`);
}

export async function optimizeBasketApi(
  items: BasketItemInput[],
  includeClubPrices: boolean
): Promise<BasketOptimizeResponse> {
  return request<BasketOptimizeResponse>("/basket/optimize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ items, include_club_prices: includeClubPrices }),
  });
}

// --- Admin endpoints ---

export async function adminLogin(username: string, password: string): Promise<string> {
  const data = await request<{ access_token: string }>("/admin/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  return data.access_token;
}

export async function fetchReviewQueue(token: string): Promise<ReviewQueueItem[]> {
  return request<ReviewQueueItem[]>("/admin/review-queue", {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export async function resolveReviewItem(
  token: string,
  offerId: number,
  payload: {
    action: "approve_suggested" | "link_product" | "create_new_product" | "reject";
    target_product_id?: number;
    canonical_name?: string;
  }
): Promise<void> {
  await request(`/admin/review-queue/${offerId}/resolve`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  });
}

export async function createSupermarket(
  token: string,
  payload: {
    name: string;
    city: string;
    instagram_handle?: string;
    facebook_page?: string;
    website_url?: string;
  }
): Promise<Supermarket> {
  return request<Supermarket>("/admin/supermarkets", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(payload),
  });
}

export async function fetchPipelineRuns(token: string): Promise<PipelineRun[]> {
  return request<PipelineRun[]>("/admin/pipeline/runs", {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export async function triggerPipelineRun(token: string): Promise<PipelineRun> {
  return request<PipelineRun>("/admin/pipeline/run?trigger_type=manual", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export async function uploadFlyerManual(
  token: string,
  supermarketId: number,
  files: File[],
  caption?: string
): Promise<PipelineRun> {
  const form = new FormData();
  form.append("supermarket_id", String(supermarketId));
  if (caption) form.append("caption", caption);
  for (const file of files) {
    form.append("files", file);
  }
  const res = await fetch(`${API_BASE_URL}/admin/flyers/upload`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data?.detail || `Erro ${res.status}`);
  }
  return res.json() as Promise<PipelineRun>;
}

export async function clearDemoData(
  token: string,
  scope: "synthetic_history" | "all_offers"
): Promise<{ scope: string; deleted_offers: number; deleted_flyers: number; deleted_products: number }> {
  return request(`/admin/maintenance/clear-demo?scope=${scope}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}
