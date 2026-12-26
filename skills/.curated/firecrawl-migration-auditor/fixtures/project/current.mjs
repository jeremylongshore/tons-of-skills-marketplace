// SYNTHETIC fixture: already on v2, so nothing here is a finding.
import { Firecrawl } from "firecrawl";
const firecrawl = new Firecrawl({ apiKey: process.env.FIRECRAWL_API_KEY });
export const doc = await firecrawl.scrape("https://docs.example.com", { formats: ["markdown"] });
export const job = await firecrawl.startCrawl("https://docs.example.com", { limit: 50, sitemap: "skip" });
