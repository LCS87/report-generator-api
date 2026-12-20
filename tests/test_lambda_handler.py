from worker import lambda_handler


def _event(*message_ids: str) -> dict:
    return {
        "Records": [
            {"messageId": message_id, "body": '{"report_request_id": "x"}'}
            for message_id in message_ids
        ]
    }


def test_all_messages_successful(monkeypatch):
    monkeypatch.setattr(lambda_handler, "process_message", lambda body: True)
    assert lambda_handler.handler(_event("1", "2"), None) == {"batchItemFailures": []}


def test_retryable_message_is_reported(monkeypatch):
    monkeypatch.setattr(lambda_handler, "process_message", lambda body: False)
    result = lambda_handler.handler(_event("1"), None)
    assert result == {"batchItemFailures": [{"itemIdentifier": "1"}]}


def test_exception_does_not_break_the_batch(monkeypatch):
    processed: list[str] = []

    def process(body: str) -> bool:
        processed.append(body)
        if body == "boom":
            raise RuntimeError("boom")
        return True

    monkeypatch.setattr(lambda_handler, "process_message", process)
    event = {
        "Records": [
            {"messageId": "1", "body": "boom"},
            {"messageId": "2", "body": "ok"},
        ]
    }
    result = lambda_handler.handler(event, None)

    assert result == {"batchItemFailures": [{"itemIdentifier": "1"}]}
    assert processed == ["boom", "ok"]  # o lote continuou após a exceção
