# Public documentation snapshot

Recheck the linked network page after 30 days. Flag older data as stale. Live availability, authenticated URL templates, plan limits and archive coverage are unknown. Use an explicit public WebSocket URL where listed. Otherwise confirm the exact URL in the console.

| Network | Environment | Family | EVM chain ID | Transport | Public HTTPS | Documented reads | Reviewed |
|---|---|---|---|---|---|---|---|
| [Dymension RPC endpoint](https://onfinality.io/en/networks/dymension) (`dymension`) | mainnet | cosmos | 1100 | http, ws | https://dymension.api.onfinality.io/public | eth_chainId, eth_blockNumber | 2026-12-28 |

dymension public WebSocket: `wss://dymension.api.onfinality.io/public-ws`

Hub ID `dymension_1100-1` · CometBFT `https://dymension.api.onfinality.io/tendermint/public` · REST `https://dymension.api.onfinality.io/rest/public`

## Read parameter examples

Use these restricted parameter shapes with the corresponding network above.

- [eth_chainId](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex chain ID
- [eth_blockNumber](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex latest block number

[OnFinality](https://onfinality.io/en) · [Sign up](https://app.onfinality.io/) · [Connect](https://documentation.onfinality.io/support/connect-to-a-blockchain-rpc-endpoint) · [Response units](https://documentation.onfinality.io/support/response-units) · [Pricing](https://onfinality.io/en/pricing/rpc)
