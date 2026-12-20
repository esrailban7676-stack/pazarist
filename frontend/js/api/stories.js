/**
 * Pazarist Ustanın Hikâyesi / Zanaat Kartları API İstemcisi
 */
import { apiFetch, toQueryString } from "./client.js";

export async function createMyStory(payload) {
  const res = await apiFetch("/api/v1/stores/me/stories", {
    method: "POST",
    body: payload,
  });
  return res.data;
}

export async function listMyStories({ page = 1, limit = 20 } = {}) {
  const qs = toQueryString({ page, limit });
  return apiFetch(`/api/v1/stores/me/stories${qs}`, { auth: true });
}

export async function updateMyStory(storyId, payload) {
  const res = await apiFetch(`/api/v1/stores/me/stories/${storyId}`, {
    method: "PATCH",
    body: payload,
  });
  return res.data;
}

export async function deleteMyStory(storyId) {
  return apiFetch(`/api/v1/stores/me/stories/${storyId}`, {
    method: "DELETE",
  });
}

export async function uploadStoryImage(storyId, file) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await apiFetch(`/api/v1/stores/me/stories/${storyId}/image`, {
    method: "POST",
    body: formData,
  });
  return res.data;
}

export async function listPublicStoreStories(slug, { page = 1, limit = 20 } = {}) {
  const qs = toQueryString({ page, limit });
  return apiFetch(`/api/v1/stores/${encodeURIComponent(slug)}/stories${qs}`, {
    auth: false,
  });
}

export async function listFeaturedStories({ page = 1, limit = 6 } = {}) {
  const qs = toQueryString({ page, limit });
  return apiFetch(`/api/v1/stories/featured${qs}`, { auth: false });
}
