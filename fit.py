import duckdb
import numpy as np

data = duckdb.sql("""
    SELECT driven_miles, minutes, price, 
    CAST(from_borough = 'Manhattan' AS INTEGER) AS manhattan,
    day(pickup) AS day,
    FROM 'data/uber_trips.parquet'
    WHERE from_borough in ('Brooklyn','Manhattan')
""").fetchnumpy()

miles = data["driven_miles"]
minutes = data["minutes"]
y = data["price"]
manhattan = data["manhattan"]
manhattan_minutes = manhattan * minutes

X  = np.column_stack([np.ones(len(y)),miles,minutes, manhattan, manhattan_minutes]) # X = [1, miles, minutes] matrix of these vectors as columns

train = data["day"] <= 24
test = data["day"] > 24

w = np.linalg.solve(X[train].T @ X[train], X[train].T @ y[train])
err = y - X @ w
print("weights:", w)
print("train error:", np.sqrt(np.mean(err[train]**2)))
print("test error:", np.sqrt(np.mean(err[test]**2)))
