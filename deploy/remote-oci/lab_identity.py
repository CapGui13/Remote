"""Strict registration-only filter for the disposable lab; not a general protobuf proxy."""

def varint(data, pos):
    value = 0
    for shift in range(0, 64, 7):
        if pos >= len(data):
            raise ValueError("truncated varint")
        b = data[pos]
        pos += 1
        value |= (b & 127) << shift
        if b < 128:
            return value, pos
    raise ValueError("oversized varint")

def parse(data):
    result = {}
    pos = 0
    while pos < len(data):
        tag, pos = varint(data, pos)
        number, wire = tag >> 3, tag & 7
        if not number or number in result:
            raise ValueError("duplicate or invalid field")
        if wire == 2:
            length, pos = varint(data, pos)
            if pos + length > len(data):
                raise ValueError("truncated field")
            value = data[pos:pos + length]
            pos += length
        elif wire == 0:
            value, pos = varint(data, pos)
        else:
            raise ValueError("unsupported field")
        result[number] = value
    return result

def registration_allowed(data, peer):
    """Allow only the enrolled peer's RegisterPeer/RegisterPk messages.
    No old-ID change, unknown field, relay request, or duplicate field.
    """
    if not isinstance(peer, bytes) or not 6 <= len(peer) <= 64:
        return False
    if not 0 < len(data) <= 1024:
        return False
    try:
        outer = parse(data)
        if len(outer) != 1:
            return False
        kind, payload = next(iter(outer.items()))
        if kind not in (6, 15) or not isinstance(payload, bytes):
            return False
        fields = parse(payload)
        if fields.get(1) != peer:
            return False
        if kind == 6:
            return set(fields) <= {1, 2} and isinstance(fields.get(2, 0), int)
        return (set(fields) == {1, 2, 3}
                and isinstance(fields[2], bytes) and 0 < len(fields[2]) <= 64
                and isinstance(fields[3], bytes) and len(fields[3]) == 32)
    except ValueError:
        return False
