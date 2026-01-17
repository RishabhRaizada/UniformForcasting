

from db import execute_forecast_sql
from forcasting import forecast_demand


def main():
    sql = """
    SELECT
        strftime('%Y-%m', posting_date) AS month,
        SUM(ABS(quantity)) AS issued_qty
    FROM blr_wh_stock_movement_01st_april_2024_to_31st_march_2025_sheet1
    WHERE LOWER(debit_credit_ind) = 'h'
      AND LOWER(material_description) LIKE '%crew hat%'
    GROUP BY month
    ORDER BY month;
    """

    series = execute_forecast_sql(sql)

    print("=== Historical Monthly Demand ===")
    print(series)
    print()

    result = forecast_demand(
        series=series,
        months_ahead=1,   
        mode="stable"     
    )

    print("=== Forecast Result ===")
    print(result)


if __name__ == "__main__":
    main()
