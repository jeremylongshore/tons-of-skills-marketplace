# Polygon, Monad and Kaia

Use the exact HTTPS URL from the [catalog](catalog.md). These are viem 2 chain exports. Confirm the chain ID even when two networks share a native token symbol.

| Target | OnFinality key | viem export | Decimal | Hex | Native token |
|---|---|---|---:|---|---|
| [Polygon RPC endpoint](https://onfinality.io/en/networks/polygon) | polygon | polygon | 137 | 0x89 | POL |
| [Polygon Amoy RPC](https://onfinality.io/en/networks/polygon-amoy) | polygon-amoy | polygonAmoy | 80002 | 0x13882 | POL |
| [Monad RPC endpoint](https://onfinality.io/en/networks/monad-mainnet) | monad-mainnet | monad | 143 | 0x8f | MON |
| [Monad Testnet RPC](https://onfinality.io/en/networks/monad-testnet) | monad-testnet | monadTestnet | 10143 | 0x279f | MON |
| [Kaia RPC endpoint](https://onfinality.io/en/networks/klaytn) | klaytn | kaia | 8217 | 0x2019 | KAIA |

For Polygon zkEVM or Kaia testnet, verify a separate endpoint. Kaia retains the klaytn hostname. Never replace it with kaia. Testnets can expose a different method set. If eth_chainId is unavailable, stop until identity is independently confirmed.

Run this Node ESM smoke check with viem installed and an authorized public endpoint. Change the chain export and URL together for another row. An unsupported method or mismatch stops the read.

```js
import {createPublicClient, http} from 'viem'
import {kaia} from 'viem/chains'
const client = createPublicClient({
  chain: kaia,
  transport: http('https://klaytn.api.onfinality.io/public', {retryCount: 0, timeout: 10000})
})
if (await client.getChainId() !== kaia.id) throw Error('Wrong chain')
console.log((await client.getBlockNumber()).toString())
```

For logs, verify method support and choose a contract deployed on the selected network. The bundled Ethereum reader checks chain ID 1 and uses an Ethereum token address. Do not reuse its address on these chains.
