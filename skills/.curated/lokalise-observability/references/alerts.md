# Alert rules

The time ranges and limits below are starting points. Replace them after a week of real data.

```yaml
groups:
  - name: lokalise
    rules:
      - alert: LokaliseRateLimited
        expr: increase(lokalise_api_requests_total{status="429"}[10m]) > 0
        for: 5m
        annotations:
          summary: Lokalise is refusing requests because there are too many
      - alert: LokaliseApiErrors
        expr: increase(lokalise_api_requests_total{status=~"5..|unknown"}[15m]) > 3
        annotations:
          summary: Lokalise calls are failing. Check status.lokalise.com
      - alert: LokaliseTokenRefused
        expr: increase(lokalise_api_requests_total{status=~"400|401|403"}[15m]) > 0
        annotations:
          summary: Lokalise refused a request. Check the token and its access
      - alert: LokaliseCollectorStale
        expr: time() - lokalise_collect_last_success_seconds > 1800
        annotations:
          summary: Lokalise progress figures are more than 30 minutes old
      - alert: LokaliseTranslationStalled
        expr: lokalise_words_to_do > 0 and changes(lokalise_words_to_do[2d]) == 0
        for: 1h
        labels:
          team: localization
        annotations:
          summary: '{{ $labels.language }} has words left and no change in two days'
```

Send `LokaliseTranslationStalled` to the people who manage translation. Send the others to the
on-call engineer.

`increase()` counts events in the range. `rate()` gives events per second, so a rule such as
`rate(...[1h]) > 3` means more than 10,800 errors in an hour.
