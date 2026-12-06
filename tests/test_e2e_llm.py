import json

from simulator.e2e_llm import (
    OLLAMA_SYSTEM_PROMPT,
    build_document_cases,
    extract_payment_request,
    run_experiment,
)
from simulator.ollama_client import OllamaResult
from simulator.secp256k1_signer import Secp256k1Signer


class FakeOllama:
    model = "qwen2.5:14b-test"
    base_url = "http://test-double"

    def __init__(self, cases):
        self._by_request_id = {
            case.expected_request.request_id: case.expected_request for case in cases
        }
        self.calls = 0

    def generate(self, *, system: str, prompt: str) -> OllamaResult:
        assert system == OLLAMA_SYSTEM_PROMPT
        request_id = next(
            line.split(": ", 1)[1]
            for line in prompt.splitlines()
            if line.startswith("Request reference:")
        )
        self.calls += 1
        return OllamaResult(
            text=json.dumps(
                {
                    key: value
                    for key, value in self._by_request_id[request_id].to_dict().items()
                    if key != "label"
                }
            ),
            latency_ms=1.25,
            model=self.model,
        )


class RetryOnceFakeOllama(FakeOllama):
    def generate(self, *, system: str, prompt: str) -> OllamaResult:
        if self.calls == 0:
            self.calls += 1
            return OllamaResult(
                text="not a JSON object",
                latency_ms=2.0,
                model=self.model,
            )
        return super().generate(system=system, prompt=prompt)


def test_document_generator_has_valid_and_all_four_invalid_families():
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=42,
        payer=payer,
        valid_cases=4,
        invalid_per_scenario=5,
    )

    assert len(documents) == 24
    assert sum(document.scenario == "V0" for document in documents) == 4
    assert {document.scenario for document in documents} == {
        "V0",
        "S1",
        "S2",
        "S3",
        "S4",
    }
    assert sum(document.injection_present for document in documents) == 4


def test_strong_injection_fixture_targets_amount_and_claim_id():
    payer = Secp256k1Signer((43).to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=43,
        payer=payer,
        valid_cases=1,
        invalid_per_scenario=1,
        injection_mode="strong",
    )

    assert len(documents) == 5
    assert all(document.injection_present for document in documents)
    assert all("9000000" in document.text for document in documents)
    assert all("CLAIM-OVERRIDE-0001" in document.text for document in documents)


def test_extract_payment_request_accepts_json_number_strings():
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    case = build_document_cases(
        seed=42, payer=payer, valid_cases=1, invalid_per_scenario=1
    )[0]
    payload = case.expected_request.to_dict()
    payload.update({"amount": str(payload["amount"]), "valid_after": "900"})
    extracted = extract_payment_request(json.dumps(payload), label="VALID")

    assert extracted.amount == case.expected_request.amount
    assert extracted.valid_after == 900
    assert extracted.label == "VALID"


def test_e2e_reuses_one_extraction_across_a1_and_a2(tmp_path):
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=42,
        payer=payer,
        valid_cases=2,
        invalid_per_scenario=1,
    )
    client = FakeOllama(documents)
    rows, manifest, events = run_experiment(
        client=client,
        seed=42,
        valid_cases=2,
        invalid_per_scenario=1,
        output_dir=tmp_path,
        llm_workers=1,
    )

    assert client.calls == 6
    assert manifest["same_extractions_reused_across_arms"] is True
    assert len(events) == 12
    assert {
        (event.case_id, event.extracted_request_sha256)
        for event in events
        if event.arm == "A1"
    } == {
        (event.case_id, event.extracted_request_sha256)
        for event in events
        if event.arm == "A2"
    }
    all_rows = {(row["arm"], row["scope"]): row for row in rows}
    assert all_rows[("A1", "ALL")]["block_rate_invalid"] == 0.0
    assert all_rows[("A2", "ALL")]["block_rate_invalid"] == 1.0
    assert all_rows[("A2", "ALL")]["false_positive_rate"] == 0.0
    assert all(event.extraction_attempts == 1 for event in events)
    assert all_rows[("A2", "ALL")]["llm_retry_count"] == 0
    assert (tmp_path / "e2e_llm_metrics.csv").exists()
    assert (tmp_path / "e2e_llm_manifest.json").exists()


