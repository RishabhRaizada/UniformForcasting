# forcasting.py - IMPROVED VERSION
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import numpy as np
import warnings
warnings.filterwarnings('ignore')

def forecast_demand(series, months_ahead: int, mode: str = "auto"):
    """
    Improved forecasting with multiple model options
    Returns the best forecast based on data characteristics
    """
    
    if len(series) < 6:
        raise ValueError("At least 6 months of data required")
    
    # Analyze data characteristics
    data_variance = series.var()
    data_mean = series.mean()
    cv = np.sqrt(data_variance) / data_mean if data_mean > 0 else 0
    
    print(f"📊 Data Analysis: Mean={data_mean:.0f}, CV={cv:.2f}, Points={len(series)}")
    
    # Try different models based on mode and data characteristics
    forecasts = []
    
    # Model 1: ARIMA with auto-selected order (best for stable data)
    try:
        # Auto-select ARIMA order based on data
        if cv < 0.3:  # Low volatility
            order = (1, 0, 1)  # Stationary data, no differencing
        elif cv < 0.6:  # Medium volatility
            order = (1, 1, 1)  # Some differencing needed
        else:  # High volatility
            order = (2, 1, 2)  # More complex model
        
        model = ARIMA(series, order=order)
        fit = model.fit()
        forecast = fit.forecast(steps=months_ahead)
        forecasts.append(("ARIMA" + str(order), forecast.round(0).astype(int).tolist(), fit.aic))
        print(f"   ✅ ARIMA{order} fitted (AIC={fit.aic:.1f})")
    except Exception as e:
        print(f"   ⚠️  ARIMA failed: {str(e)[:50]}")
    
    # Model 2: Holt-Winters Exponential Smoothing (good for trends)
    if len(series) >= 12:  # Need enough data for seasonal detection
        try:
            # Detect seasonality
            seasonal_periods = 12  # Monthly data
            
            if mode == "volatile":
                # Use additive seasonality for volatile data
                hw_model = ExponentialSmoothing(
                    series, 
                    seasonal_periods=seasonal_periods,
                    trend='add',
                    seasonal='add'
                )
            else:
                # Use multiplicative for stable data
                hw_model = ExponentialSmoothing(
                    series,
                    seasonal_periods=seasonal_periods,
                    trend='add',
                    seasonal='mul'
                )
            
            hw_fit = hw_model.fit()
            hw_forecast = hw_fit.forecast(months_ahead)
            forecasts.append(("Holt-Winters", hw_forecast.round(0).astype(int).tolist(), hw_fit.aic))
            print(f"   ✅ Holt-Winters fitted (AIC={hw_fit.aic:.1f})")
        except Exception as e:
            print(f"   ⚠️  Holt-Winters failed: {str(e)[:50]}")
    
    # Model 3: Simple moving average (fallback)
    try:
        # Use weighted moving average
        window = min(6, len(series) // 2)
        weights = np.exp(np.linspace(-1, 0, window))
        weights /= weights.sum()
        
        last_values = series.values[-window:]
        ma_forecast = []
        for _ in range(months_ahead):
            pred = np.sum(last_values[-window:] * weights)
            ma_forecast.append(int(round(pred)))
            last_values = np.append(last_values[-window+1:], [pred])
        
        forecasts.append(("MovingAvg", ma_forecast, None))
        print(f"   ✅ Moving Average (window={window})")
    except Exception as e:
        print(f"   ⚠️  Moving Average failed: {str(e)[:50]}")
    
    # Model 4: Linear trend projection (simple but effective)
    try:
        x = np.arange(len(series))
        y = series.values
        coeffs = np.polyfit(x, y, 1)  # Linear regression
        linear_forecast = []
        for i in range(months_ahead):
            pred = coeffs[0] * (len(series) + i) + coeffs[1]
            linear_forecast.append(int(round(pred)))
        forecasts.append(("LinearTrend", linear_forecast, None))
        print(f"   ✅ Linear Trend: slope={coeffs[0]:.1f}")
    except Exception as e:
        print(f"   ⚠️  Linear Trend failed: {str(e)[:50]}")
    
    if not forecasts:
        raise ValueError("No models could be fitted")
    
    # Select best model based on mode
    if mode == "stable":
        # Prefer simpler models for stable data
        selected = forecasts[0]  # First successful model
    elif mode == "volatile":
        # Prefer Holt-Winters or complex ARIMA for volatile data
        hw_models = [f for f in forecasts if "Holt" in f[0]]
        selected = hw_models[0] if hw_models else forecasts[0]
    else:  # auto
        # Select based on AIC if available, otherwise first
        valid_aic = [f for f in forecasts if f[2] is not None]
        if valid_aic:
            selected = min(valid_aic, key=lambda x: x[2])  # Lowest AIC
        else:
            selected = forecasts[0]
    
    model_name, forecast_values, aic = selected
    
    # Calculate forecast characteristics
    forecast_array = np.array(forecast_values)
    is_flat = len(set(forecast_values)) == 1
    is_increasing = all(forecast_array[i] <= forecast_array[i+1] for i in range(len(forecast_array)-1))
    is_decreasing = all(forecast_array[i] >= forecast_array[i+1] for i in range(len(forecast_array)-1))
    
    if is_flat:
        pattern = "stable (flat)"
    elif is_increasing and not is_decreasing:
        trend_amount = ((forecast_values[-1] - forecast_values[0]) / forecast_values[0] * 100) if forecast_values[0] > 0 else 0
        pattern = f"increasing ({trend_amount:.1f}% over horizon)"
    elif is_decreasing and not is_increasing:
        trend_amount = ((forecast_values[0] - forecast_values[-1]) / forecast_values[0] * 100) if forecast_values[0] > 0 else 0
        pattern = f"decreasing ({trend_amount:.1f}% over horizon)"
    else:
        pattern = "variable"
    
    # Calculate confidence based on data length and variance
    confidence = "high" if len(series) >= 12 and cv < 0.5 else "medium" if len(series) >= 6 else "low"
    
    return {
        "model": model_name,
        "history_months": len(series),
        "average_monthly_demand": round(series.mean(), 2),
        "historical_std": round(series.std(), 2),
        "coefficient_of_variation": round(cv, 3),
        "forecast": forecast_values,
        "pattern": pattern,
        "confidence": confidence,
        "data_points_used": len(series),
        "forecast_horizon": months_ahead,
        "notes": "Multiple models evaluated, best selected based on AIC and data characteristics"
    }