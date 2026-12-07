/** 等级贴纸图片在 public/stickers/<key>.svg（key 如 lv02）；按 BASE_URL 拼，App 打包后路径也对。 */
export const stickerSrc = (key) => `${import.meta.env.BASE_URL}stickers/${key}.svg`
