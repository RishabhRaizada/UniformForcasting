import logging
from fastmcp import FastMCP

from db import execute_forecast_sql
from forcasting import forecast_demand
from schema import build_forecast_response

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("uniform-forecast-mcp")

mcp = FastMCP(
    name="uniform_forecast_mcp",
    stateless_http=True
)


@mcp.tool(
    name="forecast_from_sql",
    description="Executes agent-generated SQL and performs demand forecasting"
)
def forecast_from_sql(
    sql: str,
    item_name: str,
    horizon_months: int = 6,
    warehouse: str = "BLR",
    mode: str = "auto"
):
    """
    Input:
      {
        "sql": "<agent-generated SQL>",
        "item_name": "crew hat",
        "horizon_months": 1,
        "mode": "stable"
      }

    Output:
      Forecast JSON
    """

    logger.info("📊 FORECAST MCP CALLED")
    logger.info(f"Item={item_name}, Horizon={horizon_months}, Mode={mode}")

    if not sql.lower().strip().startswith("select"):
        return {
            "content": [{
                "type": "json",
                "json": {"error": "Only SELECT queries are allowed"}
            }]
        }

    try:
        series = execute_forecast_sql(sql)
        forecast_result = forecast_demand(series, horizon_months, mode)

        response = build_forecast_response(
            item_name=item_name,
            warehouse=warehouse,
            horizon_months=horizon_months,
            forecast_result=forecast_result
        )

        logger.info("✅ FORECAST COMPLETED")

        return {
            "content": [{
                "type": "json",
                "json": response
            }]
        }

    except Exception as e:
        logger.exception("❌ FORECAST FAILED")

        return {
            "content": [{
                "type": "json",
                "json": {"error": str(e)}
            }]
        }


if __name__ == "__main__":
    logger.info("🚀 Starting Uniform Forecast MCP on /mcp")

    mcp.run(
        transport="streamable-http",
        host="127.0.0.1",
        port=8002,
        path="/mcp"
    )
