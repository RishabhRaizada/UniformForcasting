import logging
from fastmcp import FastMCP
from typing import Optional, Dict, Any

from db import execute_forecast_sql
from forcasting import forecast_demand
from schema import build_forecast_response

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("uniform-forecast-mcp")

mcp = FastMCP("uniform_forecast_mcp")

@mcp.tool()
def forecast_from_sql(
    sql: str,
    item_name: str,
    months_ahead: Optional[int] = 6,  # ← CHANGED from horizon_months to months_ahead
    warehouse: Optional[str] = "BLR",
    mode: Optional[str] = "auto"
) -> Dict[str, Any]:
    """Executes SQL and performs demand forecasting
    
    Args:
        sql: SELECT query returning 'month' and 'issued_qty' columns
        item_name: Name of the item to forecast
        months_ahead: Number of months to forecast (was horizon_months)
        warehouse: Warehouse location
        mode: Forecast mode: auto, stable, or volatile
    """
    
    logger.info("=" * 50)
    logger.info(f"🔧 forecast_from_sql CALLED")
    logger.info(f"   Item: {item_name}")
    logger.info(f"   Months ahead: {months_ahead}")
    logger.info(f"   Mode: {mode}")
    logger.info(f"   Warehouse: {warehouse}")
    
    # Validate SQL
    if not sql.strip().lower().startswith("select"):
        return {"error": "Only SELECT queries are allowed"}
    
    try:
        # Execute SQL
        logger.info("📊 Executing SQL...")
        series = execute_forecast_sql(sql)
        logger.info(f"📊 SQL executed, got {len(series)} rows")
        
        # Now parameter names match!
        forecast_result = forecast_demand(
            series, 
            months_ahead=months_ahead,
            mode=mode
        )
        
        logger.info(f"📈 Forecast result keys: {list(forecast_result.keys())}")
        
        # Build response - NOTE: schema.py expects horizon_months, not months_ahead
        # So we need to pass horizon_months=months_ahead
        response = build_forecast_response(
            item_name=item_name,
            warehouse=warehouse,
            horizon_months=months_ahead,  # Convert back for schema
            forecast_result=forecast_result
        )
        
        logger.info("✅ Forecast completed successfully!")
        return response
        
    except Exception as e:
        logger.error(f"❌ Forecast failed: {str(e)}", exc_info=True)
        return {"error": str(e)}

if __name__ == "__main__":
    logger.info("🚀 Starting MCP Server")
    logger.info("✅ Parameter names fixed: horizon_months → months_ahead")
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8002,
        path="/mcp"
    )