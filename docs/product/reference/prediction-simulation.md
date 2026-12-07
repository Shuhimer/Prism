# Compare predictions as inputs change

English · [한국어](prediction-simulation.ko.md)

[Analysis results](../analytics.md) · [Model evaluation](analysis-evaluation.md) · [Dashboards](../dashboards.md)

**Prediction simulation** compares a saved model's baseline prediction with one under different inputs. For example, vary visits and usage together to compare predicted renewal probabilities.

## Create a scenario

1. Run or reopen a supported individual regression, classification, Cox or autoregression model (up to 30 lag predictors). Look for **Prediction simulation** below the results.
2. Select **Add simulation variable** and add one or more predictors used for training. Unselected or removed predictors use training medians, or training means for full-data SQL OLS.
3. Move the sliders or enter numeric values. Automatic refresh waits for editing to pause. Otherwise select **Compare predictions**. Compare numeric predictions, per-class probabilities or Cox survival probability at the specified horizon.
4. Select a sensitivity variable to plot predictions as it changes with other inputs fixed. The model stays fitted. Interpret the curve as a model response rather than evidence of an intervention's effect.

ARIMA, SARIMA, Holt–Winters, ETS, GARCH and Prophet return time-series forecasts for the configured horizon. Regression comparisons, clustering, PCA and distribution fitting have no individual dependent-variable simulation. Cox uses the duration column's units and does not estimate additional risk after the last observation.

## Compare two predictors together

Open **Vary two predictors together** for a model with at least two predictors. Choose distinct horizontal and vertical variables and lower/upper bounds for each. Other variables stay fixed at current inputs. Set 2–21 points per axis. The default 11×11 grid can grow to 441 combinations. Select the class for a classification model.

Inspect heatmap cells for exact inputs and predictions, or rotate the 3D response surface and adjust elevation. Detailed grid values provide the exact numbers. Classification uses a 0–1 color scale. Numeric prediction scales follow the current grid's minimum and maximum; check legends when comparing scenarios. The 3D surface joins adjacent grid points. Read the actual grid values for discontinuous tree predictions.

## Interpret range warnings

- **Outside training range** indicates an input or fixed value below or above the individual predictor's training range.
- **Outside joint-input summary** flags joint patterns far from training data even when individual values lie within their ranges. For example, very high visits and low usage may be rare together. Inspect grid dashes and cell help.
- **Joint-input support unknown** can mean missing legacy diagnostics, more than 20 predictors, too few training rows or too little independent variation.

Joint diagnostics use training means, scales and correlation structure with at least max(30, 5 × number of predictors) observations. Distance is an empirical indicator of unfamiliar inputs. It is not a probability or confidence interval. In-range predictions can still have large errors.

## Share scenarios

**Save scenario to dashboard** stores current inputs, predictions and display. Two-variable mode also restores the grid, class, fixed inputs and view angle. A saved widget preserves that scenario after source updates. Calculate and save another scenario for changed conditions.
