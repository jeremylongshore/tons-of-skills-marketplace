// Reading length, measured from the text a visitor actually reads. Nothing on
// the site may state a length that is typed by hand.

/** Adult silent reading speed for technical prose with code, words per minute. */
export const WORDS_PER_MINUTE = 220;

/**
 * Words in a Markdown or HTML body: tags, entities and Markdown punctuation
 * are not words; code is counted, because the reader reads it.
 * @param {string} body
 */
export function countWords(body) {
  const text = String(body ?? '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&[a-z#0-9]+;/gi, ' ');
  return (text.match(/[\p{L}\p{N}][\p{L}\p{N}'’._/-]*/gu) ?? []).length;
}

/** @param {number} words */
export function readingMinutes(words) {
  return Math.max(1, Math.round(words / WORDS_PER_MINUTE));
}
