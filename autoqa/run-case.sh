#!/bin/bash
set -eu
# Demo only. Replace this body with the real single-case command.
echo "Running $1 on $(hostname)"
python3 -c 'import time,hashlib
end=time.monotonic()+0.5
while time.monotonic()<end:
    hashlib.sha256(b"smoke").digest()'
