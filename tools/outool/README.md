# OpenHVAC OuTool

Research branch for the legacy Ouflex. Python 3.9+ standard library. The network client supports reads only. Treat all local output as confidential. Store it outside the checkout.

From the repository root, an SDK example with an explicit authorized device address is

```python
from tools.outool import Client
from tools.outool.backup import backup

client = Client("192.0.2.10")  # replace the documentation address
print(client.discover())
print(client.listdir("/ftp/files"))
print(client.read(851968, 77))
backup(client, "/private/path/new-snapshot")
```

Discovery resolves the two RPC service ports on one supplied IPv4 host using TCP portmapper GETPORT v2. It does not scan subnets or authenticate device identity. Use only on a trusted isolated network. Open a new client or call discover again after service changes.

## Evidence and limits

**VERIFIED on a legacy 2.3.3 controller**. The device and platform ports changed during testing. The same Python client rediscovered both services. Device 9 listed directories. Device 5 returned version and two descriptor files matching earlier FTP copies byte for byte. Platform 4 read scalar properties and indexed menu rows. The SDK preserves raw enum numbers. Type 29 does not imply a binary switch.

**VERIFIED locally**. The captured application XML has 18 applications, 211 primitives and 2,092 pins. The 1,279 distinct nonzero referenced IDs all match file records or directory entries. A partial catalogue has 1,444 unique IDs including 1,261 packed records. The 178-file subset excludes user and network configuration. One process object failed strict parsing. A local menu label edit reversed to exactly the original bytes. File hashes detect accidental changes only. No full restore, live label change or persistent write was validated.

**EXPERIMENTAL**. Record offsets, menu semantics, draft parameter serialization and local XML edits apply to the observed layouts. Drafts cannot be sent by this client. Rebinding checks the previous object, class and pin metadata only. It cannot certify control behaviour. Never deploy a draft as a controller image.

**RESEARCH**. A prior description write appeared restored through an immediate read. The stored file still contained the test value joined to two subsequent field headers. After service recovery the description was no longer empty. No device writes were made in this investigation. Persistent effects of indexed writes remain unknown. Object list retrieval was followed by a connection loss and refused platform connections. This operation is excluded from the SDK. Use the directory and application inventory. Hardware isolation alone does not establish a safe rollback.

See [protocol and compiler notes](RESEARCH.md).
