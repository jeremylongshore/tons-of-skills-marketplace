# Error Handling Reference

| Error | Cause | Solution |
|-------|-------|----------|
| `Quota exceeded` | Unexpected traffic spike | Implement emergency rate limits |
| `Critical errors filtered` | Sampling, filters or delivery limits | Identify the drop stage; a keep decision in a later hook cannot recover an earlier drop |
| `Billing surprise` | No spend alerts | Configure spend notifications |
| `Data missing for debugging` | Sampling too aggressive | Increase rate for critical paths |

---
*[Tons of Skills](https://tonsofskills.com) by [Intent Solutions](https://intentsolutions.io) | [jeremylongshore.com](https://jeremylongshore.com)*
