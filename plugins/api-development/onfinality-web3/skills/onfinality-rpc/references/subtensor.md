# Read a Finney subnet or TAO balance

Use the [Bittensor Python SDK source](https://github.com/opentensor/bittensor/blob/master/bittensor/core/subtensor.py) as a signature reference. Check the installed version and inspect Subtensor, get_balance and metagraph locally before running. Older releases may differ. The examples assume the synchronous context manager and a custom network URL. SDK calls can perform multiple reads.

With a public coldkey SS58 address in PUBLIC_SS58 and a decimal height from the finalized reader in BLOCK_HEIGHT, read the free balance. Preserve the integer in rao. Report stake separately. A hotkey identifies an operational key, so ask which account the user intends.

```python
import os
from bittensor.core.subtensor import Subtensor

height = int(os.environ["BLOCK_HEIGHT"])
with Subtensor(network="wss://bittensor-finney.api.onfinality.io/public-ws") as client:
    balance = client.get_balance(address=os.environ["PUBLIC_SS58"], block=height)
    print(height, str(balance.rao))
```

For one subnet, set NETUID to its numeric subnet ID. UID identifies a participant within that subnet. A UID can be reassigned, so compare hotkeys at a fixed block. Use lite mode for a summary. Check the SDK defaults for mechanism selection before comparing multiple mechanisms.

```python
import os
from bittensor.core.subtensor import Subtensor

height = int(os.environ["BLOCK_HEIGHT"])
netuid = int(os.environ["NETUID"])
with Subtensor(network="wss://bittensor-finney.api.onfinality.io/public-ws") as client:
    graph = client.metagraph(netuid=netuid, block=height, lite=True)
    print(height, netuid, len(graph.hotkeys))
```

Keep the block hash with the results. Confirm the network and historical state window before querying older blocks. Missing storage or a decoding failure leaves the answer unknown. Check the target runtime version, matching metadata and SDK release. Avoid scanning every subnet or silently switching providers.
