"""Storefront checkout support sessions backed by Infrai."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import requests


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1", session: Any = requests):
        self.key = key
        self.base_url = base_url.rstrip("/")
        self.session = session

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        for attempt in range(3):
            response = self.session.request(
                method=method,
                url=f"{self.base_url}{path}",
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                json=body,
            )
            envelope = response.json()
            if response.status_code == 429:
                delay = response.headers.get("Retry-After")
                time.sleep(float(delay) if delay else 2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
            return envelope
        raise InfraiError("RATE_LIMITED", {}, 429)

    def create_bucket(self, name: str) -> dict[str, Any]:
        return self.request("POST", "/storage/bucket/create", {"name": name})

    def delete_bucket(self, name: str) -> dict[str, Any]:
        return self.request("DELETE", f"/storage/bucket/delete/{name}")

    def create_room(self, name: str, max_participants: int) -> dict[str, Any]:
        return self.request("POST", "/rtc/room/create", {
            "name": name, "max_participants": max_participants,
            "empty_timeout_s": 900, "region": "auto",
            "idempotency_key": f"room:{name}",
        })

    def issue_room_token(self, room: str, identity: str, display_name: str) -> dict[str, Any]:
        return self.request("POST", "/rtc/token/issue", {
            "room": room, "identity": identity, "display_name": display_name,
            "ttl_s": 1800, "can_publish": True, "can_subscribe": True,
        })

    def presign_receipt(self, bucket: str, key: str) -> dict[str, Any]:
        return self.request("POST", f"/storage/object/presign/{bucket}/{key}", {
            "op": "put", "expires_seconds": 900, "content_type": "application/json",
            "idempotency_key": f"receipt:{bucket}:{key}",
        })


@dataclass(frozen=True)
class CheckoutSession:
    tenant_id: str
    customer_id: str
    operator_name: str
    order_id: str


@dataclass(frozen=True)
class RoomLaunch:
    room_name: str
    bucket_name: str
    token: str
    receipt_key: str
    operator_token: str


def launch_checkout_session(client: InfraiClient, session: CheckoutSession) -> RoomLaunch:
    """Prepare one support room and its receipt location for a tenant."""
    bucket = f"tenant-{session.tenant_id}-receipts"
    client.create_bucket(bucket)
    room = f"checkout-{session.tenant_id}-{session.order_id}"
    room_result = client.create_room(room, max_participants=4)
    token_result = client.issue_room_token(room, session.customer_id, session.customer_id)
    operator_token_result = client.issue_room_token(
        room, f"operator:{session.operator_name}", session.operator_name
    )
    receipt_key = f"orders/{session.order_id}/session.json"
    client.presign_receipt(bucket, receipt_key)
    room_data = room_result["data"]
    token_data = token_result["data"]
    return RoomLaunch(
        room_data.get("name", room), bucket, token_data["token"], receipt_key,
        operator_token_result["data"]["token"],
    )


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    tenant = os.environ.get("STORE_TENANT_ID", "demo-store")
    base_url="https://api.infrai.cc/v1"
    client = InfraiClient(key, base_url=base_url)
    checkout = CheckoutSession(
        tenant_id=tenant, customer_id="customer-42", operator_name="Store operator", order_id="order-1001"
    )
    result = launch_checkout_session(client, checkout)
    print(f"room={result.room_name} bucket={result.bucket_name} receipt={result.receipt_key}")


if __name__ == "__main__":
    main()
