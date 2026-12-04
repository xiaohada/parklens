# Privacy policy — ParkLens

ParkLens runs locally on the Pi node that installs it. Uploaded frames are processed in memory and are not sent to a remote inference service.

What is stored:

- `data/orders.db` in the app's named volume: Pi payment IDs, amount, memo, transaction hash and a Pi UID when Pi sign-in is enabled.
- No uploaded image is written to persistent storage by the API.
- The install form writes `PI_API_KEY` to `.env` on the node. Pi Desktop controls access to that file.

What is sent off the node:

- With Pi sign-in enabled, the access token is sent to `https://api.minepi.com/v2/me` for verification.
- With payments enabled, payment IDs and transaction hashes are sent to `https://api.minepi.com/v2/payments/...`.
- The Pi SDK script is loaded from `https://sdk.minepi.com/pi-sdk.js` only when the dashboard is opened with `?piSdk=1`.

Who to contact: the publisher's Pi account listed on the SoloHost app page. To remove local data, uninstall the app; Pi Desktop removes the container and its named volume.

Demo images under `docs/` are synthetic and contain no real aerial footage or personal data.
