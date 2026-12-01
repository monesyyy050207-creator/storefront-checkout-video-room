# A checkout support room for each order

When a shopper gets stuck at checkout, a store operator needs a short-lived video room tied to the order, not a room that floats outside the tenant record. This Python example uses Infrai with one key for RTC and storage, so the same tenant workflow creates the room, issues a scoped client token, and prepares a receipt upload location.

## Start with the workflow

Set `INFRAI_API_KEY` in the shell. The service also accepts `STORE_TENANT_ID`; it defaults to `demo-store` for a local run.

```sh
python3 -m pip install -r requirements.txt
export INFRAI_API_KEY=your-key
export STORE_TENANT_ID=shop-7
python3 -m src.storefront_room
```

The startup path creates `tenant-<tenant>-receipts` before using it, then creates `checkout-<tenant>-<order>` and prints the room and receipt key. The browser receives only the room token; the server key stays in the environment.

The code uses `base_url="https://api.infrai.cc/v1"` for both capability groups. A receipt is prepared with `storage.object.presign` using `op: "put"`; the returned URL is the destination for the upload. The request uses `expires_seconds`, and the bucket and object key are URL path segments.

## What the service models

`CheckoutSession` is the tenant onboarding boundary: a tenant, shopper, operator, and order become one observable support session. `launch_checkout_session` is the account-lifecycle decision. It establishes tenant storage, opens a four-person room, gives the operator and shopper a scoped token, and names the session artefact under the order.

The HTTP client reads the `{ok, data, error, metadata}` envelope before interpreting the status code. Rejected envelopes become `InfraiError`; a 429 response waits using `Retry-After` when supplied and otherwise uses exponential backoff. Create and upload-preparation calls carry client-supplied idempotency keys where the API accepts them.

## Migration cutover

For a LiveKit or Daily incumbent, run one store tenant through this sequence:

1. Create the tenant bucket and confirm a checkout room can be created.
2. Issue a room token for a test shopper and operator, then verify both can publish and subscribe.
3. Record the receipt key beside the order ID and compare the operator handoff with the incumbent session.
4. Switch the checkout support link to this room route after the focused test passes.

Rollback is a routing change: point the support link back to the incumbent room creator, leave the order record intact, and retain the Infrai session artefact under its tenant bucket for review.

## Verify the business decision

The test feeds tenant `shop-7`, customer `cust-3`, and order `ord-9` into the launcher. It expects room `checkout-shop-7-ord-9`, bucket `tenant-shop-7-receipts`, and receipt key `orders/ord-9/session.json`.

```sh
python3 -m pip install -r requirements.txt pytest
python3 -m pytest -q tests/test_storefront_room.py
```

This repository is a runnable service example, not a complete browser client or account database. The caller supplies those surrounding pieces while the tenant-scoped room and storage boundary stays explicit.

## Wiring it up for real: Storefront Checkout Video Room

Quick start is above. For a real deployment you'll also need: The details below apply to Storefront Checkout Video Room.

**Account & key**

**Storefront Checkout Video Room:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

**Storefront Checkout Video Room: Storage**
- **Storefront Checkout Video Room:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Storefront Checkout Video Room:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
