"""design-fee-calculator: fee models and payment schedules for design, PMC and turnkey services."""
from .core import APPROVALS, FEE_MODELS, STAGE_LIBRARY, TRIGGERS, TYPES, calculate, ind, inr_in

__version__ = "0.1.0"
__all__ = ["APPROVALS", "FEE_MODELS", "STAGE_LIBRARY", "TRIGGERS", "TYPES", "calculate", "ind", "inr_in"]
