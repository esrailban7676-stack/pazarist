/**
 * Pazarist Bilinçli Komşu Profili API İstemcisi
 */
import { apiFetch } from "./client.js";

export async function getMyNeighborSummary() {
  const res = await apiFetch("/api/v1/profile/me/neighbor-summary", {
    method: "GET",
    auth: true,
  });
  return res.data;
}
