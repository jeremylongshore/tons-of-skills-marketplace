import {pathToFileURL} from 'node:url'
const hex = n => '0x'+n.toString(16)
export async function readPages(rpc, from, to, save) {
  if (typeof from!=='bigint'||typeof to!=='bigint'||from<0n||to<from||to-from>=1000n)
    throw Error('Expected 1–1000 blocks')
  if (BigInt(await rpc('eth_chainId',[]))!==1n) throw Error('Wrong chain')
  for(let start=from; start<=to; start+=100n){
    const end=start+99n>to?to:start+99n
    const logs=await rpc('eth_getLogs',[{
      address:'0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48',
      topics:['0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'],
      fromBlock:hex(start),toBlock:hex(end)
    }])
    if(!Array.isArray(logs)) throw Error('Invalid log result')
    await save(start,end,logs)
  }
}
async function rpc(method,params){
  const res=await fetch('https://eth.api.onfinality.io/public',{
    method:'POST',headers:{'content-type':'application/json'},redirect:'error',
    body:JSON.stringify({jsonrpc:'2.0',id:1,method,params}),signal:AbortSignal.timeout(10000)
  })
  if(!res.ok) throw Error('HTTP '+res.status)
  const data=await res.json()
  if(data.error||data.id!==1||data.jsonrpc!=='2.0') throw Error('RPC failed')
  if(method!=='eth_getLogs' && !/^0x[0-9a-f]+$/i.test(data.result)) throw Error('Invalid quantity')
  return data.result
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const head=BigInt(await rpc('eth_blockNumber',[]))
  await readPages(rpc,head-4n,head,(from,to,logs)=>console.log(from,to,logs.length))
}
