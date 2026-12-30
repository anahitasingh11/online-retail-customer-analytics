from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_dashboard_smoke_and_controls():
    path=Path(__file__).resolve().parents[1]/"app/streamlit_app.py"
    data=path.parent/"data/test_customers.csv"
    if not data.exists():
        import pytest
        pytest.skip("Generate precomputed app data first with src.run_all")
    at=AppTest.from_file(str(path),default_timeout=30).run()
    assert not at.exception
    assert len(at.slider)==4
    assert len(at.selectbox)==1
    assert len(at.dataframe)==1
    # Default should match the fixed-budget report.
    assert "$11,196" in at.metric[2].value
    at.slider[0].set_value(0).run()
    assert not at.exception
    assert "$0" in at.metric[2].value
    assert at.dataframe[0].value["Targets"].sum()==0
    at.slider[0].set_value(10).run()
    at.slider[1].set_value(20.0).run()
    assert not at.exception
    assert at.dataframe[0].value["Offer spend ($)"].iloc[0]==8580
    at.slider[2].set_value(0).run()
    assert not at.exception
    assert at.dataframe[0].value["Targets"].iloc[2]==0
    at.slider[2].set_value(30).run()
    at.slider[3].set_value(0).run()
    assert not at.exception
    assert at.dataframe[0].value["Targets"].iloc[2]==0
    at.selectbox[0].select_index(1).run()
    assert not at.exception
