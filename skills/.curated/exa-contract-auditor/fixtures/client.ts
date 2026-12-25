// SYNTHETIC fixture. Planted answers are in ground-truth.json.
import Exa from "exa-js";

const client = new Exa(process.env.EXA_API_KEY);

export async function pages(urls: string[]) {
  /* livecrawl in a comment is not a finding */
  return client.getContents(urls, { livecrawl: "always", maxAgeHours: 1 });
}

export async function run(query: string) {
  await client.research.create({ instructions: query });
  return fetch("https://api.exa.ai/search", {
    method: "POST",
    headers: { "x-api-key": process.env.EXA_API_KEY! },
    body: JSON.stringify({ query, contents: { highlights: { highlightsPerUrl: 2 } } }),
  });
}
