def build_forecast_response(
    item_name: str,
    warehouse: str,
    horizon_months: int,
    forecast_result: dict
):
    return {
        "status": "success",
        "intent": "forecast",
        "item": item_name,
        "warehouse": warehouse,
        "horizon_months": horizon_months,
        **forecast_result
    }
