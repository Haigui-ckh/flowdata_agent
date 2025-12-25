import uuid

def generate_id(prefix: str = "node") -> str:
    """Generate a unique ID with a prefix."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}"
