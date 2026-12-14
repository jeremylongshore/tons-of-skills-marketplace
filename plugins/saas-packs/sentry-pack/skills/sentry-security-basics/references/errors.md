# Error Handling Reference

| Error | Cause | Solution |
|-------|-------|----------|
| `PII in events` | Collection or explicit paths insufficiently controlled | Check installed-version controls and each producer with synthetic intercepted tests; server scrubbing does not prove no transmission |
| `DSN exposed in repo` | Hardcoded value | Move to environment variable immediately |
| `Unauthorized API access` | Token too permissive | Create scoped tokens with minimal permissions |
| `Audit log gaps` | Access, retention or coverage unknown | Record the gap and obtain authorized evidence; absence is not proof of no changes |
| `Erasure request` | Resource scope or authority incomplete | Hold destructive operations, review shared-issue collateral and minimum permissions, and keep case acceptance distinct from operation status |

---
*[Tons of Skills](https://tonsofskills.com) by [Intent Solutions](https://intentsolutions.io) | [jeremylongshore.com](https://jeremylongshore.com)*
