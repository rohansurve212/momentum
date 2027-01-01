"""The decision policy (spec 003). Pure: no I/O and no clock reads."""

from app.schemas.policy import PolicyDecision, PolicyInputs

# Every change to a rule, an input or a reason code bumps this.
POLICY_VERSION = "0.1.0"


def decide(inputs: PolicyInputs) -> PolicyDecision:
    """What the today view should offer. First matching rule wins."""
    raise NotImplementedError


def inputs_hash(inputs: PolicyInputs) -> str:
    """Lowercase hex SHA-256 of the inputs as canonical JSON."""
    raise NotImplementedError
