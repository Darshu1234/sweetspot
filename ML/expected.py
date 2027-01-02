import duckdb
import torch
import numpy as np
from torch import nn

data = duckdb.sql("""
    SELECT straight_miles,minutes,
    day(pickup) AS day,
    FROM 'data/uber_trips.parquet'
    WHERE from_borough in ('Brooklyn','Manhattan')
""").fetchnumpy()

pairs = duckdb.sql("""
    SELECT from_zone, to_zone,
    count(*) AS n,
    avg(minutes) AS avg_minutes,
    avg(straight_miles) AS straight_miles,
    var_samp(minutes) as var_minutes,
    FROM 'data/uber_trips.parquet'
    WHERE from_borough in ('Brooklyn','Manhattan')
    AND day(pickup) <= 24
    GROUP BY from_zone, to_zone
""").fetchnumpy()

print(len(pairs["n"]))

y = data["minutes"]
X = np.column_stack([np.ones(len(y)),data["straight_miles"]])

train = data["day"] <= 24

w = np.linalg.solve(X[train].T @ X[train], X[train].T @ y[train])
err = y - X @ w
print("weights:", w)
print("train error:", np.sqrt(np.mean(err[train]**2)))

many = pairs["n"] > 1
n = pairs["n"][many]
var = pairs["var_minutes"][many]

sigma2 = np.sum(n * var) / np.sum(n)
tau2 = np.mean(err[train]**2) - sigma2
k = sigma2 / tau2
print("sigma2:", sigma2)
print("tau2:",tau2)
print("k:",k)

guess = w[0] + w[1] * pairs["straight_miles"]
trust = pairs["n"] / (pairs["n"] + k)
expected = trust * pairs["avg_minutes"] + (1 - trust) * guess

i = np.argmin(pairs["n"])
print(pairs["n"][i], pairs["avg_minutes"][i], guess[i], expected[i])