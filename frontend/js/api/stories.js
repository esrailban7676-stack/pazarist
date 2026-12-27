/**
 * Pazarist Ustanın Hikâyesi API İstemcisi
 */
import { STORY_ENDPOINTS } from "../config.js";
import { apiDelete, apiGet, apiPatch, apiPost, buildQueryString } from "./client.js";

const AUTH = { auth: true };

export function listFeaturedStories(params = {}) {
  return apiGet(`${STORY_ENDPOINTS.featured}${buildQueryString(params)}`);
}

export function listPublicStoreStories(slug, params = {}) {
  return apiGet(`${STORY_ENDPOINTS.byStore(slug)}${buildQueryString(params)}`);
}

export function listMyStories(params = {}) {
  return apiGet(`${STORY_ENDPOINTS.mine}${buildQueryString(params)}`, AUTH);
}

export async function saveMyStory(storyId, input) {
  const res = storyId
    ? await apiPatch(STORY_ENDPOINTS.mineById(storyId), input, AUTH)
    : await apiPost(STORY_ENDPOINTS.mine, input, AUTH);
  return res.data;
}

export function deleteMyStory(storyId) {
  return apiDelete(STORY_ENDPOINTS.mineById(storyId), AUTH);
}

export function uploadStoryImage(storyId, file) {
  const form = new FormData();
  form.append("file", file);
  return apiPost(`${STORY_ENDPOINTS.mineById(storyId)}/image`, form, AUTH);
}
