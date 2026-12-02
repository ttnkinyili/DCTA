"""
Gate 3 (D1): Canonical Evidence Schema for Multi-Dataset ZTA Evaluation.
"""

from dataclasses import dataclass, asdict
from typing import Optional, Dict, Any


@dataclass
class CanonicalEvidenceRecord:
    dataset_id: str
    source_file: str
    source_record_id: str
    source_environment: str
    entity_id: Optional[str]
    entity_type: str
    session_id: Optional[str]
    event_timestamp: Optional[float]
    feature_available_timestamp: Optional[float]
    event_type: str
    trust_domain: str  # Network, Data, Device, App, Identity
    indicator_name: str
    raw_value: Optional[float]
    normalized_value: Optional[float]
    uncertainty_meta: Dict[str, Any]
    evidence_age: Optional[float]
    missingness_reason: Optional[str]
    ground_truth_label: int  # 0 = benign, 1 = attack/compromise
    label_source: str
    policy_context_source: str
    record_provenance: str
    scenario_id: str
    run_id: int
    dataset_partition: str  # train, calibration, test

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
