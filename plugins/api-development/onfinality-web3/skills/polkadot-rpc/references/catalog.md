# Public documentation snapshot

Recheck the linked network page after 30 days. Flag older data as stale. Live availability, authenticated URL templates, plan limits and archive coverage are unknown. Use an explicit public WebSocket URL where listed. Otherwise confirm the exact URL in the console.

| Network | Environment | Family | EVM chain ID | Transport | Public HTTPS | Documented reads | Reviewed |
|---|---|---|---|---|---|---|---|
| [Polkadot RPC endpoint](https://onfinality.io/en/networks/polkadot) (`polkadot`) | mainnet | substrate | n/a | http, ws | https://polkadot.api.onfinality.io/public | system_chain, system_health, chain_getFinalizedHead, chain_getBlock | 2026-12-28 |

polkadot public WebSocket: `wss://polkadot.api.onfinality.io/public-ws`

## Read parameter examples

Use these restricted parameter shapes with the corresponding network above.

- [system_chain](https://polkadot.js.org/docs/substrate/rpc/#system) `[]` → network name
- [system_health](https://polkadot.js.org/docs/substrate/rpc/#system) `[]` → peer count, syncing flag and peer expectation
- [chain_getFinalizedHead](https://polkadot.js.org/docs/substrate/rpc/#chain) `[]` → 32-byte finalized block hash
- [chain_getBlock](https://polkadot.js.org/docs/substrate/rpc/#chain) `[]` → nullable signed block at best head. Pass one 32-byte hash to select a specific block.

[OnFinality](https://onfinality.io/en) · [Sign up](https://app.onfinality.io/) · [Connect](https://documentation.onfinality.io/support/connect-to-a-blockchain-rpc-endpoint) · [Response units](https://documentation.onfinality.io/support/response-units) · [Pricing](https://onfinality.io/en/pricing/rpc)
