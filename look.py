import duckdb

trips = duckdb.sql("""
    SELECT regr_slope(price, minutes) AS slope,
    regr_intercept(price, minutes) AS intercept,
    regr_r2(price,minutes) AS r2,
    FROM 'data/uber_trips.parquet' 
    WHERE from_borough = 'Brooklyn'
    """)
print(trips)