// Internationalization loader for English and Tamil
const dicts = {};
let currentLang = localStorage.getItem("medicare_lang") || "en";

export async function loadLocales() {
  if (!dicts.en) {
    const [enRes, taRes] = await Promise.all([
      fetch("/src/locales/en.json"),
      fetch("/src/locales/ta.json"),
    ]);
    dicts.en = await enRes.json();
    dicts.ta = await taRes.json();
  }
}

export function getLang() {
  return currentLang;
}

export function setLang(lang) {
  currentLang = lang === "ta" ? "ta" : "en";
  localStorage.setItem("medicare_lang", currentLang);
  document.documentElement.lang = currentLang;
}

export function t(path, fallback = "") {
  const dict = dicts[currentLang] || dicts.en || {};
  const parts = path.split(".");
  let node = dict;
  for (const part of parts) {
    if (node && typeof node === "object" && part in node) {
      node = node[part];
    } else {
      node = null;
      break;
    }
  }
  if (typeof node === "string") return node;

  // Fallback to English
  let enNode = dicts.en || {};
  for (const part of parts) {
    if (enNode && typeof enNode === "object" && part in enNode) {
      enNode = enNode[part];
    } else {
      enNode = null;
      break;
    }
  }
  return typeof enNode === "string" ? enNode : fallback || path;
}
