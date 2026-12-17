# Noise as a template, with a messaging app as the use case

Study note for stage B. Nothing here is implemented or claimed. It records how the Noise Protocol Framework could shape our handshake, and where an app like WhatsApp fits our model and where it does not.

## Noise in brief

The Noise Protocol Framework (Trevor Perrin) describes handshakes as short, named patterns. Each pattern fixes who sends which key in which message, and its properties follow from that: forward secrecy, identity hiding, resistance to key-compromise impersonation. A protocol is fixed by its name, so there is no negotiation to downgrade. Pre-shared keys can be mixed in (the psk modifiers), so that an attacker has to break both the public-key part and the pre-shared key. WireGuard uses one such pattern. WhatsApp's security whitepaper describes Noise Pipes for the connection between the app and its servers, beside the Signal Protocol for end-to-end encryption between users.

Classic Noise is built on Diffie–Hellman over elliptic curves, which is neither post-quantum nor allowed by our rules. Published work replaces the Diffie–Hellman steps with key encapsulation (post-quantum Noise and WireGuard variants), and the patterns have been analysed with protocol verification tools. Those are the starting points for B step 3: keep a pattern's shape and properties, and put our own LWE key exchange where the Diffie–Hellman steps were.

## The use case: an app and its own server

Our model today (A) is a channel between parties who share a key once, over a channel no attacker can read or change. An app with its own server fits when that sharing really happens off the network: for example a hospital or company messenger whose phones are enrolled at the IT desk, devices set up on site, or a server that shows the key as a QR code on its own screen.

How a message would travel, in Noise terms a one-way pattern with a known recipient key and a pre-shared key mixed in:

1. **Enrolment, in person.** The device and the server share a pre-shared key, and the device pins a short fingerprint of the server's public matrix.
2. **Keys ahead of time.** Each side publishes a batch of one-time public keys, each tagged with its own slice of the pre-shared key. The other side fetches them when idle, so their size (147 kB each) never delays sending.
3. **Sending.** The sender seals one envelope to one fetched key. One message, no round trip: the recipient's key is already known and checked.
4. **Receiving.** The recipient checks format, rate limit and outer tag before any lattice work, decodes, checks the inner tag, and wipes the one-time key.

Both directions work the same way, since each side is a receiver for the other.

Every device gets its own pre-shared key, never one key copied to all of them. A lost or stolen phone then exposes only its own key: the server retires that one, and the other devices carry on. The server, which holds every device's key, becomes the place to protect most.

What this would give, under our stated assumptions: message contents that a recorder cannot read later, even with a quantum computer, as long as LWE holds and the pre-shared key was never exposed; authenticity of every key and envelope through the one-time tags; and one-time keys that are wiped after use. What it would not give: hidden metadata (who talks when, and roughly how much), a defence once a device or its key is compromised, or a handshake with anyone not enrolled.

## Example: a chatbot inside a hospital

A generic example, with no real system meant. A hospital runs a chatbot for its staff, with the server and the AI model inside its own network, and the app on phones enrolled at the IT desk. Each question travels as one envelope to a one-time key the app fetched earlier; each answer comes back the same way to a key the server fetched from the app. Someone recording the hospital's network today could not read the conversations later, even with a quantum computer, under the assumptions above.

The limit is the endpoint: the chatbot's server and model read every message in plain text, because they have to answer it. The channel protects the conversation on the way, not from whoever runs the chatbot. That is why the server and the model would have to run inside the hospital. A setting like this would also need data-protection approval and outside review of the cryptography first; until then, no real patient data.

## Two people who meet

The same model fits end-to-end encryption between two users who meet once. Messaging apps already let users scan each other's QR code to verify a contact. In our model that scan would carry the pre-shared key itself, giving that pair a channel that resists recording now and decrypting later, independent of the server.

## Where a WhatsApp-scale app does not fit yet

A public app registers its devices over the network, so a pre-shared key cannot reach them off the network. That is outside model A. It needs stage B: signatures for authenticating keys, the Fujisaki–Okamoto transform, and an interactive pattern (an XX- or IK-shaped handshake with LWE in place of Diffie–Hellman), each with its own proof before any claim. Size would matter there too: a pattern that sends a 147 kB key inside the handshake costs several network round trips on a new connection, so keys fetched ahead of time, and the envelope-size options in the README's open questions, belong to the design from the start.

## For B

- Consider a long-term key delivered once at the in-person enrolment (a K-style pattern), made reusable with the Fujisaki–Okamoto transform, so that a conversation sends only a ciphertext of a few kilobytes instead of a 147 kB key. Post-quantum WireGuard follows the same idea: a large static key stored once, small messages per handshake. The cost is that past messages then depend on that key staying secret; regular re-keying, or the pre-shared pad planned for version 6, would limit it.
- Choose the Noise pattern first, then design our KEM steps into it.
- Mix the pre-shared key in so that an attacker must break both parts, never either.
- Fix one pattern per protocol name; refuse rather than fall back.
- Reuse existing formal analyses of the pattern where they apply.
