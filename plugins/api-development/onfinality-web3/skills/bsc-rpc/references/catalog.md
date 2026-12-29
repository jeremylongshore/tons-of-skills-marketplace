# Public documentation snapshot

Recheck the linked network page after 30 days. Flag older data as stale. Live availability, authenticated URL templates, plan limits and archive coverage are unknown. Use an explicit public WebSocket URL where listed. Otherwise confirm the exact URL in the console.

| Network | Environment | Family | EVM chain ID | Transport | Public HTTPS | Documented reads | Reviewed |
|---|---|---|---|---|---|---|---|
| [BNB Smart Chain RPC endpoint](https://onfinality.io/en/networks/bnb) (`bnb`) | mainnet | evm | 56 | http, ws | https://bnb.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getBalance, eth_getLogs | 2026-12-28 |
| [BSC Testnet RPC endpoint](https://onfinality.io/en/networks/bnb-testnet) (`bnb-testnet`) | testnet | evm | 97 | http, ws | https://bnb-testnet.api.onfinality.io/public | eth_blockNumber | 2026-12-28 |

bnb public WebSocket: `wss://bnb.api.onfinality.io/public-ws`

bnb-testnet public WebSocket: `wss://bnb-testnet.api.onfinality.io/public-ws`

## Read parameter examples

Use these restricted parameter shapes with the corresponding network above.

- [eth_blockNumber](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex latest block number
- [eth_chainId](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex chain ID
- [eth_getBalance](https://ethereum.org/en/developers/docs/apis/json-rpc/) `["20-byte hex address","block tag or hex quantity"]` → hex wei quantity
- [eth_getLogs](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[{"address":"20-byte hex address","topics":["32-byte event topic"],"fromBlock":"hex quantity","toBlock":"hex quantity"}]` → array of logs, inclusive range

[OnFinality](https://onfinality.io/en) · [Sign up](https://app.onfinality.io/) · [Connect](https://documentation.onfinality.io/support/connect-to-a-blockchain-rpc-endpoint) · [Response units](https://documentation.onfinality.io/support/response-units) · [Pricing](https://onfinality.io/en/pricing/rpc)
