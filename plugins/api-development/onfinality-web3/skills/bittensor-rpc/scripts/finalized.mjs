import {pathToFileURL} from 'node:url'

export async function finalizedHead(request = fetch) {
  const signal = AbortSignal.timeout(10000)
  async function read(id, method, params) {
    const response = await request('https://bittensor-finney.api.onfinality.io/public', {
      method: 'POST', headers: {'content-type': 'application/json'},
      redirect: 'error', signal,
      body: JSON.stringify({jsonrpc: '2.0', id, method, params})
    })
    if (!response.ok) throw Error('HTTP ' + response.status)
    const data = await response.json()
    if (data?.jsonrpc !== '2.0' || data.id !== id || data.error) throw Error('RPC failed')
    return data.result
  }
  const hash = await read(1, 'chain_getFinalizedHead', [])
  if (typeof hash !== 'string' || !/^0x[\da-f]{64}$/i.test(hash)) throw Error('Invalid finalized hash')
  const block = await read(2, 'chain_getBlock', [hash])
  if (block === null) throw Error('Finalized block unavailable')
  const number = block?.block?.header?.number
  if (typeof number !== 'string' || !/^0x[\da-f]{1,16}$/i.test(number)) throw Error('Invalid block number')
  return {hash, height: BigInt(number).toString()}
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log(await finalizedHead())
}
