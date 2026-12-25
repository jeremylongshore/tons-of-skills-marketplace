// SYNTHETIC fixture. Planted answers are in ground-truth.json.
import Exa from "exa-js";
import { apiKey } from "./settings.js";
const client = new Exa(apiKey);

export async function pages(urls) {
  /* livecrawl in a comment is not a finding */
  return client.getContents(urls, { livecrawl: "always", maxAgeHours: 1 });
}

export async function run(query) {
  await client.research.create({ instructions: query });
  return fetch("https://api.exa.ai/search", {
    method: "POST",
    headers: { "x-api-key": apiKey },
    body: JSON.stringify({ query, contents: { highlights: { highlightsPerUrl: 2 } } }),
  });
}
