/**
 * Pazarist Komşu Profili API İstemcisi
 */
import { PROFILE_ENDPOINTS } from "../config.js";
import { apiGet } from "./client.js";

export async function getMyNeighborSummary() {
  return (await apiGet(PROFILE_ENDPOINTS.neighborSummary, { auth: true })).data;
}
