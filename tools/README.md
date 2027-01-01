# Host-side offline transfer helper

`offline_transfer.py` is a standard-library Python 3 host tool for copying
user-provided assets to a **new folder** on an already mounted writable
volume, with SHA-256 read-back verification. It never replaces existing
files, does not scan for devices, and does not change console settings or
permissions.

```sh
python3 tools/offline_transfer.py ./my-assets /path/to/mounted/volume/new-assets
python3 -m unittest discover -s tools -p 'test_offline_transfer.py'
```

Select an ordinary folder of files you own. Keep the source stable during
the operation. On success, use the operating system's safe-eject feature
before removing the volume. A failed transfer can leave a newly created
destination containing `.kaihen-transfer-incomplete`; do not use that
folder, and retry with a new destination. The tool does not delete any
files or repair interrupted copies.

## Relationship to issue #88

The checked copy is a host-side building block and can be used with an
ordinary mounted SD card or any storage exposed through a supported USB
mass-storage interface. It does **not** make a Switch 2 expose a USB
volume, implement a device-side transport, or solve the interface failure
reported in #12. Direct cable transfer will require a supported device
interface and on-device testing before changing the console-side code.
