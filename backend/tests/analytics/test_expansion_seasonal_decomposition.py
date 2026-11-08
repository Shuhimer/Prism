"""Classical decomposition has known-component, window and edge semantics."""
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app.features.analytics import seasonal_decomposition as seasonal


def request(period=4, model="additive", view="observed_trend", **updates):
    h = SimpleNamespace(seasonal_period=period, seasonal_model=model, seasonal_component_view=view,
                        series_window_rows=100000, series_grid="auto", series_time_zone="UTC")
    values = dict(method="seasonal_decompose",features=["value"],order_column="time",order_columns=[],
                  execution_mode="exact",group="",target="",persist_model=False,scenario_run_id="",scenario=None,
                  tuning=SimpleNamespace(enabled=False),hyperparameters=h)
    values.update(updates)
    result = SimpleNamespace(**values)
    result.model_dump = lambda: {"method":result.method,"features":result.features,"order_column":result.order_column,
                                "execution_mode":result.execution_mode,"hyperparameters":vars(result.hyperparameters)}
    return result


def values(result, name):
    return [row[name] for row in result["tables"][1]["rows"]]


def test_even_four_independent_known_components_and_edges():
    frame = pd.DataFrame({"time":np.arange(8),"value":[7.,9.,11.,13.,7.,9.,11.,13.]})
    result = seasonal.run_frame(frame, request())
    assert values(result,"trend")[:2] == values(result,"trend")[-2:] == [None,None]
    assert values(result,"trend")[2:6] == pytest.approx([10.]*4,abs=1e-12)
    assert values(result,"seasonal") == pytest.approx([-3.,-1.,1.,3.,-3.,-1.,1.,3.],abs=1e-12)
    assert values(result,"residual")[2:6] == pytest.approx([0.]*4,abs=1e-12)
    receipt = result["decomposition"]
    assert receipt["edge_null_rows"] == 4 and receipt["component_support"]["trend"] == 4
    assert receipt["phase_origin"] == "0" and receipt["period"] == 4
    assert any("three cycles" in note.lower() for note in result["notes"])


def test_odd_period_linear_trend_and_seasonal_reference():
    t=np.arange(30); pattern=np.array([-2.,.5,1.5]); observation=50.+.25*t+pattern[t%3]
    result=seasonal.run_frame(pd.DataFrame({"time":t,"value":observation}),request(period=3))
    rows=result["tables"][1]["rows"]
    assert rows[0]["trend"] is rows[-1]["trend"] is None
    assert [row["trend"] for row in rows[1:-1]] == pytest.approx(50.+.25*t[1:-1],abs=1e-12)
    assert values(result,"seasonal") == pytest.approx(pattern[t%3],abs=1e-12)


def test_multiplicative_positive_constant_trend_and_units_view():
    t=np.arange(24); factors=np.array([.5,1.,1.5]); observation=20*factors[t%3]
    frame=pd.DataFrame({"time":t,"value":observation})
    observed=seasonal.run_frame(frame,request(period=3,model="multiplicative"))
    season=seasonal.run_frame(frame,request(period=3,model="multiplicative",view="seasonal"))
    assert values(observed,"trend")[1:-1] == pytest.approx([20.]*22,abs=1e-12)
    assert values(observed,"seasonal") == pytest.approx(factors[t%3],abs=1e-12)
    assert values(observed,"residual")[1:-1] == pytest.approx([1.]*22,abs=1e-12)
    assert observed["decomposition"]["component_units"]["trend"] == "measurement"
    assert observed["decomposition"]["component_units"]["seasonal"] == "dimensionless"
    assert observed["plot"]["units"] == "measurement" and season["plot"]["units"] == "dimensionless"
    assert {row["group"] for row in season["plot"]["data"]} == {"Seasonal"}
    assert values(observed,"seasonal") == values(season,"seasonal")


@pytest.mark.parametrize("constant,model",[(0.,"additive"),(7.,"additive"),(7.,"multiplicative")])
def test_constant_baseline_is_valid(constant,model):
    result=seasonal.run_frame(pd.DataFrame({"time":np.arange(12),"value":[constant]*12}),request(model=model))
    expected=0. if model=="additive" else 1.
    assert values(result,"seasonal") == pytest.approx([expected]*12,abs=1e-12)
    assert result["decomposition"]["reconstruction_error"] <= 1e-12


def test_calendar_months_dst_and_window_receipt():
    months=pd.date_range("2020-01-01",periods=36,freq="MS")
    frame=pd.DataFrame({"time":months,"value":np.tile([7.,9.,11.,13.],9)})
    config=request(execution_mode="latest");config.hyperparameters.series_window_rows=24
    result=seasonal.run_frame(frame,config)
    assert result["used_rows"] == 24 and result["source_rows"] == 36
    assert result["decomposition"]["scope"]["older_rows"] == 12
    assert result["decomposition"]["scope"]["cadence"]
    days=pd.date_range("2025-03-01",periods=24,freq="D",tz="America/New_York")
    config=request();config.hyperparameters.series_time_zone="America/New_York"
    assert seasonal.run_frame(pd.DataFrame({"time":days,"value":np.tile([7.,9.,11.,13.],6)}),config)["used_rows"] == 24


