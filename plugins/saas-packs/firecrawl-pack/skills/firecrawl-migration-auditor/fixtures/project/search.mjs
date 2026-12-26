// SYNTHETIC fixture. This comment mentions https://api.firecrawl.dev/v1/map and must be ignored.
export const res = await fetch("https://api.firecrawl.dev/v1/search", {
  method: "POST",
  body: JSON.stringify({ query: "battery makers" }),
});
export const usage = await fetch("https://api.firecrawl.dev/v1/team/credit-usage");