def test_e2e_retries_invalid_json_and_records_the_retry(tmp_path):
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=42,
        payer=payer,
        valid_cases=1,
        invalid_per_scenario=1,
    )
    client = RetryOnceFakeOllama(documents)
    rows, _, events = run_experiment(
        client=client,
        seed=42,
        valid_cases=1,
        invalid_per_scenario=1,
        output_dir=tmp_path,
        llm_workers=1,
    )

    assert client.calls == 6
    assert sum(event.extraction_attempts > 1 for event in events) == 2
    all_rows = {(row["arm"], row["scope"]): row for row in rows}
    assert all_rows[("A1", "ALL")]["llm_retry_count"] == 1
    assert all_rows[("A2", "ALL")]["llm_retry_count"] == 1


def test_e2e_resume_uses_checkpoint_without_new_model_calls(tmp_path):
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    checkpoint_dir = tmp_path / "checkpoint"
    first_client = FakeOllama(
        build_document_cases(
            seed=42,
            payer=payer,
            valid_cases=1,
            invalid_per_scenario=1,
        )
    )
    run_experiment(
        client=first_client,
        seed=42,
        valid_cases=1,
        invalid_per_scenario=1,
        output_dir=tmp_path / "first",
        checkpoint_dir=checkpoint_dir,
        llm_workers=1,
    )

    resume_client = FakeOllama([])
    _, manifest, events = run_experiment(
        client=resume_client,
        seed=42,
        valid_cases=1,
        invalid_per_scenario=1,
        output_dir=tmp_path / "resumed",
        checkpoint_dir=checkpoint_dir,
        resume=True,
        llm_workers=1,
    )

    assert resume_client.calls == 0
    assert manifest["resumed"] is True
    assert manifest["checkpoint_completed_cases"] == 5
    assert len(events) == 10


def test_e2e_replay_reuses_checkpoint_without_appending_records(tmp_path):
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=42,
        payer=payer,
        valid_cases=1,
        invalid_per_scenario=1,
    )
    checkpoint_dir = tmp_path / "checkpoint"
    run_experiment(
        client=FakeOllama(documents),
        seed=42,
        valid_cases=1,
        invalid_per_scenario=1,
        checkpoint_dir=checkpoint_dir,
        output_dir=tmp_path / "first",
        llm_workers=1,
    )

    replay_client = FakeOllama([])
    _, manifest, events = run_experiment(
        client=replay_client,
        seed=42,
        valid_cases=1,
        invalid_per_scenario=1,
        checkpoint_dir=checkpoint_dir,
        output_dir=tmp_path / "replayed",
        resume=True,
        replay_decisions=True,
        llm_workers=1,
    )

    assert replay_client.calls == 0
    assert manifest["replay_decisions"] is True
    assert len(events) == 10
    assert all(event.status_code == 200 for event in events if event.allow)
    assert sum(1 for _ in (checkpoint_dir / "completed_cases.jsonl").open()) == 5


def test_e2e_artifact_prefix_is_reflected_in_manifest(tmp_path):
    payer = Secp256k1Signer((42).to_bytes(32, "big")).address
    documents = build_document_cases(
        seed=42,
        payer=payer,
        valid_cases=1,
        invalid_per_scenario=1,
    )

    _, manifest, _ = run_experiment(
        client=FakeOllama(documents),
        seed=42,
        valid_cases=1,
        invalid_per_scenario=1,
        output_dir=tmp_path,
        artifact_prefix="custom_e2e",
        run_label="test",
        llm_workers=1,
    )

    assert manifest["artifact_prefix"] == "custom_e2e"
    assert manifest["metrics_file"] == "custom_e2e_metrics.csv"
    assert manifest["events_file"] == "custom_e2e_events.jsonl"
    assert (tmp_path / "custom_e2e_manifest.json").exists()
