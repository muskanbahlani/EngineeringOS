import check_slack


def test_the_sample_messages_become_threads():
    threads = check_slack.read_threads(check_slack.MESSAGES.read_text("utf-8"))

    assert [len(thread) for thread in threads] == [3, 2, 1, 1]
    assert "EP-4821" in threads[1][0]["text"]
    assert threads[0][0]["reply_count"] == 2
    assert threads[0][1]["user"] == "Developer B"
