"""
Gate 2 Deliverable Generator:
1. Dataset Inventory & Provenance Manifest (JSON)
2. Machine-Readable Dataset x Trust-Domain x Scenario Coverage Matrix (CSV)
"""

import csv
import json
from pathlib import Path

OUT_DIR = Path("/Users/airm4/Desktop/DCTA/03_results")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MANIFEST = {
    "generated_at": "2026-11-30T14:58:00+03:00",
    "datasets": [
        {
            "dataset_id": "hikari2021",
            "name": "HIKARI-2021 (Encrypted Network Traffic)",
            "status": "ACQUIRED_AND_VERIFIED",
            "authoritative_ref": "Ferriyan et al. (2021), Applied Sciences 11(17):7868, DOI: 10.3390/app11177868",
            "source_url": "https://zenodo.org/api/records/5199540/files/ALLFLOWMETER_HIKARI2021.csv.zip/content",
            "local_file": "/Users/airm4/Desktop/DCTA/08_datasets/hikari2021/ALLFLOWMETER_HIKARI2021.csv",
            "sha256": "fddcf2a9fe496ed5a2306df4586f7029e2d4150b0fe7ad70337d5d63e61c645f",
            "rows": 555278,
            "columns": 88,
            "entity_id_field": "originh (2899 unique source IPs)",
            "timestamp_field": None,
            "temporal_support": "Session/flow-ordered only; no absolute epoch timestamps",
            "labels": {"benign_or_background": 517582, "attack": 37696},
            "attack_categories": ["Probing", "Bruteforce", "Bruteforce-XML", "XMRIGCC CryptoMiner"],
            "missing_values": 0,
            "duplicate_feature_rows": 25685,
            "eligibility": "ELIGIBLE_PRIMARY_STATIC_AND_SEQUENCE",
        },
        {
            "dataset_id": "ton_iot_network",
            "name": "TON_IoT Network Dataset (train_test_network)",
            "status": "ACQUIRED_AND_VERIFIED",
            "authoritative_ref": "Moustafa (2021), IEEE Access, DOI: 10.1109/ACCESS.2020.3022862",
            "source_url": "https://huggingface.co/datasets/codymlewis/TON_IoT_network/resolve/main/train_test_network.csv",
            "local_file": "/Users/airm4/Desktop/DCTA/08_datasets/ton_iot/train_test_network.csv",
            "sha256": "26ddc513552de36de6428b2e578efaed2b57504c716dfba847cc0109a64e1974",
            "rows": 211043,
            "columns": 44,
            "entity_id_field": "src_ip (51 unique hosts)",
            "timestamp_field": None,
            "temporal_support": "None (static flow records; unsuitable for longitudinal decay claims)",
            "labels": {"normal": 50000, "attack": 161043},
            "attack_categories": [
                "backdoor", "ddos", "dos", "injection", "password",
                "ransomware", "scanning", "xss", "mitm"
            ],
            "missing_values": 0,
            "duplicate_rows": 20569,
            "eligibility": "ELIGIBLE_PRIMARY_STATIC_FUSION",
        },
        {
            "dataset_id": "unsw_nb15_4",
            "name": "UNSW-NB15 Part 4 (Timestamped Argus/Bro Flows)",
            "status": "ACQUIRED_AND_VERIFIED",
            "authoritative_ref": "Moustafa & Slay (2015), MilCIS, DOI: 10.1109/milcis.2015.7348942",
            "source_url": "https://zenodo.org/api/records/10140548/files/UNSW-NB15_4.csv/content",
            "local_file": "/Users/airm4/Desktop/DCTA/08_datasets/unsw_nb15/UNSW-NB15_4.csv",
            "sha256": "cdf563692d51d405541dd659ddcdad9fa01f001f05fe9fc4b67f00ca12fbc96a",
            "rows": 440044,
            "columns": 49,
            "entity_id_field": "srcip (38 unique hosts)",
            "timestamp_field": "Stime, Ltime (Unix epoch seconds; span 12,084s = 3.36h)",
            "temporal_support": "FULL_LONGITUDINAL_EPOCH_BINNING (10s, 30s, 60s, 300s)",
            "labels": {"normal": 351150, "attack": 88894},
            "attack_categories": [
                "Generic", "Exploits", "Fuzzers", "DoS", "Reconnaissance",
                "Analysis", "Backdoor", "Shellcode", "Worms"
            ],
            "quality_notes": "attack_cat contains leading/trailing whitespace requiring .str.strip()",
            "eligibility": "ELIGIBLE_PRIMARY_LONGITUDINAL_AND_STATIC",
        },
        {
            "dataset_id": "edge_iiotset_test",
            "name": "Edge-IIoTset (Preprocessed IoT/IIoT Test Split)",
            "status": "ACQUIRED_AND_VERIFIED",
            "authoritative_ref": "Ferrag et al. (2022), IEEE Access, DOI: 10.1109/ACCESS.2022.3165809",
            "source_url": "https://huggingface.co/datasets/RonaldoMPF/Edge-IIoTset/resolve/main/test.csv",
            "local_file": "/Users/airm4/Desktop/DCTA/08_datasets/edge_iiotset/test.csv",
            "sha256": "d1a0b5429fe092d415e5d042b08ed54360103a12798e46f39aed1f915cb65eef",
            "rows": 381935,
            "columns": 97,
            "entity_id_field": None,
            "timestamp_field": None,
            "temporal_support": "None",
            "labels": {"normal": 272973, "attack": 108962},
            "quality_notes": "Lacks entity IDs and timestamps; contains one-hot HTTP payload shortcut features",
            "eligibility": "AUXILIARY_STATIC_IOT_ONLY (shortcut columns excluded)",
        },
        {
            "dataset_id": "lanl_2015",
            "name": "LANL Multi-Source Cyber Security Events (2015)",
            "status": "BLOCKED_NOT_ACQUIRED",
            "reason": "Direct HTTP download returned 404 on csr.lanl.gov/data/cyber1/redteam.txt.gz; requires interactive browser portal/license agreement",
            "eligibility": "UNAVAILABLE_IN_CURRENT_RUN",
        },
        {
            "dataset_id": "darpa_optc",
            "name": "DARPA Operationally Transparent Cyber (OpTC)",
            "status": "EXCLUDED_INFEASIBLE",
            "reason": "Exceeds 1 TB raw eCAR JSON volume; infeasible for local workstation processing",
            "eligibility": "EXCLUDED_STORAGE_CONSTRAINT",
        },
        {
            "dataset_id": "cse_cic_ids2018",
            "name": "CSE-CIC-IDS2018",
            "status": "EXCLUDED_QUALITY",
            "reason": "Documented CICFlowMeter-V3 flow-termination and labeling defects (Engelen et al., 2021); superseded by HIKARI-2021 and UNSW-NB15",
            "eligibility": "EXCLUDED_DATA_QUALITY",
        },
    ],
}

