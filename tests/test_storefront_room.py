from src.storefront_room import CheckoutSession, launch_checkout_session


class FakeClient:
    def __init__(self):
        self.calls = []

    def create_bucket(self, name):
        self.calls.append(("bucket", name))
        return {"ok": True, "data": {}}

    def create_room(self, name, max_participants):
        self.calls.append(("room", name, max_participants))
        return {"ok": True, "data": {"name": name}}

    def issue_room_token(self, room, identity, display_name):
        self.calls.append(("token", room, identity, display_name))
        return {"ok": True, "data": {"token": f"token:{identity}"}}

    def presign_receipt(self, bucket, key):
        self.calls.append(("receipt", bucket, key))
        return {"ok": True, "data": {"url": "https://storage.example/put"}}


def test_checkout_session_uses_tenant_room_and_receipt_scope():
    client = FakeClient()
    result = launch_checkout_session(client, CheckoutSession("shop-7", "cust-3", "Mina", "ord-9"))

    assert result.room_name == "checkout-shop-7-ord-9"
    assert result.bucket_name == "tenant-shop-7-receipts"
    assert result.receipt_key == "orders/ord-9/session.json"
    assert client.calls[0] == ("bucket", "tenant-shop-7-receipts")
    assert client.calls[1][2] == 4
    assert client.calls[2:4] == [
        ("token", "checkout-shop-7-ord-9", "cust-3", "cust-3"),
        ("token", "checkout-shop-7-ord-9", "operator:Mina", "Mina"),
    ]
    assert result.token == "token:cust-3"
    assert result.operator_token == "token:operator:Mina"
