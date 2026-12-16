"""Run with uv run --locked --extra dashboard python check_dashboard.py."""
from streamlit.testing.v1 import AppTest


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
