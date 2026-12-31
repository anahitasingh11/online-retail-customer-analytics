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
    assert len(at.get("vega_lite_chart"))==3
    assert at.metric[3].label=="Offer budget cap"
    assert at.metric[3].value=="$6,435"
    assert len(at.selectbox[0].options)==4299
    # Default should match the fixed-budget report.
    assert "$11,196" in at.metric[2].value
    at.slider[0].set_value(0).run()
    assert not at.exception
    assert "$0" in at.metric[2].value
    assert at.metric[3].value=="$0"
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

def test_dashboard_extremes_reset_and_recommendation():
    path=Path(__file__).resolve().parents[1]/"app/streamlit_app.py"
    at=AppTest.from_file(str(path),default_timeout=30).run()
    assert not at.exception
    assert at.metric[1].value=="C"
    assert any("Expected value" in item.value for item in at.caption)
    assert at.dataframe[0].value["Targets"].iloc[2]==429
    assert "Orders in last 365 days" in [m.label for m in at.metric]
    at.slider[0].set_value(0).run()
    assert at.metric[1].value=="None"
    assert "Do not run" in at.info[0].value
    for i,value in enumerate([100,100.,100,100]):
        at.slider[i].set_value(value)
    at.run()
    assert not at.exception
    assert at.dataframe[0].value["Targets"].iloc[0]==4299
    assert at.dataframe[0].value["Targets"].iloc[1]==4299
    at.slider[1].set_value(1.).run()
    assert not at.exception
    at.button[0].click().run()
    assert [x.value for x in at.slider]==[10,15.,30,25]
    assert "$11,196" in at.metric[2].value
    assert not at.exception


def test_dashboard_ignores_stale_policy_after_cloud_hot_reload(monkeypatch):
    """Simulate an earlier release's cached policy without the recommend helper."""
    import sys
    from types import ModuleType
    stale=ModuleType("src.policy")
    def wrong_compare(*args, **kwargs):
        raise AssertionError("Stale policy used")
    stale.compare=wrong_compare
    monkeypatch.setitem(sys.modules,"src.policy",stale)
    path=Path(__file__).resolve().parents[1]/"app/streamlit_app.py"
    at=AppTest.from_file(str(path),default_timeout=30).run()
    assert not at.exception
    assert "$11,196" in at.metric[2].value
    assert at.dataframe[0].value["Targets"].iloc[2]==429
    assert "Recommend C" in at.info[0].value
