/** Pazarist Ustanın Hikâyesi kartı. */
import { createEl, resolveMediaUrl } from "../api/client.js";

/** @param {Record<string, any>} story @param {{ showStore?: boolean, actions?: Node[] }} [opts] */
export function createStoryCard(story, { showStore = false, actions = [] } = {}) {
  return createEl("article", {
    className: "story-card",
    children: [
      story.image_url ? createEl("img", { attrs: { src: resolveMediaUrl(story.image_url), alt: story.title, loading: "lazy", decoding: "async" } }) : null,
      createEl("h3", { text: story.title }),
      showStore && story.store_slug
        ? createEl("a", { text: story.store_name, attrs: { href: `./magaza.html?slug=${encodeURIComponent(story.store_slug)}&tab=stories` } })
        : null,
      createEl("p", { className: "pre-line", text: story.story_text }),
      story.years_of_craft ? createEl("p", { children: [createEl("strong", { text: `${story.years_of_craft} yıldır bu işte` })] }) : null,
      story.care_tip ? createEl("p", { className: "story-tip", text: `Ustadan öğüt: ${story.care_tip}` }) : null,
      story.product_id && story.product_name
        ? createEl("a", { text: story.product_name, attrs: { href: `./urun.html?id=${encodeURIComponent(story.product_id)}` } })
        : null,
      actions.length ? createEl("div", { className: "cluster", children: actions }) : null,
    ],
  });
}
