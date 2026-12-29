# Public documentation snapshot

Recheck the linked network page after 30 days. Flag older data as stale. Live availability, authenticated URL templates, plan limits and archive coverage are unknown. Use an explicit public WebSocket URL where listed. Otherwise confirm the exact URL in the console.

| Network | Environment | Family | EVM chain ID | Transport | Public HTTPS | Documented reads | Reviewed |
|---|---|---|---|---|---|---|---|
| [Base RPC endpoint](https://onfinality.io/en/networks/base) (`base`) | mainnet | evm | 8453 | http | https://base.api.onfinality.io/public | eth_blockNumber, eth_chainId | 2026-12-17 |
| [Base Sepolia RPC endpoint](https://onfinality.io/en/networks/base-sepolia) (`base-sepolia`) | testnet | evm | 84532 | http | https://base-sepolia.api.onfinality.io/public | eth_blockNumber, eth_chainId | 2026-12-17 |
| [Ethereum RPC endpoint](https://onfinality.io/en/networks/eth) (`eth`) | mainnet | evm | 1 | http, ws | https://eth.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getBalance, eth_getLogs | 2026-12-17 |
| [Arbitrum RPC endpoint](https://onfinality.io/en/networks/arbitrum) (`arbitrum`) | mainnet | evm | 42161 | http, ws | https://arbitrum.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getLogs | 2026-12-17 |
| [Optimism RPC endpoint](https://onfinality.io/en/networks/optimism) (`optimism`) | mainnet | evm | 10 | http, ws | https://optimism.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getLogs | 2026-12-17 |
| [BNB Smart Chain RPC endpoint](https://onfinality.io/en/networks/bnb) (`bnb`) | mainnet | evm | 56 | http, ws | https://bnb.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getBalance, eth_getLogs | 2026-12-28 |
| [Polygon RPC endpoint](https://onfinality.io/en/networks/polygon) (`polygon`) | mainnet | evm | 137 | http, ws | https://polygon.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getLogs | 2026-12-28 |
| [Polygon Amoy RPC endpoint](https://onfinality.io/en/networks/polygon-amoy) (`polygon-amoy`) | testnet | evm | 80002 | http, ws | https://polygon-amoy.api.onfinality.io/public | eth_blockNumber | 2026-12-28 |
| [Monad RPC endpoint](https://onfinality.io/en/networks/monad-mainnet) (`monad-mainnet`) | mainnet | evm | 143 | http, ws | https://monad-mainnet.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getBalance, eth_getLogs | 2026-12-17 |
| [Monad Testnet RPC endpoint](https://onfinality.io/en/networks/monad-testnet) (`monad-testnet`) | testnet | evm | 10143 | http, ws | https://monad-testnet.api.onfinality.io/public | eth_blockNumber | 2026-12-17 |
| [Kaia RPC endpoint](https://onfinality.io/en/networks/klaytn) (`klaytn`) | mainnet | evm | 8217 | http, ws | https://klaytn.api.onfinality.io/public | eth_blockNumber, eth_chainId | 2026-12-17 |
| [Bittensor RPC endpoint](https://onfinality.io/en/networks/bittensor-finney) (`bittensor-finney`) | mainnet | substrate | n/a | http, ws | https://bittensor-finney.api.onfinality.io/public | chain_getFinalizedHead, chain_getBlock | 2026-12-17 |
| [Gnosis RPC endpoint](https://onfinality.io/en/networks/gnosis) (`gnosis`) | mainnet | evm | 100 | http | https://gnosis.api.onfinality.io/public | eth_blockNumber, eth_chainId, eth_getBalance | 2026-12-28 |
| [BSC Testnet RPC endpoint](https://onfinality.io/en/networks/bnb-testnet) (`bnb-testnet`) | testnet | evm | 97 | http, ws | https://bnb-testnet.api.onfinality.io/public | eth_blockNumber | 2026-12-28 |
| [peaq RPC endpoint](https://onfinality.io/en/networks/peaq) (`peaq`) | mainnet | substrate | 3338 | http, ws | https://peaq.api.onfinality.io/public | eth_chainId, chain_getBlock, chain_getBlockHash | 2026-12-28 |
| [Dymension RPC endpoint](https://onfinality.io/en/networks/dymension) (`dymension`) | mainnet | cosmos | 1100 | http, ws | https://dymension.api.onfinality.io/public | eth_chainId, eth_blockNumber | 2026-12-28 |
| [Polkadot RPC endpoint](https://onfinality.io/en/networks/polkadot) (`polkadot`) | mainnet | substrate | n/a | http, ws | https://polkadot.api.onfinality.io/public | system_chain, system_health, chain_getFinalizedHead, chain_getBlock | 2026-12-28 |
| [Solana RPC endpoint](https://onfinality.io/en/networks/solana) (`solana`) | mainnet | solana | n/a | http, ws | https://solana.api.onfinality.io/public | getHealth, getBalance, getAccountInfo, getTransaction | 2026-12-17 |

bnb public WebSocket: `wss://bnb.api.onfinality.io/public-ws`

polygon public WebSocket: `wss://polygon.api.onfinality.io/public-ws`

polygon-amoy public WebSocket: `wss://polygon-amoy.api.onfinality.io/public-ws`

bittensor-finney public WebSocket: `wss://bittensor-finney.api.onfinality.io/public-ws`

bnb-testnet public WebSocket: `wss://bnb-testnet.api.onfinality.io/public-ws`

peaq public WebSocket: `wss://peaq.api.onfinality.io/public-ws`

dymension public WebSocket: `wss://dymension.api.onfinality.io/public-ws`

polkadot public WebSocket: `wss://polkadot.api.onfinality.io/public-ws`

Hub ID `dymension_1100-1` · CometBFT `https://dymension.api.onfinality.io/tendermint/public` · REST `https://dymension.api.onfinality.io/rest/public`

## Read parameter examples

Use these restricted parameter shapes with the corresponding network above.

- [eth_blockNumber](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex latest block number
- [eth_chainId](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[]` → hex chain ID
- [eth_getBalance](https://ethereum.org/en/developers/docs/apis/json-rpc/) `["20-byte hex address","block tag or hex quantity"]` → hex wei quantity
- [eth_getLogs](https://ethereum.org/en/developers/docs/apis/json-rpc/) `[{"address":"20-byte hex address","topics":["32-byte event topic"],"fromBlock":"hex quantity","toBlock":"hex quantity"}]` → array of logs, inclusive range
- [chain_getFinalizedHead](https://polkadot.js.org/docs/substrate/rpc/#chain) `[]` → 32-byte finalized block hash
- [chain_getBlock](https://polkadot.js.org/docs/substrate/rpc/#chain) `[]` → nullable signed block at best head. Pass one 32-byte hash to select a specific block.
- [chain_getBlockHash](https://polkadot.js.org/docs/substrate/rpc/#chain) `[0]` → genesis block hash at height zero
- [system_chain](https://polkadot.js.org/docs/substrate/rpc/#system) `[]` → network name
- [system_health](https://polkadot.js.org/docs/substrate/rpc/#system) `[]` → peer count, syncing flag and peer expectation
- [getHealth](https://solana.com/docs/rpc/http/gethealth) `[]` → ok or RPC error
- [getBalance](https://solana.com/docs/rpc/http/getbalance) `["base58 public key",{"commitment":"finalized"}]` → context.slot and value in lamports
- [getAccountInfo](https://solana.com/docs/rpc/http/getaccountinfo) `["base58 public key",{"commitment":"finalized","encoding":"base64"}]` → context.slot and nullable account value
- [getTransaction](https://solana.com/docs/rpc/http/gettransaction) `["base58 signature",{"commitment":"confirmed","encoding":"json","maxSupportedTransactionVersion":0}]` → nullable transaction including slot and nullable meta

[OnFinality](https://onfinality.io/en) · [Sign up](https://app.onfinality.io/) · [Connect](https://documentation.onfinality.io/support/connect-to-a-blockchain-rpc-endpoint) · [Response units](https://documentation.onfinality.io/support/response-units) · [Pricing](https://onfinality.io/en/pricing/rpc)