def test_engineering_plot_extremes_and_edge_nulls():
    frame=pd.DataFrame({"time":np.arange(12),"value":np.tile([-1.7e308,-8e307,8e307,1.7e308],3)})
    result=seasonal.run_frame(frame,request())
    assert all(row["value"] is None or np.isfinite(row["value"]) and abs(row["value"])<1e6 for row in result["plot"]["data"])
    assert result["plot"]["display_scale"] > 0 and np.isfinite(result["plot"]["display_scale"])
    assert result["plot"]["coordinate_space"] == "engineering-scaled component values"
    assert any(row["value"] is None for row in result["plot"]["data"] if row["group"]=="Trend")


@pytest.mark.parametrize("kind",["missing","duplicate","gap","short","nonpositive"])
def test_invalid_grid_cycles_or_positive_condition(kind):
    frame=pd.DataFrame({"time":np.arange(12),"value":np.tile([7.,9.,11.,13.],3)})
    config=request()
    if kind=="missing":frame.loc[3,"value"]=np.nan
    elif kind=="duplicate":frame.loc[3,"time"]=frame.loc[2,"time"]
    elif kind=="gap":frame=frame.drop(index=3)
    elif kind=="short":frame=frame.iloc[:7]
    elif kind=="nonpositive":frame.loc[0,"value"]=0;config=request(model="multiplicative")
    with pytest.raises(HTTPException):seasonal.run_frame(frame,config)


def test_preflight_never_decomposes(monkeypatch):
    import duckdb
    frame=pd.DataFrame({"time":np.arange(12),"value":np.tile([7.,9.,11.,13.],3)})
    with duckdb.connect() as connection:
        connection.register("input_series",frame)
        profile={"columns":{"time":"BIGINT","value":"DOUBLE"}}
        monkeypatch.setattr(seasonal,"_decompose_values",lambda *args: (_ for _ in ()).throw(AssertionError("preflight fit")))
        checked=seasonal.preflight(connection,"SELECT * FROM input_series",request(),profile)
    assert checked["valid"] and checked["valid_rows"]==12


def test_bounded_display_preserves_phase_profile_and_edge_transition():
    n=10000;t=np.arange(n);values=100.+.001*t+np.tile([-3.,-1.,1.,3.],n//4)
    result=seasonal.run_frame(pd.DataFrame({"time":t,"value":values}),request())
    receipt=result["decomposition"]
    assert receipt["selected_rows"]==n and receipt["displayed_rows"]<=2000
    assert receipt["component_rows_omitted"]==n-receipt["displayed_rows"]
    assert len(result["tables"][2]["rows"])==4
    assert {row["index"] for row in result["tables"][1]["rows"]}.issuperset({0,1,2,n-3,n-2,n-1})


@pytest.mark.parametrize("engine",["duckdb","polars"])
def test_public_sql_frame_preflight_window_and_component_view(tmp_path,monkeypatch,engine):
    from app import analysis,sql_analysis,storage
    from app.analysis import AnalysisConfig
    from app.features.analytics.preflight import check
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"seasonal.sqlite")
    monkeypatch.setenv("DATA_VIZ_EXECUTION_ENGINE",engine)
    monkeypatch.delenv("DATA_VIZ_MODE",raising=False)
    t=np.arange(120)
    frame=pd.DataFrame({"time":t,"value":10.+.1*t+np.tile([-3.,-1.,1.,3.],30)})
    dataset=storage.save("Seasonal selected window",frame)
    config=AnalysisConfig(method="seasonal_decompose",features=["value"],order_column="time",hyperparameters={
        "series_window_rows":100,"seasonal_period":4,"seasonal_component_view":"seasonal"})
    with monkeypatch.context() as context:
        context.setattr(seasonal,"_decompose_values",lambda *a: (_ for _ in ()).throw(AssertionError("preflight fit")))
        checked=check(dataset["id"],config)
    assert checked["valid"] and checked["valid_rows"]==100
    assert checked["series_cohort"]["older_rows"]==20
    sql=sql_analysis.run(dataset["id"],config)
    direct=analysis.run(frame,config)
    assert sql["used_rows"]==100 and sql["source_rows"]==120 and sql["dropped_rows"]==20
    sql_scope,direct_scope=sql["decomposition"]["scope"],direct["decomposition"]["scope"]
    assert {key:value for key,value in sql_scope.items() if key!="source_measurement_dtype"}=={key:value for key,value in direct_scope.items() if key!="source_measurement_dtype"}
    assert sql_scope["source_measurement_dtype"]=="DOUBLE" and direct_scope["source_measurement_dtype"]=="float64"
    assert values(sql,"seasonal")==pytest.approx(values(direct,"seasonal"),abs=1e-12)
    assert sql["decomposition"]["phase_origin"]=="20"
    assert {row["group"] for row in sql["plot"]["data"]}=={"Seasonal"}
    assert sql["plot"]["extended"] is True
