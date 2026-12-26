# Fixture and adapter example

The outer structure below comes from the MCP specification: a tool result has a `content` list and
may set `isError`. What TwinMind puts inside the text is not documented, so record it yourself.

`fixtures/fetch.json`, with invented content:

```json
{
  "content": [
    {
      "type": "text",
      "text": "Pine Street Bakery weekly sync\nAda: The oven repair is booked for Tuesday.\nSam: I will send the supplier list."
    }
  ]
}
```

`twinmind-adapter.mjs`:

```javascript
export function readText(result) {
  if (result?.isError) throw new Error('TwinMind returned an error result');
  const parts = (result?.content ?? []).filter((item) => item.type === 'text');
  if (parts.length === 0) throw new Error('TwinMind returned no text');
  return parts.map((item) => item.text).join('\n');
}
```

`twinmind-adapter.test.mjs`:

```javascript
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

import { readText } from './twinmind-adapter.mjs';

const fixture = JSON.parse(await readFile(new URL('./fixtures/fetch.json', import.meta.url)));

test('reads the text of a fetched memory', () => {
  assert.match(readText(fixture), /oven repair/);
});

test('reports an error result instead of using it as a transcript', () => {
  assert.throws(() => readText({ isError: true, content: [{ type: 'text', text: 'denied' }] }));
});

test('reports an empty result', () => {
  assert.throws(() => readText({ content: [] }), /no text/);
});
```

Error messages here leave out the returned text, because it can contain private conversation.
