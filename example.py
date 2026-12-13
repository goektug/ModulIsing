"""One conversation with the Maxwell's Demon box, from start to finish.

Run once per machine:  python3 mdemon.py assess --profile demo     (measures this machine's randomness)
Then:                  python3 example.py
The first run generates the public matrix A from physical noise (about a minute) and saves it as public_A.npy.
"""
import os, shutil, sys
import numpy as np
import entropy
import maxwells_demon as md
from securemem import secure_array

# Apply this machine's calibration, as mdemon.py does before every command. Without it the library makes no secrets.
try:
    entropy.use_profile("demo")
except entropy.CalibrationError as e:
    sys.exit(f"{e}\nRun once first:  python3 mdemon.py assess --profile demo")

# 0. Demo housekeeping: start from a clean slate so the example can be run repeatedly.
for f in ("psk_maxwell.bin", "psk_sender.bin", "journal_maxwell.txt", "journal_sender.txt", "public_A.tag"):
    if os.path.exists(f):
        os.remove(f)

# 1. Meet once. In real use one side generates the secret and hands a copy
#    over in person. Here both copies live on one machine.
md.make_preshared("psk_maxwell.bin", conversations=100)
shutil.copy("psk_maxwell.bin", "psk_sender.bin")

# 2. The public matrix: Maxwell's Demon generates it once and tags it with the pre-shared setup key,
#    so nobody can later swap in a matrix with a hidden trapdoor.
psk_maxwell = md.PreShared("psk_maxwell.bin", "journal_maxwell.txt")
md.tag_public_matrix(md.public_matrix("public_A.npy", reuse=True), psk_maxwell, "public_A.tag")

psk_sender = md.PreShared("psk_sender.bin", "journal_sender.txt")
A_maxwell = md.load_public_matrix("public_A.npy", "public_A.tag", psk_maxwell)    # each side checks the tag
A_sender = md.load_public_matrix("public_A.npy", "public_A.tag", psk_sender)

maxwell = md.MaxwellsDemon(A_maxwell, psk_maxwell)
sender = md.Sender(A_sender, psk_sender)

# 3. Maxwell's Demon makes a one-time key for conversation 0 and publishes it.
public_key = maxwell.new_key(0)

# 4-7. The sender checks the key and seals a message. The message lives in locked memory.
text = "The critical circle sits at radius sqrt(2) - 1.".encode()
message, message_buf = secure_array(np.uint8, (len(text),))
message[:] = np.frombuffer(text, dtype=np.uint8)
envelope = sender.seal(public_key, message)
message_buf.wipe()

# 8-10. Maxwell's Demon checks, opens, delivers and forgets.
ok, opened = maxwell.open(envelope)
if ok:
    print("delivered:", bytes(opened.view(np.uint8, (opened.length,))).decode())   # printing makes a copy
    opened.wipe()
else:
    print("rejected")
print(f"public key {len(public_key):,} bytes, envelope {len(envelope):,} bytes")
