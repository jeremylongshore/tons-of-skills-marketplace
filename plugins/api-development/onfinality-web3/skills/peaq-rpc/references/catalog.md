# Public documentation snapshot

Recheck the linked network page after 30 days. Flag older data as stale. Live availability, authenticated URL templates, plan limits and archive coverage are unknown. Use an explicit public WebSocket URL where listed. Otherwise confirm the exact URL in the console.

| Network | Environment | Family | EVM chain ID | Transport | Public HTTPS | Documented reads | Reviewed |
|---|---|---|---|---|---|---|---|
| [peaq RPC endpoint](https://onfinality.io/en/networks/peaq) (`peaq`) | mainnet | substrate | 3338 | http, ws | https://peaq.api.onfinality.io/public | eth_chainId, chain_getBlock, chain_getBlockHash | 2026-12-28 |

peaq public WebSocket: `wss://peaq.api.onfinality.io/public-ws`

## Read parameter examples

Use these restricted parameter shapes with the corresponding network above.

- [eth_chainId](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex chain ID
- [chain_getBlock](https://polkadot.js.org/docs/substrate/rpc/#chain) `[]` → nullable signed block at best head. Pass one 32-byte hash to select a specific block.
- [chain_getBlockHash](https://polkadot.js.org/docs/substrate/rpc/#chain) `[0]` → genesis block hash at height zero

[OnFinality](https://onfinality.io/en) · [Sign up](https://app.onfinality.io/) · [Connect](https://documentation.onfinality.io/support/connect-to-a-blockchain-rpc-endpoint) · [Response units](https://documentation.onfinality.io/support/response-units) · [Pricing](https://onfinality.io/en/pricing/rpc)
