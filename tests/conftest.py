import pytest
from ca_agent.parsing import RuleParser
from ca_agent.registry import InMemoryRegistry

DIVIDEND = (
    "Maple Leaf Rail Corp. (TSX: MAPL) announced that its Board of Directors has declared a quarterly "
    "dividend of $0.425 per common share, payable on February 1, 2027 to shareholders of record at the "
    "close of business on January 15, 2027."
)
SPLIT = (
    "Northern Lights Energy Inc. (TSX: NRTH) announced a 3-for-2 share split, effective February 10, 2027, "
    "for shareholders of record on January 20, 2027."
)
CONSOLIDATION = (
    "Atlantic Tide Shipping Inc. (TSXV: TIDE) will complete a 1-for-10 share consolidation effective "
    "March 1, 2027 for holders of record on February 15, 2027."
)
NAME_CHANGE = (
    "Prairie Harvest Foods Ltd. (TSX: PRRI) announced that it will change its name to Prairie Harvest Group Ltd. "
    "effective April 1, 2027. Holders of record on March 15, 2027 need take no action."
)


@pytest.fixture
def registry() -> InMemoryRegistry:
    return InMemoryRegistry()


@pytest.fixture
def parser() -> RuleParser:
    return RuleParser()
