# Collector module

Save as `lokalise-metrics.mjs`. It needs `@lokalise/node-api` and `prom-client`.

```javascript
import { LokaliseApi } from '@lokalise/node-api';
import { Counter, Gauge, Histogram } from 'prom-client';

const requests = new Counter({
  name: 'lokalise_api_requests_total',
  help: 'Lokalise SDK calls by operation and HTTP status',
  labelNames: ['operation', 'status'],
});
const duration = new Histogram({
  name: 'lokalise_api_duration_seconds',
  help: 'Lokalise SDK call time',
  labelNames: ['operation'],
  buckets: [0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30],
});
const progress = new Gauge({
  name: 'lokalise_translation_progress_percent',
  help: 'Translation progress by language',
  labelNames: ['project', 'language'],
});
const wordsToDo = new Gauge({
  name: 'lokalise_words_to_do',
  help: 'Words left to translate by language',
  labelNames: ['project', 'language'],
});
const lastSuccess = new Gauge({
  name: 'lokalise_collect_last_success_seconds',
  help: 'Unix time of the last complete collection',
  labelNames: ['project'],
});

export async function tracked(operation, call) {
  const stop = duration.startTimer({ operation });
  try {
    const result = await call();
    requests.inc({ operation, status: 'ok' });
    return result;
  } catch (error) {
    // The SDK reports a dropped connection as status 500. The message is left out: it can be private.
    requests.inc({ operation, status: String(error.status ?? error.code ?? 'unknown') });
    throw error;
  } finally {
    stop();
  }
}

export async function collectProject(projectId, client) {
  const api = client ?? new LokaliseApi({ apiKey: process.env.LOKALISE_API_TOKEN });
  const project = await tracked('projects.get', () => api.projects().get(projectId));
  for (const language of project.statistics.languages) {
    const labels = { project: projectId, language: language.language_iso };
    progress.set(labels, language.progress);
    wordsToDo.set(labels, language.words_to_do);
  }
  lastSuccess.set({ project: projectId }, Date.now() / 1000);
}
```

Run `collectProject` on the project's existing schedule. Every five minutes is enough, because
translation progress moves slowly.

Keep `operation` to fixed names such as `projects.get`. Never use a key name, file name or URL as a
label: each new value creates a new time series.
