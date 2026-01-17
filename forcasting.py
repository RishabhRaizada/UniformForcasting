# forcasting.py - CORRECTED with actual table names
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import numpy as np
import warnings
import sqlite3
import pandas as pd
warnings.filterwarnings('ignore')

# Database path
DB_PATH = "/Users/rishabhraizada/Desktop/AIonOS Uniform/Forcasting/database/uniform_master.db"

# ACTUAL TABLE NAMES from your database:
ACTUAL_TABLES = {
    "employee": "active_and_inactive_employees_deatail_as_on_01_09_2025_sheet1",
    "entitlement": "entitlement_detail_data",
    "stock_movement_blr": "blr_wh_stock_movement_01st_april_2024_to_31st_march_2025_sheet1",
    "stock_movement_del": "del_wh_stock_movement_01st_april_2024_to_31st_march_2025_sheet1",
    "inventory": "inventory_detail_as_on_dated_31_03_2025_sheet1",
    "pipeline": "pipeline_order_of_po_created_from_01_04_2024_31_03_2025_sheet1",
    "projected_hc": "projected_hc_for_new_joiner_s_final_2025_26",
    "adhoc": "uniform_adhoc_request_deatil_purchase_early_reissue_and_special_approval_based_request_1_excel_output"
}


def get_employee_entitlement_data(item_name: str):
    """
    Query database for real employee count and entitlement data
    """
    try:
        print(f"\n📊 DEBUG: Looking for employee/entitlement data for '{item_name}'")
        
        conn = sqlite3.connect(DB_PATH)
        
        # 1. Get active employee count - USING CORRECT TABLE NAME
        employee_sql = f"""
        SELECT COUNT(*) as active_employees
        FROM {ACTUAL_TABLES["employee"]}
        WHERE status = 'Active'
        """
        df_emp = pd.read_sql(employee_sql, conn)
        
        if df_emp.empty:
            print(f"❌ DEBUG: No employee data found")
            conn.close()
            return None
            
        active_employees = int(df_emp['active_employees'].iloc[0])
        print(f"✅ DEBUG: Found {active_employees:,} active employees")
        
        # 2. Get entitlement - try exact match first
        entitlement_sql = f"""
        SELECT quantity, frequency, item_name
        FROM {ACTUAL_TABLES["entitlement"]}
        WHERE LOWER(item_name) LIKE '%{item_name.lower()}%'
        LIMIT 1
        """
        df_ent = pd.read_sql(entitlement_sql, conn)
        
        if df_ent.empty:
            print(f"❌ DEBUG: No exact match for '{item_name}'")
            # Try broader search for crew hats
            if "crew" in item_name.lower() or "hat" in item_name.lower():
                entitlement_sql = f"""
                SELECT quantity, frequency, item_name
                FROM {ACTUAL_TABLES["entitlement"]}
                WHERE LOWER(item_name) LIKE '%hat%'
                LIMIT 1
                """
                df_ent = pd.read_sql(entitlement_sql, conn)
        
        if df_ent.empty:
            print(f"❌ DEBUG: No entitlement data found for '{item_name}'")
            conn.close()
            return None
            
        entitlement_qty = float(df_ent['quantity'].iloc[0])
        entitlement_frequency = int(df_ent['frequency'].iloc[0])
        found_item = df_ent['item_name'].iloc[0]
        
        print(f"✅ DEBUG: Found entitlement for '{found_item}': {entitlement_qty} every {entitlement_frequency} months")
        
        conn.close()
        
        # Calculate base monthly demand
        monthly_per_employee = entitlement_qty / entitlement_frequency
        base_monthly_demand = active_employees * monthly_per_employee
        
        print(f"📈 DEBUG: Base monthly demand: {active_employees:,} × {monthly_per_employee:.3f} = {base_monthly_demand:.0f}")
        
        result = {
            "active_employees": active_employees,
            "entitlement_qty": entitlement_qty,
            "entitlement_frequency": entitlement_frequency,
            "employee_growth_rate": 0.0,  # Set to 0% since we don't have growth data
            "monthly_per_employee": monthly_per_employee,
            "base_monthly_demand": base_monthly_demand
        }
        
        print(f"✅ DEBUG: Returning data: {result}")
        return result
        
    except Exception as e:
        print(f"❌ DEBUG: Exception in get_employee_entitlement_data: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

def forecast_demand(series, months_ahead: int, mode: str = "auto", 
                   item_name: str = None, warehouse: str = "BLR"):
    """
    Enhanced forecasting with actual database tables
    """
    
    if len(series) < 6:
        raise ValueError("At least 6 months of data required")
    
    print("\n" + "="*60)
    print(f"🔍 FORECASTING: '{item_name}' at {warehouse}")
    print(f"   Horizon: {months_ahead} months, Mode: {mode}")
    print("="*60)
    
    # Get employee/entitlement data - NOW WITH CORRECT TABLE NAMES
    demand_data = None
    if item_name:
        print(f"📊 Querying employee/entitlement data...")
        demand_data = get_employee_entitlement_data(item_name)
        if not demand_data:
            print(f"⚠️  Cannot use demand-driven forecasting - using consumption-based only")
    
    # Analyze data characteristics
    data_variance = series.var()
    data_mean = series.mean()
    cv = np.sqrt(data_variance) / data_mean if data_mean > 0 else 0
    
    print(f"📊 Historical Consumption: {len(series)} months")
    print(f"   Mean: {data_mean:.0f}, Std: {series.std():.0f}, CV: {cv:.2f}")
    
    # Try different models
    forecasts = []
    
  
    try:
        if cv < 0.3:  
            order = (1, 0, 1)
        elif cv < 0.6: 
            order = (1, 1, 1)
        else:  
            order = (2, 1, 2)
        
        model = ARIMA(series, order=order)
        fit = model.fit()
        arima_forecast = fit.forecast(steps=months_ahead)
        forecasts.append(("ARIMA" + str(order), 
                         arima_forecast.round(0).astype(int).tolist(), 
                         fit.aic))
        print(f"   ✅ ARIMA{order} fitted (AIC={fit.aic:.1f})")
    except Exception as e:
        print(f"   ⚠️  ARIMA failed: {str(e)[:50]}")
    
    # Model 2: Pure Demand-Driven Model (ONLY if ALL data available)
    if demand_data:
        try:
            active_employees = demand_data["active_employees"]
            monthly_per_employee = demand_data["monthly_per_employee"]
            
            # Generate pure demand-driven forecast (no growth)
            demand_forecast = []
            for _ in range(months_ahead):
                projected_demand = active_employees * monthly_per_employee
                demand_forecast.append(int(round(projected_demand)))
            
            forecasts.append(("Demand-Driven", demand_forecast, None))
            print(f"   ✅ Pure Demand-Driven forecast")
            print(f"     Base: {active_employees:,} × {monthly_per_employee:.3f} = {demand_forecast[0]:,}")
            
        except Exception as e:
            print(f"   ⚠️  Demand-Driven forecast failed: {str(e)[:50]}")
    
    # Model 3: Holt-Winters Exponential Smoothing (if enough data)
    if len(series) >= 12:
        try:
            seasonal_periods = 12
            
            if mode == "volatile":
                hw_model = ExponentialSmoothing(
                    series, 
                    seasonal_periods=seasonal_periods,
                    trend='add',
                    seasonal='add'
                )
            else:
                hw_model = ExponentialSmoothing(
                    series,
                    seasonal_periods=seasonal_periods,
                    trend='add',
                    seasonal='mul'
                )
            
            hw_fit = hw_model.fit()
            hw_forecast = hw_fit.forecast(months_ahead)
            forecasts.append(("Holt-Winters", 
                             hw_forecast.round(0).astype(int).tolist(), 
                             hw_fit.aic))
            print(f"   ✅ Holt-Winters fitted (AIC={hw_fit.aic:.1f})")
        except Exception as e:
            print(f"   ⚠️  Holt-Winters failed: {str(e)[:50]}")
    
    # Model 4: Simple moving average (fallback)
    try:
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
    
    # Model 5: Linear trend projection
    try:
        x = np.arange(len(series))
        y = series.values
        coeffs = np.polyfit(x, y, 1)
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
    
    # Select best model - PREFER Demand-Driven if available
    selected = None
    
    # First priority: Demand-Driven if available
    demand_models = [f for f in forecasts if "Demand" in f[0]]
    if demand_models:
        selected = demand_models[0]
        print(f"🎯 SELECTED: Demand-Driven (real employee data)")
    
    # Second priority: Based on mode
    elif mode == "stable":
        selected = forecasts[0]
        print(f"🎯 SELECTED: {forecasts[0][0]} (stable mode)")
    elif mode == "volatile":
        hw_models = [f for f in forecasts if "Holt" in f[0]]
        if hw_models:
            selected = hw_models[0]
            print(f"🎯 SELECTED: Holt-Winters (volatile mode)")
        else:
            selected = forecasts[0]
    else:  # auto
        # Select based on AIC if available
        valid_aic = [f for f in forecasts if f[2] is not None]
        if valid_aic:
            selected = min(valid_aic, key=lambda x: x[2])
            print(f"🎯 SELECTED: {selected[0]} (lowest AIC={selected[2]:.1f})")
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
    
    # Calculate confidence
    confidence = "high" if len(series) >= 12 and cv < 0.5 else "medium" if len(series) >= 6 else "low"
    
    # Build result
    result = {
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
        "notes": "Forecasting using actual database tables"
    }
    
    # Add demand-driven info if used
    if demand_data and "Demand" in model_name:
        result["demand_driven"] = True
        result["active_employees"] = demand_data["active_employees"]
        result["entitlement_qty"] = demand_data["entitlement_qty"]
        result["entitlement_frequency"] = demand_data["entitlement_frequency"]
        result["monthly_per_employee"] = round(demand_data["monthly_per_employee"], 3)
        result["base_monthly_demand"] = round(demand_data["base_monthly_demand"], 1)
        result["notes"] = "Demand-driven forecasting using real employee and entitlement data"
    
    print(f"📈 Final Forecast: {forecast_values}")
    print(f"📊 Pattern: {pattern}, Confidence: {confidence}")
    print("="*60)
    
    return result