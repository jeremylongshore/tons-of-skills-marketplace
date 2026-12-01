# Error Handling Reference

| Error | Cause | Solution |
|-------|-------|----------|
| `429 Too Many Requests` | Rate limit exceeded | Implement client-side sampling |
| `Quota exhausted` | Event volume too high | Enable inbound filters and reduce sample rates |
| `Critical errors missed` | Sampling, filters or delivery failures | Inspect the drop stage and review critical-path fixtures; hooks cannot restore earlier drops or force ingestion |
| `Billing spike` | Sudden traffic increase | Set up spend alerts and rate limits |

---
*[Tons of Skills](https://tonsofskills.com) by [Intent Solutions](https://intentsolutions.io) | [jeremylongshore.com](https://jeremylongshore.com)*
