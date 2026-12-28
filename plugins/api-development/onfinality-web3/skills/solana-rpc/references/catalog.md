# Public documentation snapshot

Recheck the linked network page after 30 days. Flag older data as stale. Live availability, authenticated URL templates, plan limits and archive coverage are unknown. Use an explicit public WebSocket URL where listed. Otherwise confirm the exact URL in the console.

| Network | Environment | Family | EVM chain ID | Transport | Public HTTPS | Documented reads | Reviewed |
|---|---|---|---|---|---|---|---|
| [Solana RPC endpoint](https://onfinality.io/en/networks/solana) (`solana`) | mainnet | solana | n/a | http, ws | https://solana.api.onfinality.io/public | getHealth, getBalance, getAccountInfo, getTransaction | 2026-12-17 |

## Read parameter examples

Use these restricted parameter shapes with the corresponding network above.

- [getHealth](https://solana.com/docs/rpc/http/gethealth) `[]` → ok or RPC error
- [getBalance](https://solana.com/docs/rpc/http/getbalance) `["base58 public key",{"commitment":"finalized"}]` → context.slot and value in lamports
- [getAccountInfo](https://solana.com/docs/rpc/http/getaccountinfo) `["base58 public key",{"commitment":"finalized","encoding":"base64"}]` → context.slot and nullable account value
- [getTransaction](https://solana.com/docs/rpc/http/gettransaction) `["base58 signature",{"commitment":"confirmed","encoding":"json","maxSupportedTransactionVersion":0}]` → nullable transaction including slot and nullable meta

[OnFinality](https://onfinality.io/en) · [Sign up](https://app.onfinality.io/) · [Connect](https://documentation.onfinality.io/support/connect-to-a-blockchain-rpc-endpoint) · [Response units](https://documentation.onfinality.io/support/response-units) · [Pricing](https://onfinality.io/en/pricing/rpc)
