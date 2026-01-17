# from statsmodels.tsa.arima.model import ARIMA


# def forecast_demand(series, months_ahead: int, mode: str = "auto"):
#     if len(series) < 6:
#         raise ValueError("At least 6 months of data required")

#     if mode == "volatile":
#         model = ARIMA(series, order=(1, 1, 1))
#         model_name = "ARIMA(1,1,1)"
#     else:  # stable / auto
#         model = ARIMA(series, order=(0, 1, 1))
#         model_name = "ARIMA(0,1,1)"

#     model_fit = model.fit()
#     forecast = model_fit.forecast(steps=months_ahead)

#     return {
#         "model": model_name,
#         "history_months": len(series),
#         "average_monthly_demand": round(series.mean(), 2),
#         "forecast": forecast.round(0).astype(int).tolist()
#     }
# from statsmodels.tsa.arima.model import ARIMA


# def forecast_demand(series, months_ahead: int, mode: str = "auto"):
#     if len(series) < 6:
#         raise ValueError("At least 6 months of data required")

#     if mode == "volatile":
#         model = ARIMA(series, order=(1, 1, 1))
#         model_name = "ARIMA(1,1,1)"
#     else:  # stable / auto
#         model = ARIMA(series, order=(0, 1, 1))
#         model_name = "ARIMA(0,1,1)"

#     model_fit = model.fit()
#     forecast = model_fit.forecast(steps=months_ahead)

#     return {
#         "model": model_name,
#         "history_months": len(series),
#         "average_monthly_demand": round(series.mean(), 2),
#         "forecast": forecast.round(0).astype(int).tolist()
#     }
# forcasting.py - IMPROVED VERSION
from statsmodels.tsa.arima.model import ARIMA
import numpy as np

def forecast_demand(series, months_ahead: int, mode: str = "auto"):
    if len(series) < 6:
        raise ValueError("At least 6 months of data required")
    
    # Try different models based on data characteristics
    if mode == "volatile":
        # Try more complex model for volatile data
        try:
            model = ARIMA(series, order=(2, 1, 2))  # More complex
            model_name = "ARIMA(2,1,2)"
        except:
            model = ARIMA(series, order=(1, 1, 1))
            model_name = "ARIMA(1,1,1)"
    elif mode == "auto":
        # Auto-select based on data
        if len(series) >= 12:
            # With enough data, try seasonal pattern
            try:
                model = ARIMA(series, order=(1, 1, 1), seasonal_order=(0, 0, 0, 12))
                model_name = "ARIMA(1,1,1)x(0,0,0,12)"
            except:
                model = ARIMA(series, order=(0, 1, 1))
                model_name = "ARIMA(0,1,1)"
        else:
            model = ARIMA(series, order=(0, 1, 1))
            model_name = "ARIMA(0,1,1)"
    else:  # stable
        model = ARIMA(series, order=(0, 1, 1))
        model_name = "ARIMA(0,1,1)"
    
    model_fit = model.fit()
    forecast = model_fit.forecast(steps=months_ahead)
    
    # Round and convert to list
    forecast_values = forecast.round(0).astype(int).tolist()
    
    # Calculate trend if forecast is flat
    trend = "stable"
    if len(forecast_values) > 1:
        unique_values = len(set(forecast_values))
        if unique_values == 1:
            trend = "flat (converged to mean)"
        else:
            # Check if increasing or decreasing
            if forecast_values[-1] > forecast_values[0]:
                trend = "increasing"
            elif forecast_values[-1] < forecast_values[0]:
                trend = "decreasing"
    
    return {
        "model": model_name,
        "history_months": len(series),
        "average_monthly_demand": round(series.mean(), 2),
        "historical_std": round(series.std(), 2) if len(series) > 1 else 0,
        "forecast": forecast_values,
        "trend": trend,
        "note": "Flat forecasts occur when data is stable with no clear trend"
    }



