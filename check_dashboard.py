"""Run with uv run --locked --extra dashboard python check_dashboard.py."""
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from detector import INPUT_PAUSED
from workload import Event


if __name__ == "__main__":
    app = AppTest.from_file("dashboard.py", default_timeout=30).run()
    app.number_input[1].set_value(5_000)
    next(button for button in app.button if button.label == "Start replay").click().run()
    app.run()
    assert not app.exception
    assert app.metric[1].value == "10,000"
    assert not any("Next capacity" in table.value for table in app.dataframe)

    app.session_state["completed_windows"] = True
    app.run()
    assert not app.exception
    assert app.metric[1].value == "5,000"
    assert any("Next capacity" in table.value for table in app.dataframe)

    consumer = Mock()
    records = iter([INPUT_PAUSED, Event(1, 0.0, 42)])
    with patch("kafka_replay.subscribe", return_value=(consumer, records)):
        app = AppTest.from_file("dashboard.py", default_timeout=30).run()
        app.checkbox[0].check()
        next(button for button in app.button if button.label == "Start replay").click().run()
        assert not app.exception and "Kafka is ready" in app.info[0].value
        app.run()
        assert not app.exception and app.metric[1].value == "1"
        app.run()
        assert not app.exception
    consumer.close.assert_called_once()

    with patch("experiment.calibrate_certified", return_value={(64, 2048): 100000}):
        comparison = AppTest.from_file("dashboard.py", default_timeout=30).run()
        next(box for box in comparison.selectbox if box.label == "Detector").select("Compare adaptive detectors")
        next(button for button in comparison.button if button.label == "Start replay").click().run()
        assert not comparison.exception
        assert any(h.value == "Uncertainty-guided adaptive" for h in comparison.subheader)
        comparison.number_input[1].set_value(10_000)
        next(button for button in comparison.button if button.label == "Start replay").click().run()
        comparison.session_state["completed_windows"] = True
        comparison.run()
        assert not comparison.exception
        assert any("Proposed capacity" in table.value for table in comparison.dataframe)
        consumer = Mock()
        with patch("kafka_replay.subscribe", return_value=(consumer, iter([INPUT_PAUSED, Event(1, 0.0, 42)]))):
            comparison.checkbox[0].check()
            next(button for button in comparison.button if button.label == "Start replay").click().run()
            assert "Kafka is ready" in comparison.info[0].value
            comparison.run()
            assert not comparison.exception
            snapshot = comparison.session_state["replay"]["snapshot"]
            assert snapshot.events == snapshot.comparison.events == 1
            assert snapshot.top == snapshot.comparison.top
            comparison.run()
            assert not comparison.exception
        consumer.close.assert_called_once()

        waiting = Mock()
        with patch("kafka_replay.subscribe", return_value=(waiting, iter([INPUT_PAUSED, INPUT_PAUSED]))):
            next(button for button in comparison.button if button.label == "Start replay").click().run()
            next(button for button in comparison.button if button.label == "Stop replay").click().run()
            assert not comparison.exception
            assert not comparison.session_state["replay"]["running"]
        waiting.close.assert_called_once()