with open(OUT_DIR / "dataset_provenance_manifest.json", "w") as f:
    json.dump(MANIFEST, f, indent=2)

# Coverage matrix: dataset x trust_domain x scenario
# Codes: D = Directly measured, R = Derived from recorded evidence,
#        T = Experimentally instrumented (testbed), S = Synthetically introduced, U = Unavailable
COVERAGE_ROWS = [
    # HIKARI-2021
    ("hikari2021", "Network", "corporate_office", "D", "flow_pkts_per_sec, flow_SYN_flag_count, flow_RST_flag_count, flow_iat.avg"),
    ("hikari2021", "Network", "remote_vpn", "R", "Encrypted HTTPS/TLS flows (originh, responp=443, fwd_pkts_tot, bwd_pkts_tot)"),
    ("hikari2021", "Network", "public_wifi", "U", "No 802.11/wireless telemetry"),
    ("hikari2021", "Network", "compromised", "D", "Label=1 (Probing, Bruteforce, Bruteforce-XML, XMRIGCC CryptoMiner)"),
    ("hikari2021", "Data", "all_applicable", "R", "payload_bytes_per_second, fwd_pkts_payload.avg, bwd_pkts_payload.avg, down_up_ratio"),
    ("hikari2021", "Application", "all_applicable", "R", "flow_duration, fwd_PSH_flag_count, bwd_PSH_flag_count, active.avg, idle.avg"),
    ("hikari2021", "Device", "all_applicable", "U", "No endpoint MDM/EDR or OS posture telemetry"),
    ("hikari2021", "Identity", "all_applicable", "U", "No user/IAM authentication telemetry"),

    # TON_IoT Network
    ("ton_iot_network", "Network", "corporate_office", "D", "proto, duration, src_bytes, dst_bytes, conn_state, missed_bytes"),
    ("ton_iot_network", "Network", "compromised", "D", "label=1 (backdoor, ddos, dos, injection, password, ransomware, scanning, xss, mitm)"),
    ("ton_iot_network", "Data", "all_applicable", "R", "ssl_established, ssl_resumed, ssl_version, missed_bytes"),
    ("ton_iot_network", "Application", "all_applicable", "R", "service, dns_rcode, dns_rejected, http_status_code, weird_notice"),
    ("ton_iot_network", "Device", "byod", "U", "No MDM/OS compliance in train_test_network.csv"),
    ("ton_iot_network", "Identity", "all_applicable", "U", "No IAM/user fields"),

    # UNSW-NB15_4
    ("unsw_nb15_4", "Network", "corporate_office", "D", "Stime, Ltime, dur, Sload, Dload, sloss, dloss, Sjit, Djit, tcprtt"),
    ("unsw_nb15_4", "Network", "compromised", "D", "Label=1 (Generic, Exploits, Fuzzers, DoS, Reconnaissance, Analysis, Backdoor, Shellcode, Worms)"),
    ("unsw_nb15_4", "Data", "all_applicable", "R", "sbytes, dbytes, smeansz, dmeansz, sloss, dloss"),
    ("unsw_nb15_4", "Application", "all_applicable", "R", "service, is_ftp_login, ct_ftp_cmd, ct_flw_http_mthd, trans_depth, ct_srv_src"),
    ("unsw_nb15_4", "Device", "all_applicable", "R", "sttl, dttl, swin, dwin (OS/TCP stack fingerprint proxy only)"),
    ("unsw_nb15_4", "Identity", "all_applicable", "U", "No IAM/user fields"),

    # Edge-IIoTset
    ("edge_iiotset_test", "Network", "byod", "R", "tcp.connection.rst, tcp.connection.syn, udp.time_delta, icmp.seq_le"),
    ("edge_iiotset_test", "Application", "compromised", "R", "mqtt.hdrflags, mbtcp.len, dns.retransmission (excluding HTTP shortcut strings)"),
    ("edge_iiotset_test", "Device", "all_applicable", "U", "No device posture"),
    ("edge_iiotset_test", "Identity", "all_applicable", "U", "No user/IAM"),

    # Controlled Testbed / Composite
    ("controlled_testbed_sim", "Identity", "untrusted_device_geofence", "S", "Synthetic/testbed context (no public dataset has IAM geofence + MDM)"),
    ("controlled_testbed_sim", "Device", "byod", "S", "Controlled multi-domain composition / testbed posture"),
]

with open(OUT_DIR / "dataset_coverage_matrix.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["dataset_id", "trust_domain", "scenario", "coverage_code", "supporting_fields"])
    w.writerows(COVERAGE_ROWS)

print("Wrote dataset_provenance_manifest.json and dataset_coverage_matrix.csv")
