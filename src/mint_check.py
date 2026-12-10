"""Read current Solana mint and freeze authorities in one mainnet RPC batch."""
import base64
from datetime import datetime, timezone
import json
import struct
import urllib.request

from .data_source import NoRedirect

RPC_ENDPOINT = "https://solana-rpc.publicnode.com"
ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


EXTENSION_NAMES = dict(enumerate((
    "TransferFeeConfig", "TransferFeeAmount", "MintCloseAuthority", "ConfidentialTransferMint",
    "ConfidentialTransferAccount", "DefaultAccountState", "ImmutableOwner", "MemoTransfer",
    "NonTransferable", "InterestBearingConfig", "CpiGuard", "PermanentDelegate",
    "NonTransferableAccount", "TransferHook", "TransferHookAccount", "ConfidentialTransferFeeConfig",
    "ConfidentialTransferFeeAmount", "MetadataPointer", "TokenMetadata", "GroupPointer",
    "TokenGroup", "GroupMemberPointer", "TokenGroupMember", "ScaledUiAmountConfig",
    "PausableConfig", "PermissionedBurn",
), start=1))
RISK_EXTENSIONS = {"PermanentDelegate", "TransferHook", "TransferFeeConfig",
                   "DefaultAccountState", "MintCloseAuthority"}


def extension_labels(row):
    return ", ".join(name + (" (risk-relevant)" if name in RISK_EXTENSIONS else "")
                     for name in row.get("extensions", ()))


def authority_label(row, field):
    if row["status"] == "unknown":
        return f"unknown ({row['reason']})"
    if row[field] == "present":
        return f"present: {row[field + '_address']}"
    return row[field]


def _extensions(data):
    # Mainnet extended mints pad the mint to 165 bytes before the account type.
    padded = len(data) >= 166 and data[82:165] == bytes(83) and data[165] == 1
    offset = 166 if padded else 83
    names = []
    while offset + 4 <= len(data):
        kind, size = struct.unpack_from("<HH", data, offset)
        offset += 4 + size
        if offset > len(data) or (kind == 0 and size == 0):
            break
        names.append(EXTENSION_NAMES.get(kind, f"Extension({kind})"))
    return names


def base58_encode(data):
    number = int.from_bytes(data, "big")
    digits = []
    while number:
        number, digit = divmod(number, 58)
        digits.append(ALPHABET[digit])
    zeros = len(data) - len(data.lstrip(b"\0"))
    return "1" * zeros + "".join(reversed(digits))


def parse_mint_account(data: bytes):
    if len(data) < 82:
        raise ValueError("truncated mint")
    if data[45] != 1:
        raise ValueError("mint is not initialized")
    result = {"supply": struct.unpack_from("<Q", data, 36)[0], "decimals": data[44],
              "is_initialized": True, "extended": len(data) > 82, "extensions": _extensions(data)}
    for field, offset in (("mint_authority", 0), ("freeze_authority", 46)):
        tag = struct.unpack_from("<I", data, offset)[0]
        if tag not in (0, 1):
            raise ValueError("invalid authority tag")
        result[field] = "present" if tag else "revoked"
        result[field + "_address"] = base58_encode(data[offset+4:offset+36]) if tag else None
    return result


def _rpc(mints):
    body = {"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
            "params": [mints, {"encoding": "base64"}]}
    request = urllib.request.Request(RPC_ENDPOINT, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=15) as response:
        return json.load(response)


def fetch_mint_checks(mints):
    mints = list(mints)
    checked_at = datetime.now(timezone.utc).isoformat()
    rows = [dict(mint=mint, status="unknown", mint_authority=None, mint_authority_address=None,
                 freeze_authority=None, freeze_authority_address=None, slot=None,
                 checked_at=checked_at) for mint in mints]
    if not rows:
        return rows
    try:
        result = _rpc(mints)["result"]
        slot = result["context"]["slot"]
        accounts = result["value"]
        if (type(slot) is not int or slot < 0 or not isinstance(accounts, list)
                or len(accounts) != len(rows)):
            raise ValueError("invalid batch")
    except Exception as exc:
        for row in rows:
            row["reason"] = f"RPC failure: {type(exc).__name__}"
        return rows

    for row, account in zip(rows, accounts):
        row["slot"] = slot
        if account is None:
            row["reason"] = "account missing"
            continue
        try:
            payload, encoding = account["data"]
            if encoding != "base64":
                raise ValueError("unexpected encoding")
            parsed = parse_mint_account(base64.b64decode(payload, validate=True))
            row.update(parsed, status="ok")
        except Exception:
            row["reason"] = "invalid mint account"
    return rows
