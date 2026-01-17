import logging
from fastmcp import FastMCP
import asyncio

from db import execute_forecast_sql
from forcasting import forecast_demand
from schema import build_forecast_response

logger = logging.getLogger("stateless-forecast-mcp")

mcp = FastMCP(
    "uniform_forecast_mcp",
    stateless_http=True  
)

@mcp.tool()
def forecast_from_sql(
    sql: str,
    item_name: str,
    months_ahead: int = 6,
    warehouse: str = "BLR",
    mode: str = "auto",
    active_employees: int = None,
    entitlement_qty: float = None,
    entitlement_frequency: int = None,
    employee_growth_rate: float = 0.0
):
    """
    Executes SQL and performs enhanced demand forecasting
    with employee count and entitlement policy integration
    """
    
    logger.info("=" * 60)
    logger.info("✅ forecast_from_sql CALLED (Enhanced Demand-Driven)")
    logger.info(f"   Item: {item_name}")
    logger.info(f"   Months ahead: {months_ahead}")
    logger.info(f"   Mode: {mode}")
    logger.info(f"   Warehouse: {warehouse}")
    logger.info(f"   Active Employees: {active_employees}")
    logger.info(f"   Entitlement Qty: {entitlement_qty}")
    logger.info(f"   Entitlement Frequency: {entitlement_frequency}")
    logger.info(f"   Employee Growth Rate: {employee_growth_rate*100:.1f}%")
    logger.info(f"   SQL preview: {sql[:100]}...")
    
    # Validate SQL
    if not sql.strip().lower().startswith("select"):
        return {
            "content": [{
                "type": "json",
                "json": {"error": "Only SELECT queries are allowed"}
            }]
        }
    
    try:
        # Execute SQL
        series = execute_forecast_sql(sql)
        logger.info(f"📊 SQL executed, got {len(series)} rows")
        
        # Run enhanced forecast with demand-driven parameters
        forecast_result = forecast_demand(
            series, 
            months_ahead=months_ahead,
            mode=mode,
            # active_employees=active_employees,
            # entitlement_qty=entitlement_qty,
            item_name = item_name,
            # entitlement_frequency=entitlement_frequency,
            # employee_growth_rate=employee_growth_rate
        )
        logger.info(f"📈 Forecast model: {forecast_result.get('model', 'Unknown')}")
        logger.info(f"📈 Forecast values: {forecast_result.get('forecast', [])}")
        
        # Log demand-driven info if available
        if forecast_result.get('demand_driven'):
            logger.info(f"👥 Demand-Driven: Yes")
            logger.info(f"📊 Base Monthly Demand: {forecast_result.get('base_monthly_demand', 0)}")
        
        # Build response
        response = build_forecast_response(
            item_name=item_name,
            warehouse=warehouse,
            horizon_months=months_ahead,
            forecast_result=forecast_result
        )
        
        logger.info("✅ Forecast completed successfully!")
        
        return {
            "content": [{
                "type": "json",
                "json": response
            }]
        }
        
    except Exception as e:
        logger.error(f"❌ Forecast failed: {str(e)}")
        return {
            "content": [{
                "type": "json", 
                "json": {"error": str(e)}
            }]
        }

if __name__ == "__main__":
    logger.info("✅ Features: Employee count + Entitlement policy + Growth projection")
    logger.info("📡 Port: 8002 | Path: /mcp")
    logger.info("")
    logger.info("📋 Available parameters:")
    logger.info("  - sql: SELECT query returning month, issued_qty")
    logger.info("  - item_name: Name of the uniform item")
    logger.info("  - months_ahead: Forecast horizon (1-12)")
    logger.info("  - warehouse: Warehouse location (BLR, DEL, etc.)")
    logger.info("  - mode: Forecast mode (auto, stable, volatile)")
    logger.info("  - active_employees: Current active employee count")
    logger.info("  - entitlement_qty: Quantity per entitlement")
    logger.info("  - entitlement_frequency: Frequency in months (e.g., 12 for annual)")
    logger.info("  - employee_growth_rate: Monthly growth rate (e.g., 0.02 for 2%)")
    
    # Run with stateless mode
    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8002,
        path="/mcp"
    )
# import logging
# from fastmcp import FastMCP
# import asyncio

# from db import execute\_forecast_sql
# from forcasting import forecast_demand
# from schema import build_forecast_response

# # logging.basicConfig(level=logging.DEBUG)
# logger = logging.getLogger("stateless-forecast-mcp")

# # ⚠️ CRITICAL: Use stateless_http=True
# mcp = FastMCP(
#     "uniform_forecast_mcp",
#     stateless_http=True  # ← THIS IS WHAT MAKES IT STATELESS
# )

# @mcp.tool()
# def forecast_from_sql(
#     sql: str,
#     item_name: str,
#     months_ahead: int = 6,
#     warehouse: str = "BLR",
#     mode: str = "auto"
# ):
#     """Executes SQL and performs demand forecasting"""
    
#     logger.info("=" * 60)
#     logger.info("✅ forecast_from_sql CALLED (Stateless Mode)")
#     logger.info(f"   Item: {item_name}")
#     logger.info(f"   Months ahead: {months_ahead}")
#     logger.info(f"   Mode: {mode}")
#     logger.info(f"   SQL preview: {sql[:100]}...")
    
#     # Validate SQL
#     if not sql.strip().lower().startswith("select"):
#         return {
#             "content": [{
#                 "type": "json",
#                 "json": {"error": "Only SELECT queries are allowed"}
#             }]
#         }
    
#     try:
#         # Execute SQL
#         series = execute_forecast_sql(sql)
#         logger.info(f"📊 SQL executed, got {len(series)} rows")
        
#         # Run forecast
#         forecast_result = forecast_demand(
#             series, 
#             months_ahead=months_ahead,
#             mode=mode
#         )
#         logger.info(f"📈 Forecast result: {forecast_result}")
        
#         # Build response
#         response = build_forecast_response(
#             item_name=item_name,
#             warehouse=warehouse,
#             horizon_months=months_ahead,
#             forecast_result=forecast_result
#         )
        
#         logger.info("✅ Forecast completed successfully!")
        
#         return {
#             "content": [{
#                 "type": "json",
#                 "json": response
#             }]
#         }
        
#     except Exception as e:
#         logger.error(f"❌ Forecast failed: {str(e)}")
#         return {
#             "content": [{
#                 "type": "json", 
#                 "json": {"error": str(e)}
#             }]
#         }

# if __name__ == "__main__":
#     logger.info("🚀 Starting STATELESS MCP Server")
#     logger.info("✅ Mode: stateless_http=True (No session required)")
#     logger.info("📡 Port: 8002 | Path: /mcp")
    
#     # Run with stateless mode
#     mcp.run(
#         transport="streamable-http",
#         host="127.0.0.1",
#         port=8002,
#         path="/mcp"
#     )