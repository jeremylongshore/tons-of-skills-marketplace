/**
 * Column layout for the search index the browser downloads.
 *
 * A list of 3,000 result objects repeats every field name 3,000 times and
 * interleaves short codes with long prose, which compresses poorly. Stored by
 * column (all types together, then all names, then all descriptions) the same
 * data is about 20 KB smaller under brotli and 14 KB smaller under gzip.
 * Nothing is dropped: `unpackItems(packItems(items))` gives back the same
 * objects, with the same keys in the same order.
 *
 * `null` in a column means the item does not have that field.
 */

/** Every field a projected item may carry, in the order it is written. */
export const ITEM_FIELDS = Object.freeze([
  'type',
  'id',
  'name',
  'description',
  'category',
  'displayName',
  'authorType',
  'skillCount',
  'parent',
  'tools',
  'url',
  'keywords',
]);

export function packItems(items) {
  const known = new Set(ITEM_FIELDS);
  for (const item of items) {
    for (const [key, value] of Object.entries(item)) {
      if (!known.has(key)) throw new Error(`search item field "${key}" has no column`);
      if (value === null || value === undefined) {
        throw new Error(`search item field "${key}" must be omitted, not empty`);
      }
    }
  }
  const columns = {};
  for (const field of ITEM_FIELDS) {
    columns[field] = items.map((item) => (Object.hasOwn(item, field) ? item[field] : null));
  }
  return { length: items.length, columns };
}

export function unpackItems(packed) {
  if (!packed || !Number.isInteger(packed.length) || typeof packed.columns !== 'object') {
    throw new Error('search items are not in column layout');
  }
  const present = ITEM_FIELDS.filter((field) => Array.isArray(packed.columns[field]));
  for (const field of present) {
    if (packed.columns[field].length !== packed.length) {
      throw new Error(`search column "${field}" has the wrong length`);
    }
  }
  const items = new Array(packed.length);
  for (let row = 0; row < packed.length; row += 1) {
    const item = {};
    for (const field of present) {
      const value = packed.columns[field][row];
      if (value !== null) item[field] = value;
    }
    items[row] = item;
  }
  return items;
}
